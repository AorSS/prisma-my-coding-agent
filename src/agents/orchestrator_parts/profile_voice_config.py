"""Modular mixin part 03 for Orchestrator."""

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


class OrchestratorMixin03:
    def set_profile_avatar(
        self,
        profile_id: str,
        emoji: str | None = None,
        color: str | None = None,
        image_data_url: str | None = None,
        clear_image: bool = False,
    ) -> dict[str, Any]:
        import base64 as _b64
        import json as _json
        pid = re.sub(r"[^a-zA-Z0-9_-]+", "", (profile_id or self.active_profile or "prisma").strip().lower()) or "prisma"
        agent_dir = self.memory.get_agent_dir(pid)
        cur = self.get_profile_avatar(pid)
        meta = {"emoji": cur["emoji"], "color": cur["color"], "image_file": cur["image_file"]}
        if emoji is not None:
            meta["emoji"] = str(emoji).strip()[:8]
        if color is not None and str(color).strip():
            meta["color"] = str(color).strip()[:24]
        if clear_image and meta["image_file"]:
            old_p = agent_dir / meta["image_file"]
            if old_p.is_file():
                old_p.unlink()
            meta["image_file"] = ""
        if image_data_url and isinstance(image_data_url, str) and image_data_url.startswith("data:image/"):
            m = re.match(r"^data:image/(png|jpeg|jpg|webp|gif);base64,(.+)$", image_data_url, re.S)
            if not m:
                raise ValueError("รูปแบบไฟล์รูปไม่รองรับ (รองรับ png, jpg, webp, gif)")
            ext = "jpg" if m.group(1) == "jpeg" else m.group(1)
            raw = _b64.b64decode(m.group(2))
            if len(raw) > 4 * 1024 * 1024:
                raise ValueError("รูปโปรไฟล์ต้องมีขนาดไม่เกิน 4 MB")
            fname = f"avatar.{ext}"
            (agent_dir / fname).write_bytes(raw)
            meta["image_file"] = fname
        (agent_dir / "avatar_meta.json").write_text(_json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        return self.get_profile_avatar(pid)

    def get_profile_voice_config(self, profile_id: str | None = None, mask_key: bool = False) -> dict[str, Any]:
        import json as _json
        pid = re.sub(r"[^a-zA-Z0-9_-]+", "", (profile_id or self.active_profile or "prisma").strip().lower()) or "prisma"
        agent_dir = self.memory.get_agent_dir(pid)
        vf = agent_dir / "voice_config.json"
        cfg: dict[str, Any] = {
            "profile_id": pid,
            "mode": "hybrid",  # "hybrid" (Universal all models) | "native_realtime" (Gemini Live / OpenAI Realtime)
            "provider": "gemini_live",
            "model": "gemini-3.8-live",
            "api_key": "",
            "voice_name": "Aoede",
            "lang": "en-US",
            "auto_speak": True,
            "barge_in": True,
            "asr_mode": "always",
            "asr_model": "gemini-3.5-flash-lite",
            "asr_endpoint": "https://generativelanguage.googleapis.com/v1beta",
            "asr_api_key": "",
        }
        if vf.exists():
            try:
                loaded = _json.loads(vf.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    cfg.update(loaded)
            except Exception:
                pass
        cfg["profile_id"] = pid
        if mask_key:
            raw_k = str(cfg.get("api_key") or "")
            cfg["has_api_key"] = bool(raw_k)
            cfg["api_key"] = (raw_k[:4] + "••••" + raw_k[-4:]) if len(raw_k) > 10 else ("••••" if raw_k else "")
            raw_ak = str(cfg.get("asr_api_key") or "")
            cfg["has_asr_api_key"] = bool(raw_ak)
            cfg["asr_api_key"] = (raw_ak[:4] + "••••" + raw_ak[-4:]) if len(raw_ak) > 10 else ("••••" if raw_ak else "")
        return cfg

    def save_profile_voice_config(self, profile_id: str | None, data: dict[str, Any]) -> dict[str, Any]:
        import json as _json
        pid = re.sub(r"[^a-zA-Z0-9_-]+", "", (profile_id or self.active_profile or "prisma").strip().lower()) or "prisma"
        cur = self.get_profile_voice_config(pid, mask_key=False)
        for k in ("mode", "provider", "model", "voice_name", "lang", "asr_mode", "asr_model", "asr_endpoint"):
            if k in data and data[k] is not None:
                cur[k] = str(data[k]).strip()
        for k in ("auto_speak", "barge_in"):
            if k in data:
                cur[k] = bool(data[k])
        new_key = str(data.get("api_key") or "").strip()
        if new_key and "••••" not in new_key:
            cur["api_key"] = new_key
        new_asr_key = str(data.get("asr_api_key") or "").strip()
        if new_asr_key and "••••" not in new_asr_key:
            cur["asr_api_key"] = new_asr_key
        agent_dir = self.memory.get_agent_dir(pid)
        (agent_dir / "voice_config.json").write_text(_json.dumps(cur, ensure_ascii=False, indent=2), encoding="utf-8")
        return self.get_profile_voice_config(pid, mask_key=True)

    def evolve_from_voice_turns(
        self,
        profile_id: str,
        session_id: str,
        turns: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Run lightweight post-voice Self-Evolution so Prisma learns preferences & corrections from Voice Mode."""
        pid = (profile_id or self.active_profile or "prisma").strip().lower()
        sid = (session_id or self.get_active_session_id()).strip()
        items = list(turns or [])
        if not items and sid:
            try:
                sdata = self.session_manager.load_session(sid, activate=False) or {}
                items = [
                    m for m in (sdata.get("l1_messages") or [])[-12:]
                    if m.get("channel") == "voice" and str(m.get("content") or "").strip()
                ]
            except Exception:
                items = []
        if len(items) < 2:
            return {"ok": True, "skipped": True, "reason": "not_enough_turns"}
        digest = "\n".join(
            f"{m.get('role', 'user')}: {str(m.get('content') or '').strip()[:260]}"
            for m in items[-10:]
        )
        last_u = next((str(m.get("content") or "") for m in reversed(items) if m.get("role") == "user"), "voice chat")
        last_a = next((str(m.get("content") or "") for m in reversed(items) if m.get("role") == "assistant"), "")
        return self.run_post_answer_self_evolution(
            user_prompt=f"[VOICE_CONVERSATION]\n{last_u[:300]}",
            final_reply=last_a[:600],
            tool_traces=[{"name": "voice_conversation_digest", "status": "ok", "output": digest[:1800]}],
            profile_id=pid,
            force=True,
        )

