"""Transparent Model Context Protocol (MCP) Client supporting stdio and HTTP JSON-RPC 2.0."""

from __future__ import annotations

import json
import os
import subprocess
from dataclasses import dataclass, field
from typing import Any

import httpx


@dataclass
class MCPServerConfig:
    name: str
    transport: str = "http"              # "http" or "stdio"
    enabled: bool = False
    url: str = ""                        # for http transport
    command: str = ""                    # for stdio transport
    args: list[str] = field(default_factory=list)
    env: dict[str, str] = field(default_factory=dict)
    headers: dict[str, str] = field(default_factory=dict)
    timeout_seconds: int = 30


@dataclass
class MCPToolSpec:
    server_name: str
    name: str
    description: str
    input_schema: dict[str, Any] = field(default_factory=lambda: {"type": "object", "properties": {}})

    @property
    def qualified_name(self) -> str:
        return f"mcp__{self.server_name}__{self.name}"


class MCPClient:
    """Lightweight JSON-RPC 2.0 MCP client for a single server (stdio or HTTP)."""

    def __init__(self, config: MCPServerConfig) -> None:
        self.config = config
        self._req_id = 0

    def _next_id(self) -> int:
        self._req_id += 1
        return self._req_id

    def _rpc_http(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        payload = {
            "jsonrpc": "2.0",
            "id": self._next_id(),
            "method": method,
            "params": params or {},
        }
        headers = {"Content-Type": "application/json", **self.config.headers}
        with httpx.Client(timeout=self.config.timeout_seconds) as client:
            resp = client.post(self.config.url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
        if "error" in data:
            raise RuntimeError(f"MCP HTTP error ({self.config.name}): {data['error']}")
        return data.get("result") or {}

    def _rpc_stdio(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        if not self.config.command:
            raise ValueError(f"MCP stdio server '{self.config.name}' has no command configured.")
        env = {**os.environ, **self.config.env}
        init_req = json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 0,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {"name": "my-coding-agent", "version": "1.0.0"},
                },
            }
        )
        call_req = json.dumps(
            {
                "jsonrpc": "2.0",
                "id": self._next_id(),
                "method": method,
                "params": params or {},
            }
        )
        proc = subprocess.run(
            [self.config.command, *self.config.args],
            input=f"{init_req}\n{call_req}\n",
            capture_output=True,
            text=True,
            env=env,
            timeout=self.config.timeout_seconds,
        )
        lines = [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]
        if not lines:
            raise RuntimeError(
                f"MCP stdio server '{self.config.name}' returned no output. STDERR: {proc.stderr[:300]}"
            )
        last_msg = json.loads(lines[-1])
        if "error" in last_msg:
            raise RuntimeError(f"MCP stdio error ({self.config.name}): {last_msg['error']}")
        return last_msg.get("result") or {}

    def call_rpc(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        if self.config.transport == "stdio":
            return self._rpc_stdio(method, params)
        return self._rpc_http(method, params)

    def list_tools(self) -> list[MCPToolSpec]:
        result = self.call_rpc("tools/list")
        tools: list[MCPToolSpec] = []
        for raw in result.get("tools") or []:
            tools.append(
                MCPToolSpec(
                    server_name=self.config.name,
                    name=str(raw.get("name", "")),
                    description=str(raw.get("description", "")),
                    input_schema=dict(raw.get("inputSchema") or {"type": "object", "properties": {}}),
                )
            )
        return tools

    def call_tool(self, tool_name: str, arguments: dict[str, Any]) -> str:
        result = self.call_rpc("tools/call", {"name": tool_name, "arguments": arguments})
        content = result.get("content")
        if isinstance(content, list):
            parts = [
                str(block.get("text", json.dumps(block, ensure_ascii=False)))
                if isinstance(block, dict)
                else str(block)
                for block in content
            ]
            return "\n".join(parts)
        return json.dumps(result, ensure_ascii=False)


class MCPManager:
    """Manages multiple MCP servers and bridges their discovered tools into ToolRegistry."""

    def __init__(self, servers: dict[str, MCPServerConfig] | None = None) -> None:
        self.servers: dict[str, MCPServerConfig] = dict(servers or {})
        self.discovered_tools: dict[str, MCPToolSpec] = {}

    def list_servers(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for name, cfg in self.servers.items():
            tool_count = sum(1 for t in self.discovered_tools.values() if t.server_name == name)
            out.append(
                {
                    "name": name,
                    "transport": cfg.transport,
                    "enabled": cfg.enabled,
                    "url": cfg.url,
                    "command": cfg.command,
                    "args": cfg.args,
                    "discovered_tools": tool_count,
                }
            )
        return out

    def set_enabled(self, server_name: str, enabled: bool) -> str:
        if server_name not in self.servers:
            return f"ERROR: MCP server '{server_name}' not found."
        self.servers[server_name].enabled = bool(enabled)
        return f"OK: MCP server '{server_name}' is now {'enabled' if enabled else 'disabled'}."

    def add_server(self, cfg: MCPServerConfig) -> None:
        self.servers[cfg.name] = cfg

    def sync_tools_into_registry(self, registry: Any) -> dict[str, Any]:
        """Discover tools from all enabled MCP servers and register them into ToolRegistry."""
        from src.tools.registry import ROLE_PERMISSIONS

        synced: list[str] = []
        errors: dict[str, str] = {}

        for name, cfg in self.servers.items():
            if not cfg.enabled:
                continue
            client = MCPClient(cfg)
            try:
                specs = client.list_tools()
                for spec in specs:
                    self.discovered_tools[spec.qualified_name] = spec

                    def _make_handler(c: MCPClient, tname: str):
                        def _handler(**kwargs: Any) -> str:
                            return c.call_tool(tname, kwargs)
                        return _handler

                    registry.register(
                        name=spec.qualified_name,
                        description=f"[MCP:{name}] {spec.description}",
                        parameters=spec.input_schema,
                        handler=_make_handler(client, spec.name),
                    )
                    for role_set in ROLE_PERMISSIONS.values():
                        role_set.add(spec.qualified_name)
                    synced.append(spec.qualified_name)
            except Exception as exc:
                errors[name] = str(exc)

        return {"synced_tools": synced, "errors": errors}
