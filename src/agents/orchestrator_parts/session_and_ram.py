"""Modular mixin part 07 for Orchestrator."""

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


class OrchestratorMixin07:
    def _auto_self_improve_after_run(self, prompt: str) -> None:
        """Deterministic post-run self-improvement hook when a run recovered from errors or was steered."""
        if not getattr(self.config.limits, "auto_self_improve", True):
            return
        if self.agent.last_run_had_errors and not self.agent.last_run_stopped:
            err_tools = [t["name"] for t in self.agent.last_tool_traces if t.get("status") == "error"]
            if err_tools:
                self.record_lesson(
                    f"Profile @{self.active_profile} encountered tool error(s) in {sorted(set(err_tools))} while handling '{prompt[:60]}' and recovered in-loop.",
                    category="auto_recovery",
                    scope="global",
                )
        if self.agent.last_run_was_steered:
            self.record_lesson(
                f"User injected mid-run steering while @{self.active_profile} worked on '{prompt[:60]}' — prioritize checking user constraints early.",
                category="auto_steering",
                scope="profile",
            )

    def get_ram_stats(self) -> dict[str, Any]:
        return self.resource_guard.get_ram_stats()

    def cleanup_memory(self, force_compact: bool = False) -> dict[str, Any]:
        res = self.resource_guard.cleanup_memory(self.memory, force_compact=force_compact)
        if res.get("compacted"):
            self.save_session()
        return res

    def reload_config_in_place(self, config_path: str | Path | None = None) -> AppConfig:
        """Reload config.yaml in-place onto all active components without dropping sessions or controllers."""
        target = Path(config_path).resolve() if config_path else self.config_path
        if target is None or not target.exists():
            return self.config
        fresh = load_config(target)
        self.core_config = fresh
        self.config = self.get_profile_config(self.active_profile)
        if hasattr(self.llm_client, "reload_config"):
            self.llm_client.reload_config(fresh)
        self.memory.config = fresh
        self.agent.config = fresh
        self.fs_tools.allow_external_read = fresh.security.allow_external_read
        self.fs_tools.allow_external_write = fresh.security.allow_external_write
        self.shell_tools.read_only_whitelist = [w.strip() for w in fresh.shell.read_only_whitelist if w.strip()]
        self.shell_tools.max_output_lines = fresh.limits.max_tool_output_lines
        self.search_tools.indexer_config = fresh.indexer
        self.resource_guard.max_ram_mb = fresh.resources.max_ram_mb
        self.resource_guard.warn_ram_ratio = fresh.resources.warn_ram_ratio
        self.resource_guard.max_upload_mb = fresh.resources.max_upload_mb
        self.todo_engine.max_concurrent_in_progress = fresh.limits.max_concurrent_in_progress_tasks
        self.todo_engine.max_verifier_retries = fresh.limits.max_verifier_retries
        self.delegate_tool.max_delegation_depth = fresh.limits.max_delegation_depth
        self.web_tools.provider = fresh.web_search.provider
        self.web_tools.api_key = fresh.web_search.api_key
        self.web_tools.api_key_env = fresh.web_search.api_key_env
        self.web_tools.base_url = fresh.web_search.base_url
        self.web_tools.timeout_seconds = fresh.web_search.timeout_seconds
        if hasattr(self, "bot_bridge") and self.bot_bridge is not None and hasattr(self.bot_bridge, "sync_channels_from_config"):
            try:
                self.bot_bridge.sync_channels_from_config(fresh.channels)
            except Exception:
                pass
        self._emit("hot_reload", f"Hot-reloaded config.yaml (MaxReq={fresh.limits.max_request_tokens:,}, Auto@{int(round(fresh.limits.compact_threshold_ratio*100))}%)")
        return fresh

    def set_role_model(self, role: str, spec: str) -> str:
        role_key = role.strip().lower()
        current = self.config.models.for_role(role_key)
        if ":" in spec:
            provider_name, model_name = spec.split(":", 1)
            provider_name = provider_name.strip()
            model_name = model_name.strip()
            if provider_name not in self.config.providers:
                return (
                    f"ERROR: Provider '{provider_name}' is not in config.yaml. "
                    f"Available: {sorted(self.config.providers.keys())}"
                )
        else:
            provider_name = current.provider
            model_name = spec.strip()

        updated = RoleModelConfig(
            provider=provider_name,
            model=model_name,
            supports_tools=current.supports_tools,
            supports_temperature=current.supports_temperature,
            max_tokens=current.max_tokens,
            extra_params=dict(current.extra_params),
        )
        self.config.models.set_role(role_key, updated)
        return f"OK: Role '{role_key}' switched to {updated.display_name}."

    def new_session(
        self,
        title: str = "New Session",
        profile_id: str | None = None,
        channel: str = "web",
    ) -> dict[str, Any]:
        with self._session_lock:
            if self.memory.l1_messages:
                self.save_session()
            target_profile = (profile_id or self.active_profile or "orchestrator").strip().lower()
            sess = self.session_manager.create_session(
                title=title,
                profile_id=target_profile,
                channel=channel,
            )
            self.active_profile = target_profile
            self.active_channel = channel
            self._sync_active_profile_runtime(target_profile)
            self.memory.l1_messages = []
            self.memory.raw_messages = []
            self.memory.loaded_skills = []
            if hasattr(self.memory, "work_ledger"):
                self.memory.work_ledger = {}
            self.memory.active_session_meta = {"id": sess["id"], "title": sess.get("title", ""), "channel": channel}
            return sess

    def resume_session(self, session_id: str) -> dict[str, Any]:
        with self._session_lock:
            target_id = self.session_manager._resolve_session_id(session_id)
            current_id = self.session_manager.active_session_id
            # Only persist the OLD session when switching away to a DIFFERENT room (never overwrite target_id before loading!)
            if current_id and current_id != target_id and self.memory.l1_messages:
                self.save_session(session_id=current_id)
            sess = self.session_manager.load_session(target_id, activate=True)
            self.active_profile = str(sess.get("profile_id") or "orchestrator").strip().lower()
            self.active_channel = str(sess.get("channel") or "web").strip().lower()
            self._sync_active_profile_runtime(self.active_profile)
            self.memory.l1_messages = list(sess.get("l1_messages", []))
            self.memory.raw_messages = list(sess.get("raw_messages") or sess.get("l1_messages", []))
            self.memory.loaded_skills = list(sess.get("loaded_skills", []))
            self.memory.active_session_meta = {
                "id": sess["id"],
                "title": sess.get("title", ""),
                "channel": self.active_channel,
            }
            return sess

    def save_session(self, session_id: str | None = None, allow_empty: bool = False) -> dict[str, Any]:
        with self._session_lock:
            return self.session_manager.save_session(
                l1_messages=self.memory.l1_messages,
            raw_messages=self.memory.raw_messages,
                loaded_skills=self.memory.loaded_skills,
                profile_id=self.active_profile,
                channel=self.active_channel,
                session_id=session_id,
                allow_empty=allow_empty,
            )

    def list_sessions(
        self,
        profile_id: str | None = None,
        channel: str | None = None,
        query: str | None = None,
    ) -> list[dict[str, Any]]:
        return self.session_manager.list_sessions(
            profile_id=profile_id,
            channel=channel,
            query=query,
        )

    def get_active_session_id(self) -> str:
        return self.session_manager.active_session_id or "-"

    def use_skill(self, skill_name: str) -> str:
        sm = self.get_profile_skill_manager(self.active_profile)
        content = sm.load_skill(skill_name, role=self.active_profile)
        if content.startswith("ERROR:") or content.startswith("PERMISSION_DENIED:"):
            return content
        self.memory.add_message({"role": "user", "content": f"[Activated Skill: {skill_name}]\n\n{content}"})
        if skill_name not in self.memory.loaded_skills:
            self.memory.loaded_skills.append(skill_name)
        self.save_session()
        return f"OK: Loaded skill '{skill_name}' into active session."

    def plan_project(self, goal: str) -> str:
        self._emit("loop", f"[Outer Loop] Planning project goal: {goal}")
        if not (self.memory_dir / "repo_map.md").exists():
            self.refresh_repo_map()

        arch_instruction = (
            f"เป้าหมายงาน: {goal}\n"
            "1. เรียก get_repo_map() และอ่านเฉพาะไฟล์/บรรทัดที่เกี่ยวข้องด้วย read_file_range\n"
            "2. เขียนสเปกทางเทคนิคที่ระบุชื่อไฟล์ ฟังก์ชัน และแนวทางแก้ลง blackboard/current_spec.md\n"
            "3. สรุปสเปกสั้นๆ ส่งกลับให้ Orchestrator"
        )
        arch_summary = self.delegate_tool.delegate_task("architect", arch_instruction, current_depth=0)

        plan_prompt = (
            f"สำรวจโค้ดและเขียนสเปกลง blackboard/current_spec.md แล้ว:\n{arch_summary}\n\n"
            f"จากเป้าหมาย: {goal}\n"
            "ให้เรียก create_roadmap() เพื่อบันทึกแผนภาพรวมลง roadmap.md และเรียก add_tasks() "
            "เพื่อแตกงานย่อยพร้อม depends_on ลง todo_list.json จากนั้นหยุดรอผู้ใช้ยืนยัน"
        )
        reply = self.agent.run(plan_prompt)
        self.save_session()
        return reply

