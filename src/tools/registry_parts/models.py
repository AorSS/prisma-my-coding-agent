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
CORE_FAST_TOOLS: set[str] = {
    "list_directory",
    "find_files",
    "search_code",
    "read_file_range",
    "patch_file",
    "create_file",
    "import_file",
    "move_or_copy_path",
    "delete_path",
    "run_shell",
    "manage_config",
    "manage_all_settings",
    "manage_memory",
    "manage_profile",
    "manage_skill",
        "manage_stage_board",
        "edit_3d_scene",
    "manage_session",
    "list_sessions_history",
    "search_sessions_history",
    "read_session_history",
    "record_lesson",
    "auto_improve_profile",
    "manage_mcp",
    "manage_channel", "manage_tunnel", "manage_autostart", "telegram_action",
    "cleanup_ram",
    "run_background_todo_loop",
    "get_repo_map",
    "web_search",
    "get_weather",
    "search_images",
    "web_fetch",
    "get_system_status",
    "manage_memory",
    "manage_config",
    "manage_all_settings",
    "manage_profile",
    "manage_skill",
        "manage_stage_board",
        "edit_3d_scene",
    "list_sessions_history",
    "search_sessions_history",
    "read_session_history",
    "update_config_value",
    "switch_model",
}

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


@dataclass
class RegisteredTool:
    name: str
    description: str
    parameters: dict[str, Any]
    handler: Callable[..., str]

    def to_openai_schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }

