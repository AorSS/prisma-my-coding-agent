"""Native ReAct Orchestrator with Isolated Multi-Profiles, Auto Self-Improvement, Cross-Session Recall, and Parallel DAG Todo Loop."""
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
from src.tools.desktop_tools import register_desktop_tools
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
from src.agents.orchestrator_parts.profile_config import OrchestratorMixin01
from src.agents.orchestrator_parts.profile_presets import OrchestratorMixin02
from src.agents.orchestrator_parts.profile_voice_config import OrchestratorMixin03
from src.agents.orchestrator_parts.voice_session_credentials import OrchestratorMixin04
from src.agents.orchestrator_parts.profile_lifecycle import OrchestratorMixin05
from src.agents.orchestrator_parts.self_evolution import OrchestratorMixin06
from src.agents.orchestrator_parts.session_and_ram import OrchestratorMixin07
from src.agents.orchestrator_parts.todo_dag_loop import OrchestratorMixin08
from src.agents.orchestrator_parts.chat_and_workspace import OrchestratorMixin09


class Orchestrator(OrchestratorMixin01, OrchestratorMixin02, OrchestratorMixin03, OrchestratorMixin04, OrchestratorMixin05, OrchestratorMixin06, OrchestratorMixin07, OrchestratorMixin08, OrchestratorMixin09):
    """Top-level coordinator supporting Native ReAct Loops, Isolated Profiles, Auto Self-Improvement, and Persistent Sessions."""

    def __init__(
        self,
        config: AppConfig,
        workspace_root: str | Path,
        profiles_dir: str | Path,
        workspace_memory_dir: str | Path | None = None,
        skills_dir: str | Path | None = None,
        config_path: str | Path | None = None,
        llm_client: LLMClient | None = None,
        on_diff: Callable[[str, str], None] | None = None,
        on_event: Callable[[str, str], None] | None = None,
        confirm_shell_fn: Callable[[str], bool] | None = None,
        confirm_external_fn: Callable[[str, str], bool] | None = None,
        approve_plan_fn: Callable[[str, str], bool] | None = None,
    ) -> None:
        self.core_config = config
        self.config = config
        self._has_custom_llm = llm_client is not None
        self._profile_skill_managers: dict[str, SkillManager] = {}
        self.config_path = Path(config_path).resolve() if config_path else None
        self.workspace_root = Path(workspace_root).resolve()
        self.profiles_dir = Path(profiles_dir).resolve()
        self.skills_dir = (
            Path(skills_dir).resolve()
            if skills_dir is not None
            else (self.profiles_dir.parent / "skills").resolve()
        )
        self.memory_dir = (
            Path(workspace_memory_dir).resolve()
            if workspace_memory_dir is not None
            else (self.workspace_root / "workspace_memory").resolve()
        )
        self.memory_dir.mkdir(parents=True, exist_ok=True)
        (self.memory_dir / "blackboard").mkdir(parents=True, exist_ok=True)

        self.llm_client = llm_client or LLMClient(config)
        self.on_event = on_event
        self.approve_plan_fn = approve_plan_fn
        self._todo_lock = threading.RLock()
        self._session_lock = threading.RLock()

        self.resource_guard = ResourceGuard(
            max_ram_mb=config.resources.max_ram_mb,
            warn_ram_ratio=config.resources.warn_ram_ratio,
            max_upload_mb=config.resources.max_upload_mb,
        )
        self.skill_manager = SkillManager(self.skills_dir)
        self.session_manager = SessionManager(self.memory_dir)
        self.room_manager = RoomManager(self.memory_dir)
        self.stage_state: dict[str, Any] = default_stage_state()

        active_session = self.session_manager.ensure_active_session()
        resumed_prof = str(active_session.get("profile_id") or "prisma").strip().lower()
        if not (self.profiles_dir / f"{resumed_prof}.md").exists():
            avail_profs = [p.stem for p in sorted(self.profiles_dir.glob("*.md"))]
            if avail_profs:
                resumed_prof = avail_profs[0]
        self.active_profile: str = resumed_prof
        if not self._has_custom_llm and hasattr(self.llm_client, "_profile_id"):
            self.llm_client._profile_id = self.active_profile
            self.llm_client._library_provider = lambda cap, _p=self.active_profile: self.list_profile_models_for_capability(_p, cap)

        def _default_summarize(prompt: str) -> str:
            return self.llm_client.summarize(self.config.models.compressor, prompt)
        self._summarize_fn = _default_summarize
        self.active_channel: str = str(active_session.get("channel") or "web").strip().lower()

        self.memory = MemoryManager(
            role=self.active_profile,
            config=self.config,
            profiles_dir=self.profiles_dir,
            workspace_memory_dir=self.memory_dir,
            summarize_fn=self._summarize_fn,
            skill_manager=self.skill_manager,
        )
        if not self._has_custom_llm and hasattr(self, "get_profile_summarize_fn"):
            self._summarize_fn = self.get_profile_summarize_fn(self.active_profile)
            self.memory.summarize_fn = self._summarize_fn
        self.memory.l1_messages = list(active_session.get("l1_messages", []))
        self.memory.loaded_skills = list(active_session.get("loaded_skills", []))
        self.memory.active_session_meta = {"id": active_session.get("id", ""), "title": active_session.get("title", ""), "channel": self.active_channel}

        self.checkpoint_manager = CheckpointManager(self.workspace_root, self.memory_dir)
        self.memory.get_agent_workspace_dir(self.active_profile)
        self.fs_tools = FileSystemTools(
            self.workspace_root,
            on_diff=on_diff,
            on_before_write=self.checkpoint_manager.record_pre_mutation,
            allow_external_read=self.config.security.allow_external_read,
            allow_external_write=self.config.security.allow_external_write,
            confirm_external_fn=confirm_external_fn,
            get_default_create_dir_fn=self._resolve_thread_profile_workspace_dir,
        )
        self.search_tools = SearchTools(self.workspace_root, self.memory_dir, self.config.indexer)
        self.structured_logs = StructuredLogManager(self.memory_dir)
        self.shell_tools = ShellTools(
            workspace_root=self.workspace_root,
            read_only_whitelist=self.config.shell.read_only_whitelist,
            max_output_lines=self.config.limits.max_tool_output_lines,
            confirm_fn=confirm_shell_fn,
            on_output=self.structured_logs.log_execution,
        )
        self.memory_tools = MemoryTools(self.memory_dir)
        self.memory_tools.attach_pyramid(
            self.memory.pyramid,
            self.session_manager,
            get_active_session_fn=self.get_active_session_id,
            get_active_profile_fn=lambda: self.active_profile,
        )
        self.skill_tools = SkillTools(self.skill_manager, get_profile_skill_manager_fn=self.get_profile_skill_manager)
        self.mcp_manager = MCPManager(self.config.mcp_servers)
        self.bot_bridge = BotBridgeManager(channels=self.config.channels)
        from src.port_manager import DEFAULT_HUB_PORT, DEFAULT_WEB_PORT, load_saved_ports
        _saved_ports = load_saved_ports(project_root=self.profiles_dir.parent, state_path=self.memory_dir / "runtime_ports.json")
        _init_web_port = int(_saved_ports.get("web_port") or DEFAULT_WEB_PORT)
        _init_hub_port = int(_saved_ports.get("hub_port") or DEFAULT_HUB_PORT)
        self.tunnel_manager = TunnelProxyManager(self.memory_dir / "tunnel_hub.json", prisma_port=_init_web_port)
        if _saved_ports.get("hub_port"):
            self.tunnel_manager.standalone_port = _init_hub_port
        self.autostart_manager = AutostartManager(
            self.memory_dir / "autostart_config.json",
            project_root=self.profiles_dir.parent,
            workspace_root=self.workspace_root,
            config_path=config_path,
            web_port=_init_web_port,
            hub_port=_init_hub_port,
        )
        self.virtual_ram = VirtualRAMManager(self.memory_dir)
        self.knowledge_graph = KnowledgeGraphManager(self.memory_dir)
        self.web_tools = WebTools(
            provider=config.web_search.provider,
            api_key=config.web_search.api_key,
            api_key_env=config.web_search.api_key_env,
            base_url=config.web_search.base_url,
            timeout_seconds=config.web_search.timeout_seconds,
        )
        self.self_manage_tools = SelfManageTools(self, config_path=config_path)
        self.agent_bus = AgentBus(self)
        self.cron_manager = CronManager(self)

        def _on_task_done(task_id: str, title: str, notes: str) -> None:
            self.memory.flush_after_task(task_id, title, notes)
            self.save_session()
            self.resource_guard.cleanup_memory(self.memory, force_compact=False)
            self._emit("flush", f"[{self.active_profile}] Flushed L1 memory after completing {task_id}.")

        self.todo_engine = TodoEngine(
            workspace_memory_dir=self.memory_dir,
            max_concurrent_in_progress=self.config.limits.max_concurrent_in_progress_tasks,
            max_verifier_retries=self.config.limits.max_verifier_retries,
            on_task_done=_on_task_done,
            on_plan_created=approve_plan_fn,
        )

        def _on_delegate(role: str, instruction: str) -> None:
            label = ROLE_DISPLAY_NAME.get(role, role)
            preview = instruction.strip().splitlines()[0][:100]
            self._emit("delegate", f"[{self.active_profile} -> {label}] {preview}")

        self.delegate_tool = DelegateTool(
            spawn_subagent_fn=self._spawn_subagent,
            max_delegation_depth=self.config.limits.max_delegation_depth,
            on_delegate=_on_delegate,
        )

        self.registry: ToolRegistry = build_default_registry(
            fs_tools=self.fs_tools,
            search_tools=self.search_tools,
            shell_tools=self.shell_tools,
            todo_engine=self.todo_engine,
            memory_tools=self.memory_tools,
            delegate_tool=self.delegate_tool,
            skill_tools=self.skill_tools,
            self_manage_tools=self.self_manage_tools,
            web_tools=self.web_tools,
            checkpoint_manager=self.checkpoint_manager,
            virtual_ram=self.virtual_ram,
            knowledge_graph=self.knowledge_graph,
            agent_bus=self.agent_bus,
            cron_manager=self.cron_manager,
        )

        register_stage_tools(self.registry, self)
        register_desktop_tools(self.registry, self)
        self.agent = BaseAgent(
            role=self.active_profile,
            config=self.config,
            llm_client=self.llm_client,
            memory_manager=self.memory,
            tool_registry=self.registry,
            delegation_depth=0,
            on_event=self.on_event,
        )
        self._sync_active_profile_runtime(self.active_profile)

    def _resolve_thread_profile_workspace_dir(self) -> Path:
        """Resolve the default workspace/ folder for the active thread's profile (safe across parallel Web/Telegram/Cron runs)."""
        try:
            from src.tools.memory_tools import get_memory_tool_context
            _, tl_prof = get_memory_tool_context()
            if tl_prof:
                return self.memory.get_agent_workspace_dir(tl_prof)
        except Exception:
            return self.memory.get_agent_workspace_dir(self.active_profile)
        return self.memory.get_agent_workspace_dir(self.active_profile)
