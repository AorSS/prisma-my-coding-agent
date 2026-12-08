"""Self-Management, Cross-Session/Channel Recall & Auto Self-Improvement Toolset."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import yaml

from src.mcp.mcp_client import MCPServerConfig
from src.tools.self_manage.all_settings import _is_forbidden_reset
from src.translators import list_translators




class ConfigMemoryLogsAdminMixin:
    def cleanup_ram(self, force_compact: bool = False) -> str:
        res = self.orch.cleanup_memory(force_compact=force_compact)
        return json.dumps(res, ensure_ascii=False, indent=2)

    def update_config_value(self, section: str, key: str, value: Any) -> str:
        if _is_forbidden_reset(section) or _is_forbidden_reset(key):
            return "BLOCKED: Factory reset / Restore defaults cannot be executed by AI."
        allowed_sections = {"limits", "resources", "indexer", "security", "shell", "web_search"}
        if section not in allowed_sections:
            return f"ERROR: Section '{section}' cannot be modified via tool. Allowed: {sorted(allowed_sections)}."
        if self.config_path is None or not self.config_path.exists():
            return "ERROR: config.yaml path is not configured."

        if isinstance(value, str):
            low = value.strip().lower()
            if low in ("true", "false"):
                value = low == "true"
            else:
                try:
                    value = int(value) if value.strip().isdigit() else float(value)
                except ValueError:
                    pass
        data = yaml.safe_load(self.config_path.read_text(encoding="utf-8")) or {}
        data.setdefault(section, {})[key] = value
        self.config_path.write_text(
            yaml.safe_dump(data, sort_keys=False, allow_unicode=True),
            encoding="utf-8",
        )
        if hasattr(self.orch, "reload_config_in_place"):
            self.orch.reload_config_in_place(self.config_path)
        else:
            section_obj = getattr(self.orch.config, section, None)
            if section_obj is not None and hasattr(section_obj, key):
                setattr(section_obj, key, value)
        return f"OK: Updated {section}.{key} = {value} in config.yaml and hot-reloaded live."

    def manage_config(
        self,
        action: str = "read",
        section: str = "",
        key: str = "",
        value: Any = None,
        provider: str = "",
        protocol_type: str = "",
        base_url: str = "",
        api_key: str = "",
        model: str = "",
        mode: str = "",
        depth: str = "",
        timeout_seconds: int | None = None,
    ) -> str:
        """Full Web-UI parity config manager: read or live-update flow, tokens, security, providers, models, or any config.yaml section."""
        act = (action or "read").strip().lower()
        if _is_forbidden_reset(act) or _is_forbidden_reset(section) or _is_forbidden_reset(key):
            return "BLOCKED: Factory reset / Restore defaults cannot be executed by AI."
        if act == "read":
            cfg = self.orch.config
            return json.dumps(
                {
                    "default_provider": cfg.default_provider,
                    "providers": {k: {"type": v.type, "base_url": v.base_url} for k, v in cfg.providers.items()},
                    "models": {
                        r: cfg.models.for_role(r).display_name
                        for r in ("orchestrator", "architect", "coder", "qa_reviewer", "compressor")
                    },
                    "flow": {
                        "mode": cfg.flow.mode,
                        "depth": cfg.flow.depth,
                        "request_timeout_seconds": cfg.flow.request_timeout_seconds,
                    },
                    "limits": {
                        "max_request_tokens": cfg.limits.max_request_tokens,
                        "max_context_tokens": cfg.limits.max_context_tokens,
                        "compact_threshold_ratio": cfg.limits.compact_threshold_ratio,
                        "keep_recent_turns": cfg.limits.keep_recent_turns,
                        "max_agent_turns": cfg.limits.max_agent_turns,
                    },
                    "security": {
                        "allow_external_read": cfg.security.allow_external_read,
                        "allow_external_write": cfg.security.allow_external_write,
                        "auto_approve_shell": cfg.security.auto_approve_shell,
                    },
                },
                ensure_ascii=False,
                indent=2,
            )

        if self.config_path is None or not self.config_path.exists():
            return "ERROR: config.yaml path is not configured."
        data = yaml.safe_load(self.config_path.read_text(encoding="utf-8")) or {}
        if not isinstance(data, dict):
            data = {}

        if act == "set_flow":
            fl = data.setdefault("flow", {})
            if mode:
                fl["mode"] = mode.strip().lower()
            if depth:
                fl["depth"] = depth.strip().lower()
            if timeout_seconds is not None:
                fl["request_timeout_seconds"] = max(30, min(600, int(timeout_seconds)))
            self.config_path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")
            self.orch.reload_config_in_place(self.config_path)
            return f"OK: Updated flow={fl} and hot-reloaded live."

        if act == "set_provider":
            pname = (provider or self.orch.config.default_provider or "local_proxy").strip()
            data["default_provider"] = pname
            p_entry = data.setdefault("providers", {}).setdefault(pname, {})
            if protocol_type:
                p_entry["type"] = protocol_type.strip().lower()
            if base_url:
                p_entry["base_url"] = base_url.strip()
            if api_key:
                p_entry["api_key"] = api_key.strip()
            if model:
                for rn in ("orchestrator", "architect", "coder", "qa_reviewer", "compressor"):
                    data.setdefault("models", {})[rn] = {"provider": pname, "model": model.strip()}
            self.config_path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")
            self.orch.reload_config_in_place(self.config_path)
            return f"OK: Configured provider '{pname}' (model={model or 'unchanged'}) and hot-reloaded live."

        if act == "set_value":
            if not section or not key:
                return "ERROR: 'section' and 'key' are required for set_value."
            if isinstance(value, str):
                low = value.strip().lower()
                if low in ("true", "false"):
                    value = low == "true"
                else:
                    try:
                        value = int(value) if value.strip().isdigit() else float(value)
                    except ValueError:
                        pass
            data.setdefault(section, {})[key] = value
            self.config_path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")
            self.orch.reload_config_in_place(self.config_path)
            return f"OK: Updated {section}.{key} = {value} and hot-reloaded live."

        return f"ERROR: Unknown manage_config action '{action}'. Use: read, set_flow, set_provider, set_value."

    def manage_memory(
        self,
        action: str = "status",
        target: str = "project_rules.md",
        content: str = "",
        query: str = "",
        append: bool = True,
    ) -> str:
        """Full self-memory management: read, write, append, compact, search, or inspect status of L1/L2/L3 memory."""
        act = (action or "status").strip().lower()
        mem_dir = self.orch.memory_dir

        from src.tools.memory_tools import get_memory_tool_context
        _mm_prof = get_memory_tool_context()[1] or self.orch.active_profile

        def _resolve_mem_file(name: str) -> Path:
            n = (name or "project_rules.md").strip().lower()
            if n in ("user", "user_profile", "user_profile.md", "user_preferences", "user_preferences.md"):
                return self.orch.memory.get_agent_dir(_mm_prof) / "user_profile.md"
            if n in ("profile", "profile_memory", "self", "memory", "memory.md", "identity", "identity.md"):
                return self.orch.memory.get_profile_memory_path(_mm_prof)
            if n in ("lessons", "lessons_learned", "lessons_learned.md"):
                return self.orch.memory.get_agent_dir(_mm_prof) / "lessons_learned.md"
            safe = Path(name or "project_rules.md").name
            if not safe.endswith(".md"):
                safe += ".md"
            return mem_dir / safe

        if act == "status":
            md_files = sorted(p.name for p in mem_dir.glob("*.md"))
            return json.dumps(
                {
                    "active_profile": _mm_prof,
                    "l1_message_count": len(self.orch.memory.l1_messages),
                    "token_usage": self.orch.get_token_usage(),
                    "ram_stats": self.orch.get_ram_stats(),
                    "memory_files": md_files,
                    "profile_memory_file": self.orch.memory.get_profile_memory_path(_mm_prof).name,
                },
                ensure_ascii=False,
                indent=2,
            )
        if act == "read":
            p = _resolve_mem_file(target)
            if not p.exists():
                return f"(Memory file '{p.name}' is currently empty / does not exist yet)"
            return p.read_text(encoding="utf-8", errors="replace")[:10000]
        if act in ("write", "append"):
            if not content.strip():
                return "ERROR: content must not be empty."
            p = _resolve_mem_file(target)
            p.parent.mkdir(parents=True, exist_ok=True)
            do_append = (act == "append") or bool(append and act != "write")
            if do_append and p.exists():
                p.write_text(p.read_text(encoding="utf-8").rstrip() + "\n" + content.strip() + "\n", encoding="utf-8")
                return f"OK: Appended to memory '{p.name}'."
            p.write_text(content.strip() + "\n", encoding="utf-8")
            return f"OK: Saved memory '{p.name}'."
        if act == "compact":
            res = self.orch.cleanup_memory(force_compact=True)
            return json.dumps(res, ensure_ascii=False, indent=2)
        if act == "search":
            q = (query or "").strip().lower()
            hits: list[str] = []
            _search_files = list(sorted(mem_dir.glob("*.md")))
            _agent_d = self.orch.memory.get_agent_dir(_mm_prof)
            if _agent_d.exists():
                _search_files.extend(sorted(_agent_d.glob("*.md")))
            for p in _search_files:
                txt = p.read_text(encoding="utf-8", errors="replace")
                for ln in txt.splitlines():
                    if not q or q in ln.lower():
                        hits.append(f"[{p.name}] {ln.strip()}")
                        if len(hits) >= 40:
                            break
            kg_nodes = self.orch.knowledge_graph.query(query=q, limit=10)
            for nd in kg_nodes:
                hits.append(f"[KG:{nd.get('kind')}] {nd.get('entity')}: {nd.get('content')}")
            return "\n".join(hits) if hits else f"ไม่พบข้อมูลในหน่วยความจำที่ตรงกับ '{query}'"
        return f"ERROR: Unknown manage_memory action '{action}'. Use: status, read, write, append, compact, search."

    def run_background_todo_loop(self, parallel: bool = False) -> str:
        """Execute the autonomous Todo Auto-Loop (with live internet search enabled for all sub-agents)."""
        res = self.orch.run_todo_loop(auto_approve=True, parallel=bool(parallel))
        return json.dumps(res, ensure_ascii=False, indent=2)

    def read_system_logs(self, log_type: str = "all", limit: int = 30) -> str:
        """Read program Audit logs, Shell execution logs, or QA verification logs from Layer 6."""
        kind = (log_type or "all").strip().lower()
        cap = max(5, min(int(limit or 30), 100))
        parts: list[str] = []
        if kind in ("all", "audit"):
            audit = self.orch.structured_logs.read_recent_audit(cap)
            parts.append("## Audit Logs\n" + json.dumps(audit, ensure_ascii=False, indent=2))
        if kind in ("all", "execution", "shell"):
            ex = self.orch.structured_logs.read_recent_execution(6000)
            parts.append("## Shell Execution Log\n" + (ex or "(empty)"))
        if kind in ("all", "verification", "qa"):
            vf = self.orch.structured_logs.read_recent_verification(4000)
            parts.append("## Verification Log\n" + (vf or "(empty)"))
        return "\n\n".join(parts)

