"""Modular mixin part 01 for Orchestrator."""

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


class OrchestratorMixin01:
    def _emit(self, event_type: str, message: str) -> None:
        if hasattr(self, "structured_logs"):
            self.structured_logs.log_audit(event_type, getattr(self, "active_profile", "orchestrator"), message)
        if self.on_event is not None:
            self.on_event(event_type, message)

    def _spawn_subagent(self, role: str, instruction: str, depth: int) -> str:
        caller_sid, caller_prof = None, None
        try:
            from src.tools.memory_tools import get_memory_tool_context
            caller_sid, caller_prof = get_memory_tool_context()
        except Exception:
            pass
        eff_prof = caller_prof or self.active_profile
        sub_cfg = self.get_profile_config(eff_prof)
        sub_llm = self.get_profile_llm_client(eff_prof)
        sub_sm = self.get_profile_skill_manager(eff_prof)
        sub_memory = MemoryManager(
            role=role,
            config=sub_cfg,
            profiles_dir=self.profiles_dir,
            workspace_memory_dir=self.memory_dir,
            summarize_fn=self.get_profile_summarize_fn(eff_prof),
            skill_manager=sub_sm,
        )
        if caller_sid:
            sub_memory.active_session_meta = {"id": caller_sid, "session_id": caller_sid}
        sub_agent = BaseAgent(
            role=role,
            config=sub_cfg,
            llm_client=sub_llm,
            memory_manager=sub_memory,
            tool_registry=self.registry,
            delegation_depth=depth,
            on_event=self.on_event,
        )
        result = sub_agent.run(instruction)
        label = ROLE_DISPLAY_NAME.get(role, role)
        self._emit("delegate_done", f"[{label} -> {self.active_profile}] Completed.")
        return result

    def get_profile_config_path(self, profile_id: str | None = None) -> Path:
        pid = (profile_id or self.active_profile or "orchestrator").strip().lower()
        return self.memory.get_agent_dir(pid) / "config.yaml"

    def get_profile_config(self, profile_id: str | None = None) -> AppConfig:
        """Return effective AppConfig for profile_id: Core config.yaml deep-merged with agents/<pid>/config.yaml."""
        pid = (profile_id or self.active_profile or "orchestrator").strip().lower()
        prof_cfg_path = self.get_profile_config_path(pid)
        if not prof_cfg_path.exists():
            return self.core_config
        core_raw = load_yaml_dict(self.config_path) if self.config_path and self.config_path.exists() else {}
        prof_raw = load_yaml_dict(prof_cfg_path)
        if not prof_raw:
            return self.core_config
        if core_raw:
            return load_config_from_dict(deep_merge_dicts(core_raw, prof_raw))
        # Fallback if core_config was passed in-memory without a config_path on disk
        return load_config_from_dict(prof_raw)

    def save_profile_config_override(self, profile_id: str, override_dict: dict[str, Any], merge: bool = True) -> AppConfig:
        """Persist per-profile config overrides strictly into workspace_memory/agents/<pid>/config.yaml."""
        import yaml as _yaml
        pid = (profile_id or self.active_profile or "orchestrator").strip().lower()
        path = self.get_profile_config_path(pid)
        existing = load_yaml_dict(path) if merge else {}
        merged = deep_merge_dicts(existing, override_dict) if merge else dict(override_dict)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(_yaml.safe_dump(merged, sort_keys=False, allow_unicode=True), encoding="utf-8")
        eff = self.get_profile_config(pid)
        if pid == self.active_profile:
            self._sync_active_profile_runtime(pid)
        return eff

    def reset_profile_config(self, profile_id: str) -> AppConfig:
        pid = (profile_id or self.active_profile or "orchestrator").strip().lower()
        path = self.get_profile_config_path(pid)
        if path.exists():
            path.unlink()
        if pid == self.active_profile:
            self._sync_active_profile_runtime(pid)
        return self.get_profile_config(pid)

    def get_profile_skill_manager(self, profile_id: str | None = None) -> SkillManager:
        """Return 2-layer SkillManager for profile_id: private agents/<pid>/skills/ + Core Base skills fallback + isolated skill_prefs.json."""
        pid = (profile_id or self.active_profile or "orchestrator").strip().lower()
        if pid in ("architect", "coder", "qa_reviewer"):
            return self.skill_manager
        if pid == "orchestrator":
            if "orchestrator" not in self._profile_skill_managers:
                prefs = self.memory.get_agent_dir("orchestrator") / "skill_prefs.json"
                self._profile_skill_managers["orchestrator"] = SkillManager(
                    self.skills_dir,
                    owner_role="orchestrator",
                    prefs_path=prefs,
                )
            return self._profile_skill_managers["orchestrator"]
        if pid not in self._profile_skill_managers:
            adir = self.memory.get_agent_dir(pid)
            self._profile_skill_managers[pid] = SkillManager(
                adir / "skills",
                owner_role=pid,
                fallback_dirs=[self.skills_dir],
                prefs_path=adir / "skill_prefs.json",
            )
        return self._profile_skill_managers[pid]

    def get_profile_llm_client(self, profile_id: str | None = None) -> LLMClient:
        if self._has_custom_llm:
            return self.llm_client
        pid = (profile_id or self.active_profile or "prisma").strip().lower()
        eff_cfg = self.get_profile_config(pid)
        return LLMClient(
            eff_cfg,
            profile_id=pid,
            library_provider=lambda cap, _p=pid: self.list_profile_models_for_capability(_p, cap),
        )

    def get_profile_summarize_fn(self, profile_id: str | None = None):
        """Return a summarize_fn bound to the profile's summary-tagged library model or compressor model."""
        prof_cfg = self.get_profile_config(profile_id)
        prof_llm = self.get_profile_llm_client(profile_id)
        comp_model = getattr(prof_cfg.models, "compressor", None) or prof_cfg.models.orchestrator

        def _prof_summarize(prompt: str) -> str:
            lib_sum = self.list_profile_models_for_capability(profile_id, "summary") if hasattr(self, "list_profile_models_for_capability") else []
            if lib_sum:
                from src.config_loader import RoleModelConfig, ProviderConfig
                from src.core.key_router import GLOBAL_KEY_ROUTER
                from src.llm_client import LLMClient
                from src.translators import detect_protocol_from_model
                import copy
                rt = GLOBAL_KEY_ROUTER.get_capability_routing(profile_id, "summary")
                cands = GLOBAL_KEY_ROUTER.select_capability_candidates(profile_id, "summary", lib_sum)
                for cand in cands:
                    sm = cand["model_entry"]
                    m_name = str(sm.get("model") or "").strip()
                    m_prov = str(sm.get("provider") or "").strip()
                    tid = str(cand["tracker_id"])
                    try:
                        c_copy = copy.deepcopy(prof_cfg)
                        if m_prov in c_copy.providers:
                            pc = c_copy.providers[m_prov]
                        else:
                            pc = ProviderConfig(
                                name=m_prov,
                                type=str(sm.get("protocol_type") or detect_protocol_from_model(m_name)).strip(),
                                base_url=str(sm.get("base_url") or "").strip(),
                                api_key=str(cand.get("api_key") or "").strip(),
                            )
                            c_copy.providers[m_prov] = pc
                        if cand.get("api_key"):
                            pc.api_key = str(cand["api_key"])
                        if sm.get("base_url"):
                            pc.base_url = str(sm["base_url"])
                        if sm.get("protocol_type"):
                            pc.type = str(sm["protocol_type"])
                        elif not pc.type:
                            pc.type = detect_protocol_from_model(m_name)
                        if pc.type == "gemini" and pc.base_url and ("127.0.0.1" in pc.base_url or "localhost" in pc.base_url) and pc.base_url.rstrip("/").endswith("/v1") and "generativelanguage.googleapis.com" not in pc.base_url:
                            pc.type = "openai_compatible"
                        out = LLMClient(c_copy).summarize(RoleModelConfig(provider=m_prov, model=m_name), prompt)
                        GLOBAL_KEY_ROUTER.record_success(tid, m_name, capability="summary", routing=rt)
                        return out
                    except (OSError, ValueError, RuntimeError, KeyError, TypeError) as exc:
                        GLOBAL_KEY_ROUTER.record_error(tid, m_name, exc, rt, capability="summary")
                        continue
            return prof_llm.summarize(comp_model, prompt)

        return _prof_summarize

    def _sync_active_profile_runtime(self, profile_id: str) -> None:
        """Sync active orchestrator config, skill_manager, memory, agent, and security flags to the active profile."""
        pid = (profile_id or "orchestrator").strip().lower()
        eff_cfg = self.get_profile_config(pid)
        eff_sm = self.get_profile_skill_manager(pid)
        self.config = eff_cfg
        self.memory.role = pid
        self.memory.config = eff_cfg
        self.memory.skill_manager = eff_sm
        self.agent.role = pid
        self.agent.config = eff_cfg
        self.agent.llm_client = self.get_profile_llm_client(pid)
        self.skill_tools.skill_manager = eff_sm
        self.fs_tools.allow_external_read = eff_cfg.security.allow_external_read
        self.fs_tools.allow_external_write = eff_cfg.security.allow_external_write

    def _effective_config_dict(self, profile_id: str) -> dict[str, Any]:
        core_raw = load_yaml_dict(self.config_path) if self.config_path and self.config_path.exists() else {}
        prof_raw = load_yaml_dict(self.get_profile_config_path(profile_id))
        return deep_merge_dicts(core_raw, prof_raw) if prof_raw else dict(core_raw)

    def list_profile_saved_models(self, profile_id: str | None = None) -> list[dict[str, Any]]:
        """Return all saved per-model configs for profile_id (auto-including current active model if not listed)."""
        pid = (profile_id or self.active_profile or "orchestrator").strip().lower()
        prof_raw = load_yaml_dict(self.get_profile_config_path(pid))
        saved = list(prof_raw.get("saved_models") or [])
        eff = self.get_profile_config(pid)
        cur_rm = eff.models.for_role(pid)
        cur_pcfg = eff.get_provider(cur_rm.provider)
        cur_id = f"{cur_rm.provider}:{cur_rm.model}"
        has_cur = any(str(x.get("id") or f"{x.get('provider')}:{x.get('model')}") == cur_id for x in saved)
        if not has_cur:
            saved.insert(0, {
                "id": cur_id,
                "label": cur_id,
                "provider": cur_rm.provider,
                "protocol_type": cur_pcfg.type,
                "base_url": cur_pcfg.base_url,
                "api_key": "",
                "model": cur_rm.model,
                "max_request_tokens": eff.limits.max_request_tokens,
                "max_context_tokens": eff.limits.max_context_tokens,
                "compact_threshold_pct": int(round(eff.limits.compact_threshold_ratio * 100)),
                "keep_recent_turns": eff.limits.keep_recent_turns,
                "capabilities": ["chat"],
                "key_ids": [],
                "active": True,
            })
        out: list[dict[str, Any]] = []
        for item in saved:
            if item.get("capabilities") is None:
                item["capabilities"] = ["chat"]
            if "key_ids" not in item:
                item["key_ids"] = []
            mid = str(item.get("id") or f"{item.get('provider')}:{item.get('model')}")
            cloned = dict(item)
            cloned["id"] = mid
            cloned["active"] = (mid == cur_id)
            if cloned.get("api_key"):
                k = str(cloned["api_key"])
                cloned["api_key_masked"] = (k[:4] + "..." + k[-4:]) if len(k) > 10 else "***"
                cloned.pop("api_key", None)
            else:
                cloned["api_key_masked"] = ""
            out.append(cloned)
        return out

