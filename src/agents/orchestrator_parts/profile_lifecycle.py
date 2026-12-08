"""Modular mixin part 05 for Orchestrator."""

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


class OrchestratorMixin05:
    def list_profiles(self) -> list[dict[str, Any]]:
        profiles: list[dict[str, Any]] = []
        for p in sorted(self.profiles_dir.glob("*.md")):
            text = p.read_text(encoding="utf-8", errors="replace")
            first_line = next((ln.lstrip("# ").strip() for ln in text.splitlines() if ln.strip()), p.stem)
            sess_count = len(self.session_manager.list_sessions(profile_id=p.stem))
            agent_dir = self.memory.get_agent_dir(p.stem)
            ws_dir = self.memory.get_agent_workspace_dir(p.stem)
            bound_ch = [
                cname
                for cname, ccfg in (self.bot_bridge.channels or {}).items()
                if (ccfg.default_role or "prisma").lower() == p.stem.lower()
            ]
            profiles.append(
                {
                    "name": p.stem,
                    "filename": p.name,
                    "summary": first_line[:120],
                    "content": text,
                    "active": p.stem == self.active_profile,
                    "session_count": sess_count,
                    "agent_dir": str(agent_dir.relative_to(self.memory_dir).as_posix()),
                    "workspace_dir": str(ws_dir.relative_to(self.memory_dir).as_posix()),
                    "workspace_path": str(ws_dir.resolve()),
                    "bound_channels": bound_ch,
                    "has_custom_config": self.get_profile_config_path(p.stem).exists(),
                    "skill_count": len(self.get_profile_skill_manager(p.stem).discover(include_disabled=True)),
                    "avatar": self.get_profile_avatar(p.stem),
                }
            )
        return profiles

    def create_profile(self, name: str, content: str) -> dict[str, Any]:
        safe = re.sub(r"[^a-zA-Z0-9_-]+", "_", name.strip().lower()).strip("_")
        if not safe:
            raise ValueError("Profile name must not be empty.")
        if not content.strip():
            raise ValueError("Profile content must not be empty.")
        target = self.profiles_dir / f"{safe}.md"
        target.write_text(content.strip() + "\n", encoding="utf-8")
        # Initialize completely isolated agent workspace folder
        agent_dir = self.memory.get_agent_dir(safe)
        ws_dir = self.memory.get_agent_workspace_dir(safe)
        (agent_dir / "skills").mkdir(parents=True, exist_ok=True)
        mem_file = agent_dir / "memory.md"
        if not mem_file.exists():
            mem_file.write_text(f"# Isolated Memory for @{safe}\n\n", encoding="utf-8")
        return {
            "name": safe,
            "filename": target.name,
            "content": target.read_text(encoding="utf-8"),
            "agent_dir": str(agent_dir.relative_to(self.memory_dir).as_posix()),
            "workspace_dir": str(ws_dir.relative_to(self.memory_dir).as_posix()),
            "workspace_path": str(ws_dir.resolve()),
        }

    def rename_profile(self, old_name: str, new_name: str) -> dict[str, Any]:
        """Rename a profile along with its isolated agent folder, sessions, and bound bot channels."""
        import shutil
        old_safe = re.sub(r"[^a-zA-Z0-9_-]+", "", (old_name or "").strip().lower())
        new_safe = re.sub(r"[^a-zA-Z0-9_-]+", "_", (new_name or "").strip().lower()).strip("_")
        if not old_safe or not new_safe:
            raise ValueError("ชื่อโปรไฟล์เดิมและชื่อใหม่ต้องไม่ว่าง")
        # Equal First-Class Profiles: every profile can be renamed freely!
        src_p = self.profiles_dir / f"{old_safe}.md"
        dst_p = self.profiles_dir / f"{new_safe}.md"
        if not src_p.exists():
            raise FileNotFoundError(f"ไม่พบโปรไฟล์ '@{old_safe}'")
        if dst_p.exists() and old_safe != new_safe:
            raise ValueError(f"มีโปรไฟล์ชื่อ '@{new_safe}' อยู่แล้ว")
        src_p.rename(dst_p)
        old_dir = self.memory.agents_dir / old_safe
        new_dir = self.memory.agents_dir / new_safe
        if old_dir.exists() and not new_dir.exists():
            shutil.move(str(old_dir), str(new_dir))
        # Update sessions tagged with old_safe
        for s in self.session_manager.list_sessions(profile_id=old_safe):
            try:
                data = self.session_manager.load_session(s["id"], activate=False)
                self.session_manager.save_session(
                    l1_messages=data.get("l1_messages", []),
                    profile_id=new_safe,
                    session_id=s["id"],
                    allow_empty=True,
                )
            except Exception:
                pass
        # Update bound bot channels
        for cfg in (self.bot_bridge.channels or {}).values():
            if (cfg.default_role or "").lower() == old_safe:
                cfg.default_role = new_safe
        # Update profile_id inside moved cron_jobs.json if present
        cron_file = new_dir / "cron_jobs.json"
        if cron_file.exists():
            try:
                import json as _json
                cjobs = _json.loads(cron_file.read_text(encoding="utf-8"))
                if isinstance(cjobs, list):
                    for cj in cjobs:
                        if isinstance(cj, dict):
                            cj["profile_id"] = new_safe
                    cron_file.write_text(_json.dumps(cjobs, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            except Exception:
                pass
        self._profile_skill_managers.pop(old_safe, None)
        self._profile_skill_managers.pop(new_safe, None)
        if self.active_profile == old_safe:
            self.active_profile = new_safe
            self._sync_active_profile_runtime(new_safe)
        return {"ok": True, "old_name": old_safe, "new_name": new_safe}

    def delete_profile(self, name: str) -> str:
        safe = re.sub(r"[^a-zA-Z0-9_-]+", "", name.strip().lower())
        all_profs = [p.stem for p in sorted(self.profiles_dir.glob("*.md"))]
        if safe not in all_profs:
            return f"ERROR: Profile '{safe}' not found."
        if len(all_profs) <= 1:
            return "ERROR: ต้องเหลือโปรไฟล์อย่างน้อย 1 ตัวในระบบ (ไม่สามารถลบโปรไฟล์ตัวสุดท้ายได้)"
        target = self.profiles_dir / f"{safe}.md"
        target.unlink()
        self._profile_skill_managers.pop(safe, None)
        if self.active_profile == safe:
            next_prof = next(p for p in all_profs if p != safe)
            self.switch_profile(next_prof)
        return f"OK: Deleted profile '{safe}'."

    def switch_profile(self, profile_id: str, create_session_if_missing: bool = True) -> dict[str, Any]:
        """Switch active profile with full context isolation (loads or creates a session belonging to that profile)."""
        safe = re.sub(r"[^a-zA-Z0-9_-]+", "", (profile_id or "orchestrator").strip().lower())
        if not safe:
            safe = "orchestrator"
        if not (self.profiles_dir / f"{safe}.md").exists():
            raise FileNotFoundError(f"Profile '{safe}.md' not found.")

        self.save_session()
        self.active_profile = safe
        self._sync_active_profile_runtime(safe)

        profile_sessions = self.session_manager.list_sessions(profile_id=safe, channel="web")
        if profile_sessions:
            sess = self.session_manager.load_session(profile_sessions[0]["id"])
        elif create_session_if_missing:
            sess = self.session_manager.create_session(
                title=f"@{safe} Chat",
                profile_id=safe,
                channel="web",
            )
        else:
            sess = self.session_manager.ensure_active_session()

        self.active_channel = str(sess.get("channel") or "web")
        self.memory.l1_messages = list(sess.get("l1_messages", []))
        self.memory.raw_messages = list(sess.get("raw_messages") or sess.get("l1_messages", []))
        self.memory.loaded_skills = list(sess.get("loaded_skills", []))
        self.memory.active_session_meta = {"id": sess["id"], "title": sess.get("title", ""), "channel": self.active_channel}
        self._emit("profile", f"Switched to isolated profile '@{safe}' (session={sess['id']}).")
        return sess

    def record_lesson(self, lesson: str, category: str = "general", scope: str = "global", profile_id: str | None = None) -> str:
        clean = lesson.strip()
        if not clean:
            return "ERROR: lesson must not be empty."
        ts = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M")
        entry = f"- [{ts}] ({category}) {clean}\n"
        if scope == "profile":
            pid_eff = (profile_id or self.active_profile or "orchestrator").strip().lower()
            target = self.memory.get_profile_memory_path(pid_eff)
            header = f"# Isolated Memory for @{pid_eff}\n\n"
        else:
            target = self.memory_dir / "lessons_learned.md"
            header = "# Auto Self-Improvement Lessons\n\n"
        if not target.exists():
            target.write_text(header + entry, encoding="utf-8")
        else:
            existing = target.read_text(encoding="utf-8")
            if clean not in existing:
                target.write_text(existing.rstrip() + "\n" + entry, encoding="utf-8")
        self._emit("self_improve", f"[Self-Improve] Recorded lesson ({scope}/{category}): {clean[:100]}")
        return f"OK: Recorded lesson in {target.name} ({scope})."

    def record_user_preference(self, pref: str, profile_id: str | None = None) -> str:
        """Append a deduplicated user preference/fact into workspace_memory/user_profile.md."""
        clean = (pref or "").strip()
        if not clean:
            return "skipped"
        pid_eff = (profile_id or self.active_profile or "orchestrator").strip().lower()
        target = (self.memory_dir / "user_profile.md") if pid_eff == "orchestrator" else (self.memory.get_agent_dir(pid_eff) / "user_profile.md")
        ts = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M")
        entry = f"- [{ts}] {clean}\n"
        if not target.exists():
            target.write_text("# Learned User Preferences & Context\n\n" + entry, encoding="utf-8")
        else:
            existing = target.read_text(encoding="utf-8", errors="replace")
            if clean.lower() in existing.lower():
                return "duplicate"
            target.write_text(existing.rstrip() + "\n" + entry, encoding="utf-8")
        self._emit("self_evolve", f"[User Profile] Learned: {clean[:100]}")
        return "saved"

