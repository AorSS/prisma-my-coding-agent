"""Modular mixin part 01 for ToolRegistry."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable
READ_ONLY_TOOLS: set[str] = {
    "list_directory",
    "find_files",
    "search_code",
    "read_file_range",
    "get_repo_map",
    "web_search",
    "get_weather",
    "search_images",
    "web_fetch",
    "get_system_status",
}
PLAN_TOOLS: set[str] = READ_ONLY_TOOLS | {
    "create_roadmap",
    "add_tasks",
    "update_task",
    "update_blackboard",
}
from src.tools.registry_parts.models import CORE_FAST_TOOLS

CORE_PLUS_TOOLS: set[str] = CORE_FAST_TOOLS | {
    "create_checkpoint",
    "rollback_checkpoint",
    "list_checkpoints",
    "create_roadmap",
    "add_tasks",
    "update_task",
}
TASK_ITEM_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "id": {"type": "string", "description": "Task ID e.g. T-01"},
        "phase": {"type": "string", "description": "Phase name"},
        "title": {"type": "string", "description": "Short task title"},
        "description": {"type": "string", "description": "Detailed task instructions"},
        "assigned_to": {"type": "string", "description": "Target role (default coder)"},
        "depends_on": {"type": "array", "items": {"type": "string"}, "description": "Prerequisite task IDs"},
    },
    "required": ["id", "title"],
}

from src.tools.registry_parts.constants import *
from src.tools.registry_parts.models import RegisteredTool


class ToolRegistryMixin01:
    def register(
        self,
        name: str,
        description: str,
        parameters: dict[str, Any],
        handler: Callable[..., str],
    ) -> None:
        self._tools[name] = RegisteredTool(
            name=name,
            description=description,
            parameters=parameters,
            handler=handler,
        )

    def _allowed_set(self, role: str) -> set[str]:
        key = (role or "orchestrator").strip().lower()
        if key in ROLE_PERMISSIONS:
            return ROLE_PERMISSIONS[key]
        # Custom user-created profiles get the full Native ReAct toolset + any MCP tools
        return NATIVE_FULL_TOOLS | {name for name in self._tools if name.startswith("mcp__")}

    def is_allowed(self, role: str, tool_name: str) -> bool:
        allowed = self._allowed_set(role)
        return tool_name in allowed or (tool_name.startswith("mcp__") and role not in ("architect",))

    def get_schemas_for_role(self, role: str, core_only: bool = False, tool_scope: str | None = None) -> list[dict[str, Any]]:
        scope = tool_scope or ("core" if core_only else "full")
        if scope == "none":
            return []
        scope_map = {
            "read_only": READ_ONLY_TOOLS,
            "plan_tools": PLAN_TOOLS,
            "hermes": HERMES_UNIFIED_TOOLS,
            "core": CORE_FAST_TOOLS,
            "core_plus": CORE_PLUS_TOOLS,
        }
        allowed_scope = scope_map.get(scope)
        return [
            tool.to_openai_schema()
            for name, tool in self._tools.items()
            if self.is_allowed(role, name)
            and (allowed_scope is None or name in allowed_scope or name.startswith("mcp__"))
        ]

    def execute(self, role: str, tool_name: str, arguments: dict[str, Any]) -> str:
        if tool_name not in self._tools:
            return f"ERROR: Unknown tool '{tool_name}'."
        if not self.is_allowed(role, tool_name):
            return (
                f"PERMISSION_DENIED: Role '{role}' is NOT allowed to call tool '{tool_name}'. "
                f"Allowed tools for '{role}': {sorted(self._allowed_set(role))}"
            )
        if "_raw_invalid_json" in arguments:
            return f"ERROR: Invalid JSON arguments for '{tool_name}': {arguments['_raw_invalid_json']}"

        tool = self._tools[tool_name]
        try:
            return str(tool.handler(**arguments))
        except TypeError as exc:
            return f"ERROR: Invalid parameters for '{tool_name}': {exc}"
        except Exception as exc:
            return f"ERROR: Tool '{tool_name}' raised an exception: {exc}"

