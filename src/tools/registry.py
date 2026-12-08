"""Tool Registry and Role-Based Permission Matrix supporting Native ReAct Profiles & Custom Profiles."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Any, Callable
HERMES_UNIFIED_TOOLS: set[str] = {
    "list_directory",
    "find_files",
    "search_code",
    "read_file_range",
    "patch_file",
    "create_file",
    "import_file",
    "delete_path",
    "run_shell",
    "web_search",
    "get_weather",
    "search_images",
    "web_fetch",
    "manage_config",
    "manage_all_settings",
    "manage_memory",
    "manage_room_prompt",
    "manage_profile",
    "auto_improve_profile",
    "manage_skill",
        "manage_stage_board",
    "send_media_to_chat",
        "edit_3d_scene",
    "desktop_control",
    "load_skill",
    "list_sessions_history",
    "search_sessions_history",
    "read_session_history",
    "read_system_logs",
    "manage_channel", "manage_tunnel", "manage_autostart", "telegram_action",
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
    "manage_room_prompt",
    "manage_profile",
    "manage_skill",
        "manage_stage_board",
    "send_media_to_chat",
        "edit_3d_scene",
    "desktop_control",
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
    "manage_room_prompt",
    "manage_config",
    "manage_all_settings",
    "manage_profile",
    "manage_skill",
        "manage_stage_board",
    "send_media_to_chat",
        "edit_3d_scene",
    "desktop_control",
    "list_sessions_history",
    "search_sessions_history",
    "read_session_history",
    "update_config_value",
    "switch_model",
}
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
CORE_PLUS_TOOLS: set[str] = CORE_FAST_TOOLS | {
    "create_checkpoint",
    "rollback_checkpoint",
    "list_checkpoints",
    "create_roadmap",
    "add_tasks",
    "update_task",
}
NATIVE_FULL_TOOLS: set[str] = {
    "get_repo_map",
    "list_directory",
    "find_files",
    "search_code",
    "read_file_range",
    "patch_file",
    "create_file",
    "run_shell",
    "update_blackboard",
    "update_memory",
    "manage_room_prompt",
    "recall_chat_history",
    "pin_memory_anchor",
    "unpin_memory_anchor",
    "curate_memory_pyramid",
    "create_roadmap",
    "add_tasks",
    "get_next_task",
    "update_task",
    "replan_task",
    "delegate_task",
    "list_skills",
    "load_skill",
    "get_system_status",
    "switch_model",
    "manage_skill",
        "manage_stage_board",
    "send_media_to_chat",
        "edit_3d_scene",
    "desktop_control",
    "manage_profile",
    "manage_session",
    "list_sessions_history",
    "search_sessions_history",
    "read_session_history",
    "record_lesson",
    "auto_improve_profile",
    "manage_mcp",
    "manage_channel", "manage_tunnel", "manage_autostart", "telegram_action",
    "cleanup_ram",
    "update_config_value",
    "web_search",
    "get_weather",
    "search_images",
    "web_fetch",
    "create_checkpoint",
    "rollback_checkpoint",
    "list_checkpoints",
    "write_scratchpad",
    "read_scratchpad",
    "flush_virtual_ram",
    "upsert_knowledge_node",
    "query_knowledge_graph",
    "import_file",
    "move_or_copy_path",
    "delete_path",
    "manage_config",
    "manage_all_settings",
    "manage_memory",
    "manage_room_prompt",
    "run_background_todo_loop",
    "read_system_logs",
}
ROLE_PERMISSIONS: dict[str, set[str]] = {
    "orchestrator": set(NATIVE_FULL_TOOLS),
    "architect": {
        "get_repo_map",
        "list_directory",
        "find_files",
        "search_code",
        "read_file_range",
        "update_blackboard",
        "list_skills",
        "load_skill",
        "list_sessions_history",
        "search_sessions_history",
        "read_session_history",
        "web_search",
    "get_weather",
    "search_images",
        "web_fetch",
        "list_checkpoints",
    },
    "coder": {
        "get_repo_map",
        "list_directory",
        "find_files",
        "search_code",
        "read_file_range",
        "patch_file",
        "create_file",
        "update_blackboard",
        "list_skills",
        "load_skill",
        "list_sessions_history",
        "search_sessions_history",
        "read_session_history",
        "record_lesson",
        "create_checkpoint",
        "rollback_checkpoint",
        "list_checkpoints",
        "web_search",
    "get_weather",
    "search_images",
        "web_fetch",
    },
    "qa_reviewer": {
        "get_repo_map",
        "list_directory",
        "find_files",
        "search_code",
        "read_file_range",
        "run_shell",
        "update_blackboard",
        "list_skills",
        "load_skill",
        "list_sessions_history",
        "search_sessions_history",
        "read_session_history",
        "record_lesson",
        "web_search",
    "get_weather",
    "search_images",
        "web_fetch",
    },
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

from src.tools.registry_parts.models import RegisteredTool
from src.tools.registry_parts.dispatch import ToolRegistryMixin01


class ToolRegistry(ToolRegistryMixin01):
    """Central tool registry supporting built-in roles, custom user profiles, and MCP tools."""

    def __init__(self) -> None:
        self._tools: dict[str, RegisteredTool] = {}



def build_default_registry(
    fs_tools: Any,
    search_tools: Any,
    shell_tools: Any,
    todo_engine: Any,
    memory_tools: Any,
    delegate_tool: Any | None = None,
    skill_tools: Any | None = None,
    self_manage_tools: Any | None = None,
    web_tools: Any | None = None,
    checkpoint_manager: Any | None = None,
    virtual_ram: Any | None = None,
    knowledge_graph: Any | None = None,
    agent_bus: Any | None = None,
    cron_manager: Any | None = None,
) -> ToolRegistry:
    """Register all Core, Skill, Session Recall, Self-Improvement, and Self-Management tools."""
    reg = ToolRegistry()

    reg.register(
        name="get_repo_map",
        description="Get workspace_memory/repo_map.md showing Directory Tree and Code Skeleton.",
        parameters={"type": "object", "properties": {"refresh": {"type": "boolean", "description": "Re-scan codebase first (optional, default false)"}}},
        handler=search_tools.get_repo_map,
    )
    reg.register(
        name="search_code",
        description="Search text or regex across project files or a specific local file/folder path (supports ~/ and external paths, max 50 results).",
        parameters={
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Text or regex pattern"},
                "file_pattern": {"type": "string", "description": "Glob filename filter e.g. *.py"},
                "path": {"type": "string", "description": "Target directory or file path (default '.', supports ~/ and external paths)"},
            },
            "required": ["query"],
        },
        handler=search_tools.search_code,
    )
    reg.register(
        name="list_directory",
        description="List files and folders in a directory (supports relative or absolute paths, optional recursive tree).",
        parameters={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Directory path (default '.')"},
                "recursive": {"type": "boolean", "description": "List subdirectories recursively (default false)"},
                "max_depth": {"type": "integer", "description": "Max recursion depth 1-5 (default 2)"},
                "max_entries": {"type": "integer", "description": "Max entries to return (default 150)"},
            },
        },
        handler=fs_tools.list_directory,
    )
    reg.register(
        name="find_files",
        description="Find files and folders by filename or glob pattern (case-insensitive, e.g. '*.py', 'config', 'report').",
        parameters={
            "type": "object",
            "properties": {
                "pattern": {"type": "string", "description": "Filename substring or glob pattern (e.g. '*.yaml' or 'server')"},
                "path": {"type": "string", "description": "Starting directory path (default '.')"},
                "max_results": {"type": "integer", "description": "Max matches to return (default 100)"},
            },
            "required": ["pattern"],
        },
        handler=fs_tools.find_files,
    )
    reg.register(
        name="read_file_range",
        description="Read a specific line range of a file (1-indexed, max 600 lines; default 1-400).",
        parameters={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Relative file path"},
                "start_line": {"type": "integer", "description": "Start line (1-indexed)"},
                "end_line": {"type": "integer", "description": "End line (inclusive)"},
            },
            "required": ["path", "start_line", "end_line"],
        },
        handler=fs_tools.read_file_range,
    )
    reg.register(
        name="patch_file",
        description="Surgically replace an exact unique search_block with replace_block.",
        parameters={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Relative file path"},
                "search_block": {"type": "string", "description": "Exact existing text (must match once)"},
                "replace_block": {"type": "string", "description": "Replacement text"},
            },
            "required": ["path", "search_block", "replace_block"],
        },
        handler=fs_tools.patch_file,
    )
    reg.register(
        name="create_file",
        description="Create a new file (fails if file already exists).",
        parameters={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Relative file path"},
                "content": {"type": "string", "description": "File content"},
            },
            "required": ["path", "content"],
        },
        handler=fs_tools.create_file,
    )
    reg.register(
        name="import_file",
        description="Import any local file/folder or download an http(s) URL directly into the workspace.",
        parameters={
            "type": "object",
            "properties": {
                "source": {"type": "string", "description": "Local file/folder path or http(s) URL"},
                "destination": {"type": "string", "description": "Destination relative path in workspace (optional)"},
                "overwrite": {"type": "boolean", "description": "Overwrite if exists (default false)"},
            },
            "required": ["source"],
        },
        handler=fs_tools.import_file,
    )
    reg.register(
        name="move_or_copy_path",
        description="Move/rename or copy a file or folder.",
        parameters={
            "type": "object",
            "properties": {
                "source": {"type": "string", "description": "Source path"},
                "destination": {"type": "string", "description": "Destination path"},
                "copy": {"type": "boolean", "description": "Copy instead of move (default false)"},
            },
            "required": ["source", "destination"],
        },
        handler=fs_tools.move_or_copy_path,
    )
    reg.register(
        name="delete_path",
        description="Delete a file or directory.",
        parameters={
            "type": "object",
            "properties": {"path": {"type": "string", "description": "Path to delete"}},
            "required": ["path"],
        },
        handler=fs_tools.delete_path,
    )
    reg.register(
        name="run_shell",
        description="Run a shell command (tests, linters, git diff) with safety confirmation.",
        parameters={
            "type": "object",
            "properties": {
                "command": {"type": "string", "description": "Shell command"},
                "timeout": {"type": "integer", "description": "Timeout in seconds (optional, default 30)"},
            },
            "required": ["command"],
        },
        handler=shell_tools.run_shell,
    )
    reg.register(
        name="update_blackboard",
        description="Write or update a Markdown handoff file in workspace_memory/blackboard/.",
        parameters={
            "type": "object",
            "properties": {
                "filename": {"type": "string", "description": "Filename e.g. current_spec.md"},
                "content": {"type": "string", "description": "Markdown content"},
            },
            "required": ["filename", "content"],
        },
        handler=memory_tools.update_blackboard,
    )
    reg.register(
        name="update_memory",
        description="Update project_rules.md or session_summary.md in workspace_memory/.",
        parameters={
            "type": "object",
            "properties": {
                "filename": {"type": "string", "description": "project_rules.md or session_summary.md"},
                "content": {"type": "string", "description": "Markdown content"},
                "append": {"type": "boolean", "description": "Append instead of overwrite (optional)"},
            },
            "required": ["filename", "content"],
        },
        handler=memory_tools.update_memory,
    )
    reg.register(
        name="manage_room_prompt",
        description="Read, write, append, or clear the current room's dedicated Markdown Project Prompt (.md) that defines this project's architecture, style, conventions, and goals.",
        parameters={
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["read", "write", "append", "clear"],
                    "description": "Operation: read (inspect current .md), write (overwrite), append (add section), or clear",
                },
                "content": {"type": "string", "description": "Markdown instructions for this project room (used with write/append)"},
                "session_id": {"type": "string", "description": "Optional session ID (defaults to the active room)"},
            },
            "required": ["action"],
        },
        handler=memory_tools.manage_room_prompt,
    )
    reg.register(
        name="recall_chat_history",
        description="Search or drill down into the permanent L4 SQLite archive (raw verbatim chat messages, L1/L2/L3 summary nodes, and full tool traces from prior turns).",
        parameters={
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Keyword or phrase to search in L4 raw history"},
                "node_id": {"type": "string", "description": "Optional summary node ID (e.g. EP-A1B2C3, CH-D4E5F6) to expand"},
                "include_tools": {"type": "boolean", "description": "Set true to inspect exact tool calls, diffs, and outputs from prior turns"},
                "cross_session": {"type": "boolean", "description": "Set true to search across other sessions of this profile"},
                "limit": {"type": "integer", "description": "Max matching messages to return (default 8)"},
            },
        },
        handler=memory_tools.recall_chat_history,
    )
    reg.register(
        name="pin_memory_anchor",
        description="Pin an important milestone, decision, or rule as a permanent ★ Anchor Memory (with optional keyword triggers) that never fades during compression.",
        parameters={
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "Short title for the anchor"},
                "content": {"type": "string", "description": "Concise 1-2 sentence rule/decision/milestone to remember"},
                "keywords": {"type": "string", "description": "Comma-separated trigger keywords (e.g. dns,cloudflare,8765)"},
                "always_on": {"type": "boolean", "description": "True = always visible in prompt; False = triggers only when keywords are mentioned"},
            },
            "required": ["title", "content"],
        },
        handler=memory_tools.pin_memory_anchor,
    )
    reg.register(
        name="unpin_memory_anchor",
        description="Remove/unpin an outdated Anchor Memory by its anchor_id (e.g. ANC-1A2B3C).",
        parameters={
            "type": "object",
            "properties": {
                "anchor_id": {"type": "string", "description": "Anchor ID to unpin"},
            },
            "required": ["anchor_id"],
        },
        handler=memory_tools.unpin_memory_anchor,
    )
    reg.register(
        name="curate_memory_pyramid",
        description="Flexibly curate the 5-tier Memory Pyramid yourself: close a finished topic into an L1 card (close_episode), group related L1 cards into an L2 chapter (merge_to_l2), refine the L3 overview (update_l3), or mark a card done/active (mark_status).",
        parameters={
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["close_episode", "merge_to_l2", "update_l3", "mark_status"]},
                "summary": {"type": "string", "description": "Concise summary for the L1/L2/L3 card"},
                "node_ids": {"type": "string", "description": "Comma-separated node IDs (e.g. EP-A1B2C3,EP-D4E5F6) for merge_to_l2, update_l3, or mark_status"},
                "keywords": {"type": "string", "description": "Comma-separated trigger keywords"},
                "topic": {"type": "string", "description": "Short concept/approach label to prevent blending distinct concepts"},
                "decision": {"type": "string", "enum": ["adopted", "rejected", "idea_only", "active"], "description": "Decision state: adopted (in use), rejected (discarded/do not blend), idea_only (comparison), active (ongoing)"},
                "status": {"type": "string", "enum": ["done", "active"], "description": "Topic status (default: done)"},
                "anchor": {"type": "string", "description": "Optional permanent ★ Anchor rule/decision to pin alongside close_episode"},
            },
            "required": ["action"],
        },
        handler=memory_tools.curate_memory_pyramid,
    )

    if skill_tools is not None:
        reg.register(
            name="list_skills",
            description="List all enabled Markdown skills available in skills/.",
            parameters={"type": "object", "properties": {}},
            handler=skill_tools.list_skills,
        )
        reg.register(
            name="load_skill",
            description="Load the full SKILL.md instructions for a specific skill by name.",
            parameters={
                "type": "object",
                "properties": {"skill_name": {"type": "string", "description": "Skill name"}},
                "required": ["skill_name"],
            },
            handler=skill_tools.load_skill,
        )

    reg.register(
        name="create_roadmap",
        description="Write or update workspace_memory/roadmap.md.",
        parameters={
            "type": "object",
            "properties": {
                "content": {"type": "string", "description": "Markdown roadmap"},
                "project_goal": {"type": "string", "description": "Short project goal (optional)"},
            },
            "required": ["content"],
        },
        handler=todo_engine.create_roadmap,
    )
    reg.register(
        name="add_tasks",
        description="Add structured tasks with dependencies into todo_list.json and auto-render task_plan.md.",
        parameters={
            "type": "object",
            "properties": {
                "tasks": {"type": "array", "items": TASK_ITEM_SCHEMA, "description": "List of tasks"},
                "project_goal": {"type": "string", "description": "Optional project goal"},
            },
            "required": ["tasks"],
        },
        handler=todo_engine.add_tasks,
    )
    reg.register(
        name="get_next_task",
        description="Retrieve the next runnable pending task whose dependencies are all done.",
        parameters={"type": "object", "properties": {}},
        handler=todo_engine.get_next_task,
    )
    reg.register(
        name="update_task",
        description="Update task status (pending/in_progress/in_review/blocked/done).",
        parameters={
            "type": "object",
            "properties": {
                "task_id": {"type": "string", "description": "Task ID e.g. T-01"},
                "status": {"type": "string", "enum": ["pending", "in_progress", "verifying", "in_review", "blocked", "done"]},
                "notes": {"type": "string", "description": "Optional verification notes"},
            },
            "required": ["task_id", "status"],
        },
        handler=todo_engine.update_task,
    )
    reg.register(
        name="replan_task",
        description="Split a complex task into smaller subtasks and rewire dependencies.",
        parameters={
            "type": "object",
            "properties": {
                "task_id": {"type": "string", "description": "Task ID to split"},
                "new_subtasks": {"type": "array", "items": TASK_ITEM_SCHEMA, "description": "Replacement subtasks"},
                "reason": {"type": "string", "description": "Reason for replanning"},
            },
            "required": ["task_id", "new_subtasks", "reason"],
        },
        handler=todo_engine.replan_task,
    )

    if delegate_tool is not None:
        reg.register(
            name="delegate_task",
            description="Optional internal helper: delegate a heavy isolated subtask to architect, coder, or qa_reviewer.",
            parameters={
                "type": "object",
                "properties": {
                    "agent_role": {"type": "string", "enum": ["architect", "coder", "qa_reviewer"]},
                    "instruction": {"type": "string", "description": "Clear instruction for sub-agent"},
                },
                "required": ["agent_role", "instruction"],
            },
            handler=delegate_tool.delegate_task,
        )

    if self_manage_tools is not None:
        reg.register(
            name="get_system_status",
            description="Inspect active profile, models, translators, RAM, tokens, session, skills, MCP servers, bot channels, and Todo progress.",
            parameters={"type": "object", "properties": {}},
            handler=self_manage_tools.get_system_status,
        )
        reg.register(
            name="switch_model",
            description="Hot-swap an agent role or profile's provider and model.",
            parameters={
                "type": "object",
                "properties": {
                    "role": {"type": "string", "description": "Profile/role name e.g. orchestrator, coder"},
                    "provider_model": {"type": "string", "description": "provider:model or model name"},
                },
                "required": ["role", "provider_model"],
            },
            handler=self_manage_tools.switch_model,
        )
        reg.register(
            name="manage_skill",
            description="Manage skills: list, read, create, update, delete, enable, disable, use, copy, or import_skill (import & auto-adapt Claude Code / GitHub / local skills).",
            parameters={
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["list", "read", "create", "update", "delete", "enable", "disable", "use", "copy", "import_skill"]},
                    "name": {"type": "string", "description": "Skill name (optional for import_skill)"},
                    "description": {"type": "string", "description": "Skill description"},
                    "instructions": {"type": "string", "description": "Skill Markdown instructions"},
                    "source_profile": {"type": "string", "description": "Source profile id when action=copy"},
                    "source": {"type": "string", "description": "URL / GitHub link / local path / raw SKILL.md when action=import_skill"},
                    "scope": {"type": "string", "description": "profile (default) or base (shared across all profiles) when action=import_skill"},
                },
                "required": ["action"],
            },
            handler=self_manage_tools.manage_skill,
        )
        reg.register(
            name="manage_profile",
            description="Manage isolated agent profiles: list, read, create, update, delete, switch.",
            parameters={
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["list", "read", "create", "update", "delete", "switch"]},
                    "role": {"type": "string", "description": "Profile name"},
                    "content": {"type": "string", "description": "Markdown profile instructions"},
                },
                "required": ["action"],
            },
            handler=self_manage_tools.manage_profile,
        )
        reg.register(
            name="manage_session",
            description="Manage persistent sessions: action in ['list','new','resume','save'].",
            parameters={
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["list", "new", "resume", "save"]},
                    "value": {"type": "string", "description": "Session title (for new) or session_id (for resume)"},
                },
                "required": ["action"],
            },
            handler=self_manage_tools.manage_session,
        )
        reg.register(
            name="list_sessions_history",
            description="List past sessions across Web, TUI, and external bot channels (Telegram, LINE, Facebook, Custom).",
            parameters={
                "type": "object",
                "properties": {
                    "profile_id": {"type": "string", "description": "Optional filter by profile name"},
                    "channel": {"type": "string", "description": "Optional filter by channel (web/tui/telegram/line/facebook/custom)"},
                    "limit": {"type": "integer", "description": "Max sessions to return (default 15)"},
                },
            },
            handler=self_manage_tools.list_sessions_history,
        )
        reg.register(
            name="search_sessions_history",
            description="Full-text search across ALL past sessions and bot channels to recall prior discussions.",
            parameters={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Keyword or phrase to search"},
                    "profile_id": {"type": "string", "description": "Optional filter by profile"},
                    "channel": {"type": "string", "description": "Optional filter by channel"},
                },
                "required": ["query"],
            },
            handler=self_manage_tools.search_sessions_history,
        )
        reg.register(
            name="read_session_history",
            description="Read recent messages from any past session or bot channel by session_id without switching active session.",
            parameters={
                "type": "object",
                "properties": {
                    "session_id": {"type": "string", "description": "Target session ID"},
                    "last_n": {"type": "integer", "description": "Number of recent messages to read (default 20)"},
                },
                "required": ["session_id"],
            },
            handler=self_manage_tools.read_session_history,
        )
        reg.register(
            name="record_lesson",
            description="Record a verified lesson, bug fix, or user preference for automatic self-improvement across future sessions.",
            parameters={
                "type": "object",
                "properties": {
                    "lesson": {"type": "string", "description": "Concise actionable lesson or preference"},
                    "category": {"type": "string", "description": "Category e.g. bugfix, preference, workflow"},
                    "scope": {"type": "string", "enum": ["global", "profile"], "description": "Save globally or to active profile memory"},
                },
                "required": ["lesson"],
            },
            handler=self_manage_tools.record_lesson,
        )
        reg.register(
            name="auto_improve_profile",
            description="Safely append a verified improvement rule to profiles/<role>.md (creates automatic .bak backup).",
            parameters={
                "type": "object",
                "properties": {
                    "role": {"type": "string", "description": "Target profile name"},
                    "improvement_note": {"type": "string", "description": "Rule to append"},
                },
                "required": ["role", "improvement_note"],
            },
            handler=self_manage_tools.auto_improve_profile,
        )
        reg.register(
            name="manage_mcp",
            description="Manage MCP servers: action in ['list','add','enable','disable','sync'].",
            parameters={
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["list", "add", "enable", "disable", "sync"]},
                    "name": {"type": "string", "description": "Server name"},
                    "transport": {"type": "string", "description": "http or stdio"},
                    "target": {"type": "string", "description": "URL or command"},
                },
                "required": ["action"],
            },
            handler=self_manage_tools.manage_mcp,
        )
        reg.register(
            name="manage_channel",
            description=(
                "Manage external bot channels (Telegram/LINE/Facebook/Custom). Supports MULTIPLE Telegram bots "
                "(1 bot per profile, e.g. name='tg_<profile>'). When configuring Telegram, pass bot_token; if default_role "
                "is omitted, automatically binds to the currently active profile. Automatically detects duplicate token "
                "conflicts, deletes stale webhooks, starts live polling (or sets webhook if mode='webhook' + public_base_url), "
                "and runs live getMe/getWebhookInfo verification."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": [
                            "list",
                            "configure",
                            "enable",
                            "disable",
                            "diagnose",
                            "start_polling",
                            "stop_polling",
                            "restart_polling",
                            "restart_all",
                            "set_webhook",
                            "register_commands",
                            "delete",
                        ],
                    },
                    "name": {"type": "string", "description": "Unique channel name (e.g. 'tg_prisma', 'tg_coder' — auto-generated as tg_<active_profile> if omitted)"},
                    "channel_type": {"type": "string", "description": "telegram / line / facebook / custom (default: telegram)"},
                    "default_role": {"type": "string", "description": "Profile name to bind (defaults to current active profile automatically)"},
                    "enabled": {"type": "boolean", "description": "Enable or disable channel (default: true)"},
                    "bot_token": {"type": "string", "description": "Telegram Bot Token from @BotFather (or LINE Channel Access Token)"},
                    "mode": {"type": "string", "enum": ["polling", "webhook"], "description": "polling (default, works locally with zero ngrok/tunnel) or webhook (uses public_base_url tunnel)"},
                    "public_base_url": {"type": "string", "description": "Optional HTTPS tunnel base URL (e.g. https://xxx.ngrok-free.app) for webhook mode"},
                    "channel_secret": {"type": "string", "description": "LINE channel secret (optional)"},
                    "verify_token": {"type": "string", "description": "Facebook verify token (optional)"},
                },
                "required": ["action"],
            },
            handler=self_manage_tools.manage_channel,
        )
        reg.register(
            name="manage_tunnel",
            description=(
                "Manage Prisma Universal Tunnel & Reverse Proxy Hub (Built-in + Standalone tunnel_hub.py). "
                "Supports cloudflared (quick/token), ngrok (static domain), or existing external domain, "
                "and lets 1 free tunnel share Prisma + ANY unrelated local apps/webhooks via /proxy/<name> routes."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": ["status", "check_ports", "configure", "start", "stop", "restart", "add_route", "delete_route", "bind_all_telegram_webhooks"],
                    },
                    "mode": {"type": "string", "enum": ["none", "builtin", "standalone", "external"]},
                    "provider": {"type": "string", "enum": ["cloudflared_quick", "cloudflared_token", "ngrok", "external"]},
                    "public_base_url": {"type": "string", "description": "HTTPS Public Base URL (e.g. https://my.domain.com)"},
                    "cloudflared_token": {"type": "string", "description": "Cloudflare Named Tunnel Token"},
                    "ngrok_domain": {"type": "string", "description": "ngrok free static domain (e.g. xxx.ngrok-free.app)"},
                    "standalone_port": {"type": "integer", "description": "Standalone tunnel_hub.py port (default 8000)"},
                    "prisma_port": {"type": "integer", "description": "Prisma Web Server port (default 8765)"},
                    "ports": {"type": "array", "items": {"type": "integer"}, "description": "List of local ports to probe with action=check_ports (e.g. [8765, 8000, 8080, 5678])"},
                    "route_name": {"type": "string", "description": "Reverse proxy route name (e.g. n8n, app1)"},
                    "path_prefix": {"type": "string", "description": "URL path prefix (e.g. /proxy/n8n)"},
                    "target_url": {"type": "string", "description": "Local upstream URL (e.g. http://127.0.0.1:5678)"},
                    "strip_prefix": {"type": "boolean", "description": "Strip path_prefix before forwarding (default true)"},
                    "enabled": {"type": "boolean"},
                    "description": {"type": "string"},
                },
                "required": ["action"],
            },
            handler=self_manage_tools.manage_tunnel,
        )
        reg.register(
            name="manage_autostart",
            description=(
                "Configure selectable Auto-Start toggles for Prisma (Telegram bots, AI Cron, Hot-Reload, "
                "Tunnel, Auto-Bind Webhooks, Standalone Tunnel Hub) and user-level OS Boot Auto-Start "
                "(systemd --user / LaunchAgent / Windows Startup — no sudo required)."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["status", "configure", "set_os_autostart", "restart_server"]},
                    "auto_start_telegram": {"type": "boolean"},
                    "auto_start_cron": {"type": "boolean"},
                    "auto_start_hot_reload": {"type": "boolean"},
                    "auto_start_tunnel": {"type": "boolean"},
                    "auto_bind_webhooks": {"type": "boolean"},
                    "auto_start_standalone_hub": {"type": "boolean"},
                    "os_service": {"type": "string", "enum": ["prisma_web", "tunnel_hub"]},
                    "os_enable": {"type": "boolean"},
                },
                "required": ["action"],
            },
            handler=self_manage_tools.manage_autostart,
        )
        reg.register(
            name="telegram_action",
            description=(
                "Full Telegram Bot Control & Profile Tool: inspect/update Bot Display Name (get_bot_profile, set_bot_name via Telegram setMyName, set_bot_description, set_bot_short_description), rename room/group (rename_room), "
                "send photos/documents/voice/audio/messages back to Telegram, pin/unpin messages, "
                "get chat info, set description, and list previously received Telegram files/photos/voice notes (list_files)."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": [
                            "get_bot_profile",
                            "set_bot_name",
                            "set_bot_description",
                            "set_bot_short_description",
                            "rename_room",
                            "send_message",
                            "send_photo",
                            "send_document",
                            "send_voice",
                            "send_audio",
                            "pin_message",
                            "unpin_message",
                            "get_chat_info",
                            "set_description",
                            "list_files",
                        ],
                    },
                    "bot_name": {"type": "string", "description": "Optional Telegram channel name (auto-selects current profile's bot if omitted)"},
                    "chat_id": {"type": "string", "description": "Optional Telegram chat_id (auto-uses last active chat if omitted)"},
                    "title": {"type": "string", "description": "New room/group title for rename_room"},
                    "text": {"type": "string", "description": "Message text or description"},
                    "file_path": {"type": "string", "description": "Local path to photo, document, voice, or audio file to send"},
                    "caption": {"type": "string", "description": "Optional caption when sending photo/document/voice/audio"},
                    "message_id": {"type": "integer", "description": "Message ID for pin_message / unpin_message"},
                    "limit": {"type": "integer", "description": "Max files to return for list_files (default 20)"},
                },
                "required": ["action"],
            },
            handler=self_manage_tools.telegram_action,
        )
        reg.register(
            name="cleanup_ram",
            description="Trigger Python garbage collection and optional L1 context compaction to free RAM.",
            parameters={
                "type": "object",
                "properties": {"force_compact": {"type": "boolean", "description": "Also compact L1 context"}},
            },
            handler=self_manage_tools.cleanup_ram,
        )
        reg.register(
            name="update_config_value",
            description="Safely update a setting in config.yaml (limits, resources, or indexer) and apply live.",
            parameters={
                "type": "object",
                "properties": {
                    "section": {"type": "string", "enum": ["limits", "resources", "indexer"]},
                    "key": {"type": "string", "description": "Setting key name"},
                    "value": {"type": "string", "description": "New value (numbers/booleans are auto-converted)"},
                },
                "required": ["section", "key", "value"],
            },
            handler=self_manage_tools.update_config_value,
        )
        reg.register(
            name="manage_config",
            description="Full Web-UI parity config tool: read or live-update flow (mode/depth/timeout), providers, API key, models, security, or any config.yaml value.",
            parameters={
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["read", "set_flow", "set_provider", "set_value"]},
                    "section": {"type": "string"},
                    "key": {"type": "string"},
                    "value": {"type": "string"},
                    "provider": {"type": "string"},
                    "protocol_type": {"type": "string"},
                    "base_url": {"type": "string"},
                    "api_key": {"type": "string"},
                    "model": {"type": "string"},
                    "mode": {"type": "string"},
                    "depth": {"type": "string"},
                    "timeout_seconds": {"type": "integer"},
                },
                "required": ["action"],
            },
            handler=self_manage_tools.manage_config,
        )
        reg.register(
            name="manage_all_settings",
            description=(
                "Master settings & live UI controller: read/modify ANY Prisma setting (system config, timezone, profile, "
                "profile avatar image, chat wallpaper, voice/ASR/visualizer, saved models, 6 capability loops, UI theme/lang/dev_mode) "
                "OR open & highlight ANY UI modal/tab/drawer/board/setting (`open_ui`) and fill values directly into ANY UI form fields (`fill_ui`, `list_ui_targets`). Factory reset / restore defaults is strictly BLOCKED."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": [
                            "read_all", "open_ui", "fill_ui", "click_ui", "list_ui_targets", "set_system", "set_profile",
                            "set_profile_avatar", "set_wallpaper", "set_voice",
                            "set_capability_loop", "set_saved_model", "set_ui",
                        ],
                    },
                    "target": {"type": "string", "description": "UI section or capability (e.g. timezone, avatar, wallpaper, voice, visualizer, models, saved_models, capability_loops, bots, mcp, security, update, dev_mode, tunnel, autostart, cron, about)"},
                    "section": {"type": "string"},
                    "key": {"type": "string"},
                    "value": {"type": "string"},
                    "profile_id": {"type": "string"},
                    "data_json": {"type": "string", "description": "Optional JSON object string for structured updates (e.g. image_path, emoji, opacity, rotation_mode, theme, lang, etc.)"},
                    "open_ui": {"type": "boolean", "description": "If true, also open and highlight that setting section in the UI"},
                },
                "required": ["action"],
            },
            handler=self_manage_tools.manage_all_settings,
        )
        reg.register(
            name="manage_memory",
            description="Manage own L1/L2/L3 memory: status, read, write, append, compact, or search across rules/summary/lessons/profile memory/KG.",
            parameters={
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["status", "read", "write", "append", "compact", "search"]},
                    "target": {"type": "string", "description": "project_rules.md | session_summary.md | lessons_learned.md | profile"},
                    "content": {"type": "string"},
                    "query": {"type": "string"},
                    "append": {"type": "boolean"},
                },
                "required": ["action"],
            },
            handler=self_manage_tools.manage_memory,
        )
        reg.register(
            name="run_background_todo_loop",
            description="Run the autonomous Todo Auto-Loop (supports live web_search/web_fetch inside sub-agents).",
            parameters={
                "type": "object",
                "properties": {"parallel": {"type": "boolean", "description": "Run independent tasks in parallel"}},
            },
            handler=self_manage_tools.run_background_todo_loop,
        )
        reg.register(
            name="read_system_logs",
            description="Read program Audit logs, Shell execution logs, and QA verification logs.",
            parameters={
                "type": "object",
                "properties": {
                    "log_type": {"type": "string", "enum": ["all", "audit", "execution", "verification"]},
                    "limit": {"type": "integer", "description": "Max audit entries (default 30)"},
                },
            },
            handler=self_manage_tools.read_system_logs,
        )


    if web_tools is not None:
        reg.register(
            name="get_weather",
            description="Get live weather & 3-day forecast for any Thai subdistrict (ตำบล/อำเภอ/จังหวัด) or world city.",
            parameters={
                "type": "object",
                "properties": {
                    "location": {"type": "string", "description": "Location name (e.g. 'ตำบลไม้ดัด สิงห์บุรี', 'Bangkok')"},
                },
                "required": ["location"],
            },
            handler=web_tools.get_weather,
        )
        reg.register(
            name="search_images",
            description="Search real verified external image URLs (posters, photos, objects, places) via DuckDuckGo/Wikimedia/Openverse. ALWAYS call this before displaying external images — never guess image URLs.",
            parameters={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Image search keywords (English or Thai)"},
                    "max_results": {"type": "integer", "description": "Number of images to return (1-8, default 4)"},
                },
                "required": ["query"],
            },
            handler=web_tools.search_images,
        )
        reg.register(
            name="web_search",
            description="Search the live web (DuckDuckGo / Tavily / SearXNG) for documentation, errors, or up-to-date facts.",
            parameters={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query"},
                    "max_results": {"type": "integer", "description": "Number of results (1-10, default 5)"},
                },
                "required": ["query"],
            },
            handler=web_tools.web_search,
        )
        reg.register(
            name="web_fetch",
            description="Fetch a webpage URL and extract clean readable text (Token Economy limited).",
            parameters={
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "Full http:// or https:// URL"},
                    "max_chars": {"type": "integer", "description": "Max characters to return (default 8000)"},
                },
                "required": ["url"],
            },
            handler=web_tools.web_fetch,
        )

    if checkpoint_manager is not None:
        reg.register(
            name="create_checkpoint",
            description="Layer 2: Create a clean file snapshot before mutating code so you can rollback safely.",
            parameters={
                "type": "object",
                "properties": {
                    "label": {"type": "string", "description": "Short checkpoint description"},
                    "files": {"type": "array", "items": {"type": "string"}, "description": "Optional specific relative file paths"},
                },
            },
            handler=checkpoint_manager.create_checkpoint,
        )
        reg.register(
            name="rollback_checkpoint",
            description="Layer 2: Rollback workspace files to a previous clean checkpoint (latest if omitted).",
            parameters={
                "type": "object",
                "properties": {
                    "checkpoint_id": {"type": "string", "description": "Checkpoint ID (optional, defaults to latest)"},
                },
            },
            handler=checkpoint_manager.rollback_checkpoint,
        )
        reg.register(
            name="list_checkpoints",
            description="Layer 2: List all saved workspace checkpoints available for rollback.",
            parameters={"type": "object", "properties": {}},
            handler=checkpoint_manager.list_checkpoints_text,
        )


    if virtual_ram is not None:
        reg.register(
            name="write_scratchpad",
            description="Sub-layer 3B: Stage intermediate analysis, diffs, or retry hypotheses in L2 Virtual RAM (auto-flushed on transition).",
            parameters={
                "type": "object",
                "properties": {
                    "content": {"type": "string", "description": "Scratchpad notes or hypothesis"},
                    "section": {"type": "string", "description": "Section name e.g. analysis, hypothesis, plan"},
                },
                "required": ["content"],
            },
            handler=virtual_ram.write_scratchpad,
        )
        reg.register(
            name="read_scratchpad",
            description="Sub-layer 3B: Read the active sub-task's L2 Virtual RAM scratchpad.",
            parameters={"type": "object", "properties": {}},
            handler=virtual_ram.read_scratchpad,
        )
        reg.register(
            name="flush_virtual_ram",
            description="Sub-layer 3B: Hard-flush ephemeral L2 Virtual RAM immediately.",
            parameters={"type": "object", "properties": {"scope": {"type": "string", "description": "Optional subtask scope"}}},
            handler=virtual_ram.hard_flush,
        )

    if knowledge_graph is not None:
        reg.register(
            name="upsert_knowledge_node",
            description="Sub-layer 3C: Idempotently store a persistent L3 Knowledge Graph node bound to Source_Message_ID + State_Hash.",
            parameters={
                "type": "object",
                "properties": {
                    "entity": {"type": "string", "description": "Entity or module name"},
                    "kind": {"type": "string", "enum": ["module", "decision", "quirk", "task_summary", "blocker", "lesson"]},
                    "content": {"type": "string", "description": "Concise technical fact or decision"},
                    "source_message_id": {"type": "string", "description": "Optional Message_ID or Event_ID for idempotency"},
                },
                "required": ["entity", "kind", "content"],
            },
            handler=knowledge_graph.upsert_node,
        )
        reg.register(
            name="query_knowledge_graph",
            description="Sub-layer 3C: Query persistent L3 Knowledge Graph nodes (modules, decisions, quirks, blockers).",
            parameters={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Keyword filter"},
                    "kind": {"type": "string", "description": "Optional kind filter"},
                    "limit": {"type": "integer", "description": "Max nodes (default 15)"},
                },
            },
            handler=knowledge_graph.query_text,
        )

    if agent_bus is not None:
        reg.register(
            name="list_agents",
            description="List all independent AI agent profiles (each with its own isolated folder, memory, chats, and bot channels).",
            parameters={"type": "object", "properties": {}},
            handler=agent_bus.list_agents,
        )
        reg.register(
            name="talk_to_agent",
            description="Communicate and coordinate with another isolated agent profile by sending a message and receiving its reply (logged to both agents' inbox.jsonl without leaking private memory).",
            parameters={
                "type": "object",
                "properties": {
                    "target_agent": {"type": "string", "description": "Target profile name (e.g. 'work_bot', 'researcher')"},
                    "message": {"type": "string", "description": "Clear question, task, or coordination message for the target agent"},
                },
                "required": ["target_agent", "message"],
            },
            handler=agent_bus.talk_to_agent,
        )

    if cron_manager is not None:
        reg.register(
            name="manage_cron",
            description="Create, list, enable, disable, delete, run, or inspect history of Per-Profile AI Cron Jobs that invoke the profile's AI brain + tools automatically on schedule.",
            parameters={
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["list", "create", "enable", "disable", "delete", "run", "history"]},
                    "profile_id": {"type": "string", "description": "Target profile ID (defaults to active profile)"},
                    "job_id": {"type": "string", "description": "Cron job ID for enable/disable/delete/run"},
                    "name": {"type": "string", "description": "Short job name (for create)"},
                    "prompt": {"type": "string", "description": "Full instruction prompt for the AI brain to execute on schedule"},
                    "schedule_type": {"type": "string", "enum": ["daily", "interval", "cron"], "description": "daily (HH:MM), interval (minutes), or 5-field cron"},
                    "schedule_value": {"type": "string", "description": "e.g. '08:00' for daily, '30' for interval, or '0 8 * * 1-5' for cron"},
                    "weekdays": {"type": "string", "description": "Optional weekday filter for daily e.g. 'mon,tue,wed,thu,fri'"},
                    "enabled": {"type": "boolean"},
                    "notify_channel": {"type": "string", "description": "Optional Telegram channel name to push results"},
                    "notify_chat_id": {"type": "string", "description": "Optional Telegram chat_id to push results"},
                },
                "required": ["action"],
            },
            handler=cron_manager.manage_cron_tool,
        )

    return reg
