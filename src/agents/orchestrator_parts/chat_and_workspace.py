"""Modular mixin part 09 for Orchestrator."""

from __future__ import annotations

import re
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
from src.agents.agent_bus import AgentBus
from src.scheduler.cron_manager import CronManager
from src.agents.base_agent import BaseAgent
from src.agents.execution_controller import ExecutionController
from src.channels.bot_bridge import BotBridgeManager
from src.channels.tunnel_manager import TunnelProxyManager
from src.autostart_manager import AutostartManager
from src.config_loader import AppConfig, RoleModelConfig, deep_merge_dicts, load_config, load_config_from_dict, load_yaml_dict
from src.llm_client import LLMClient
from src.mcp.mcp_client import MCPManager
from src.memory.memory_manager import MemoryManager
from src.memory.resource_guard import ResourceGuard
from src.memory.session_manager import SessionManager
from src.memory.room_manager import RoomManager
from src.memory.knowledge_graph import KnowledgeGraphManager
from src.memory.structured_logs import StructuredLogManager, digest_error_output
from src.memory.virtual_ram import VirtualRAMManager
from src.skills.skill_manager import SkillManager
from src.tools.delegate_tool import DelegateTool
from src.tools.fs_tools import FileSystemTools
from src.tools.memory_tools import MemoryTools
from src.tools.registry import ToolRegistry, build_default_registry
from src.tools.stage_tools import default_stage_state, register_stage_tools
from src.tools.search_tools import SearchTools
from src.tools.self_manage_tools import SelfManageTools
from src.tools.shell_tools import ShellTools
from src.tools.skill_tools import SkillTools
from src.tools.checkpoint_tools import CheckpointManager
from src.tools.todo_tools import TodoEngine
from src.tools.web_tools import WebTools
ROLE_DISPLAY_NAME = {
    "architect": "Architect",
    "coder": "Coder",
    "qa_reviewer": "QA",
    "orchestrator": "Orchestrator",
}

from src.agents.orchestrator_parts.models import parse_qa_verdict


class OrchestratorMixin09:
    def handle_user_message(
        self,
        prompt: str,
        controller: ExecutionController | None = None,
        append_user_message: bool = True,
        mode: str | None = None,
        depth: str | None = None,
    ) -> str:
        target_sid = self.session_manager.active_session_id
        reply = self.agent.run(
            prompt,
            controller=controller,
            append_user_message=append_user_message,
            mode=mode,
            depth=depth,
        )
        self._auto_self_improve_after_run(prompt)
        if target_sid and self.session_manager.active_session_id == target_sid:
            self.save_session(session_id=target_sid)
        elif not target_sid:
            self.save_session()
        self.resource_guard.cleanup_memory(self.memory, force_compact=False)
        return reply

    def refresh_repo_map(self) -> str:
        return self.search_tools.get_repo_map(refresh=True)

    def get_roadmap(self) -> str:
        path = self.memory_dir / "roadmap.md"
        if not path.exists():
            return "(ยังไม่มี roadmap.md ใน workspace_memory)"
        return path.read_text(encoding="utf-8")

    def get_todo_data(self) -> dict[str, Any]:
        return self.todo_engine.load_data()

    def force_compact(self) -> tuple[bool, dict[str, Any]]:
        did_compact = self.memory.maybe_auto_compact(force=True)
        if did_compact:
            self.save_session()
        return did_compact, self.memory.get_token_usage()

    def get_token_usage(self) -> dict[str, Any]:
        return self.memory.get_token_usage()

