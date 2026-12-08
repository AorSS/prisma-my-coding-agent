"""Modular mixin part 01 for MemoryManager."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
from src.config_loader import AppConfig
from src.memory.memory_pyramid import MemoryPyramidManager, STOP_WORDS
from src.memory.compressor import (
    auto_compact_messages,
    count_messages_tokens,
    flush_task_boundary,
    trim_old_tool_outputs,
)
from src.skills.skill_manager import SkillManager


class MemoryManagerMixin01:
    @staticmethod
    def _read_optional(path: Path) -> str:
        if path.exists() and path.is_file():
            return path.read_text(encoding="utf-8", errors="replace").strip()
        return ""

    def get_agent_dir(self, profile_id: str | None = None) -> Path:
        """Return strictly isolated directory workspace_memory/agents/<profile_id>/ for this agent."""
        pid = (profile_id or self.role or "orchestrator").strip().lower()
        adir = self.agents_dir / pid
        adir.mkdir(parents=True, exist_ok=True)
        return adir

    def get_agent_workspace_dir(self, profile_id: str | None = None) -> Path:
        """Return strictly isolated default working directory workspace_memory/agents/<profile_id>/workspace/."""
        wdir = self.get_agent_dir(profile_id) / "workspace"
        wdir.mkdir(parents=True, exist_ok=True)
        return wdir

    def get_profile_memory_path(self, profile_id: str | None = None) -> Path:
        return self.get_agent_dir(profile_id) / "memory.md"

    def load_shared_identity_bundle(self, compact: bool = False) -> dict[str, str]:
        """Single unified source of truth for L4 Profile + User Preferences + Isolated Memory + Lessons + KG (shared by Chat & Voice)."""
        profile_path = self.profiles_dir / f"{self.role}.md"
        if not profile_path.exists():
            internal_path = self.profiles_dir / "_internal" / f"{self.role}.md"
            if internal_path.exists():
                profile_path = internal_path
            elif self.role == "orchestrator" and (self.profiles_dir / "prisma.md").exists():
                profile_path = self.profiles_dir / "prisma.md"
        profile_text = self._read_optional(profile_path)
        if profile_text:
            if compact:
                profile_text = profile_text[:2600]
            elif len(profile_text) > 12000:
                profile_text = profile_text[:4000] + "\n... [truncated for token budget] ...\n" + profile_text[-7500:]

        agent_dir = self.get_agent_dir(self.role)
        is_default_role = self.role in ("prisma", "orchestrator", "architect", "coder", "qa_reviewer")

        _up_parts: list[str] = []
        _agent_up = self._read_optional(agent_dir / "user_profile.md")
        if _agent_up:
            _up_parts.append(_agent_up[-(900 if compact else 1600):])
        if is_default_role:
            _global_up = self._read_optional(self.memory_dir / "user_profile.md")
            if _global_up and _global_up.strip() not in _agent_up:
                _up_parts.append(_global_up[-(700 if compact else 1200):])
        user_prof_text = "\n\n".join(_up_parts).strip()[-(1200 if compact else 2400):]

        _pm_parts: list[str] = []
        _agent_pm = self._read_optional(agent_dir / "memory.md")
        if _agent_pm:
            _pm_parts.append(_agent_pm[-(1000 if compact else 1800):])
        if is_default_role:
            _global_pm = self._read_optional(self.memory_dir / "memory.md")
            if _global_pm and _global_pm.strip() not in _agent_pm:
                _pm_parts.append(_global_pm[-(600 if compact else 800):])
        _legacy_pm = self._read_optional(self.profile_memory_dir / self.role / "memory.md")
        if _legacy_pm and _legacy_pm.strip() not in _agent_pm:
            _pm_parts.append(_legacy_pm[-(500 if compact else 800):])
        prof_mem_text = "\n\n".join(_pm_parts).strip()[-(1200 if compact else 2400):]

        _ls_parts: list[str] = []
        _agent_ls = self._read_optional(agent_dir / "lessons_learned.md")
        if _agent_ls:
            _ls_parts.append(_agent_ls[-(600 if compact else 1400):])
        _global_ls = self._read_optional(self.memory_dir / "lessons_learned.md")
        if _global_ls and _global_ls.strip() not in _agent_ls:
            _ls_parts.append(_global_ls[-(500 if compact else 1200):])
        lessons_text = "\n\n".join(_ls_parts).strip()[-(800 if compact else 2400):]

        _kg_parts: list[str] = []
        _agent_kg = self._read_optional(agent_dir / "knowledge_graph.md")
        if _agent_kg:
            _kg_parts.append(_agent_kg[-900:])
        _global_kg = self._read_optional(self.memory_dir / "knowledge_graph.md")
        if _global_kg and _global_kg.strip() not in _agent_kg:
            _kg_parts.append(_global_kg[-1200:])
        kg_text = "\n\n".join(_kg_parts).strip()[-1600:]

        rules_text = self._read_optional(self.memory_dir / "project_rules.md")
        if rules_text and len(rules_text) > 8000:
            rules_text = rules_text[-8000:]

        return {
            "profile_name": profile_path.name,
            "profile_text": profile_text,
            "user_profile": user_prof_text,
            "isolated_memory": prof_mem_text,
            "lessons_learned": lessons_text,
            "knowledge_graph": kg_text,
            "project_rules": rules_text,
        }

    def load_system_prompt(self) -> str:
        """Assemble L4 Profile + Per-Profile Isolated Memory + Lessons Learned + Skills + L3 + L2 + Blackboard."""
        from src.config_loader import get_runtime_timezone, get_tz_now
        _tz_name = str(getattr(self.config, "timezone", None) or get_runtime_timezone() or "Asia/Bangkok")
        now = get_tz_now(_tz_name)
        be_year = now.year + 543
        try:
            from src.web.server import SERVER_VERSION as _LIVE_VER
        except Exception:
            _LIVE_VER = "v1.0.0-alpha"
        sections: list[str] = [
            f"<!-- LIVE SYSTEM CLOCK -->\n"
            f"Current Date & Time: {now.strftime('%A, %Y-%m-%d %H:%M:%S %z')} ({_tz_name}, พ.ศ. {be_year}) | Prisma Runtime: `{_LIVE_VER}` (always report `{_LIVE_VER}` as your current version — ignore any older version number in prior memories or knowledge graph). "
            f"For 'current' news/versions, call `web_search` with {now.year} / พ.ศ. {be_year}."
        ]
        ext_r = getattr(self.config.security, "allow_external_read", True)
        ext_w = getattr(self.config.security, "allow_external_write", False)
        from src.prompts import load_prompt
        _host_fallback = (
            "<!-- LOCAL HOST ACCESS (NOT A CLOUD SANDBOX) -->\n"
            "You are running locally on the user's real machine (NOT a cloud sandbox). "
            "External read is {{EXT_READ_STATE}}; external write is {{EXT_WRITE_STATE}}. "
            "When the user asks to inspect, list, read, or import files in `~/Downloads`, Desktop, or any local path, "
            "ALWAYS call `list_directory`, `find_files`, `read_file_range`, or `import_file` directly — NEVER falsely claim you are restricted to the workspace."
        )
        sections.append(
            load_prompt(
                "system_local_host_access.md",
                fallback=_host_fallback,
                EXT_READ_STATE="ENABLED" if ext_r else "APPROVAL-GATED",
                EXT_WRITE_STATE="ENABLED" if ext_w else "APPROVAL-GATED",
            )
        )
        prior_dialog = [m for m in self.l1_messages if m.get("role") in ("user", "assistant") and str(m.get("content") or "").strip()]
        has_prior_history = len(prior_dialog) > 1 or any(m.get("role") == "assistant" for m in prior_dialog)
        _meta_ch = str(self.active_session_meta.get("channel") or "web")
        _meta_ctype = str(self.active_session_meta.get("channel_type") or ("web" if _meta_ch == "web" else "telegram"))
        _meta_cid = str(self.active_session_meta.get("chat_id") or "")
        _meta_sid = str(self.active_session_meta.get("id") or self.active_session_meta.get("session_id") or "")
        _meta_title = str(self.active_session_meta.get("title") or "Active Session")
        _agent_ws = self.get_agent_workspace_dir(self.role)
        try:
            _agent_ws_rel = _agent_ws.relative_to(self.memory_dir.parent).as_posix()
        except Exception:
            _agent_ws_rel = str(_agent_ws)
        sections.append(
            f"<!-- DEFAULT PROFILE WORKSPACE -->\n"
            f"Default workspace (`@{self.role}`): `{_agent_ws_rel}` — save new user files/apps here unless another path is specified."
        )
        sections.append(
            "<!-- ACTIVE CHANNEL & SESSION BINDING -->\n"
            f"Platform/Channel Type: `{_meta_ctype}` | Channel: `{_meta_ch}`"
            + (f" | Telegram Chat ID: `{_meta_cid}`" if _meta_cid else "")
            + f" | Session ID: `{_meta_sid}` | Room: `{_meta_title}` | Active Profile: `@{self.role}`.\n"
            "Always recognize this exact channel/session as your current conversation platform (never confuse a Telegram chat with Web UI)."
        )

        if has_prior_history:
            sections.append(
                f"<!-- ACTIVE SESSION CONTINUITY -->\n"
                f"You are continuing an existing conversation in room '{_meta_title}' ({_meta_sid}) with {len(prior_dialog)} prior messages already loaded in history below. "
                f"Continue seamlessly from the prior context — NEVER claim you are starting a new session."
            )

        if _meta_sid and _meta_sid != "-":
            from src.memory.room_prompt import MAX_ROOM_PROMPT_CHARS, read_room_prompt
            _rp = read_room_prompt(self.memory_dir, _meta_sid, self.role)
            if _rp.get("content"):
                _rp_body = str(_rp["content"])
                if len(_rp_body) > MAX_ROOM_PROMPT_CHARS:
                    _rp_body = _rp_body[:MAX_ROOM_PROMPT_CHARS] + "\n... [truncated]"
                sections.append(
                    f"<!-- ROOM PROJECT PROMPT (.md) -->\n"
                    f"<ROOM_PROJECT_PROMPT file=\"{_rp['rel_path']}\">\n"
                    f"{_rp_body}\n"
                    f"</ROOM_PROJECT_PROMPT>\n"
                    "Follow this room's Project Prompt as the authoritative project direction for this room. "
                    "You can update or refine it anytime using `manage_room_prompt(action='write'|'append', content=...)`."
                )
            elif not self.lean_mode:
                sections.append(
                    f"<!-- ROOM PROJECT PROMPT (.md) -->\n"
                    f"No Room Project Prompt is set yet for this room (target file: `{_rp['rel_path']}`). "
                    f"If the user asks to set, create, or edit this room's project prompt/rules, ALWAYS call "
                    f"`manage_room_prompt(action='write'|'append', content=...)` (omit `session_id` so it targets this exact room; never create `default.md`)."
                )

        # Skill Architecture & 3-Mode Self-Evolution Guidance (v76)
        if self.lean_mode:
            sections.append(
                "<!-- SKILL ARCHITECTURE & COMPOSABILITY -->\n"
                "Skills (`SKILL.md`) are on-demand playbooks (load via `load_skill`/`read_skill`); `manage_config` toggles `limits.self_evolution_mode`."
            )
        else:
            sections.append(
                "<!-- SKILL ARCHITECTURE & COMPOSABILITY -->\n"
                "Skills (`SKILL.md`) are reusable operational Playbooks, while Tools are executable code. "
                "Skills can ALSO bundle helper scripts (e.g. `scripts/*.py`) inside their folder and invoke them via `run_shell`, "
                "and a large parent skill can compose/nest smaller skills by instructing you to call `read_skill` or delegate via `talk_to_agent`. "
                "You can switch your own self-evolution mode anytime via `manage_config` (`limits.self_evolution_mode`: `off` | `prompt` | `background`)."
            )
        evo_mode = str(getattr(self.config.limits, "self_evolution_mode", "prompt") or "prompt").strip().lower()
        if not getattr(self.config.limits, "auto_self_improve", True):
            evo_mode = "off"
        if evo_mode == "prompt":
            sections.append(
                "<!-- SELF-EVOLUTION MODE: PROMPT (AI-DECIDED) -->\n"
                "You are in `prompt` self-evolution mode: whenever you solve a multi-step task, fix a tricky bug, or find a reusable workflow, "
                "PROACTIVELY save it as a reusable Skill via `manage_skill(action='create', ...)` (or import & auto-adapt external Claude Code/GitHub skills via `manage_skill(action='import_skill', source=...)`), "
                "and record enduring preferences/lessons via `manage_memory` or `auto_improve_profile`. If nothing enduring was learned, answer directly with zero extra turns."
            )

        _agent_dir = self.get_agent_dir(self.role)
        _is_default_prof = str(self.role or "").strip().lower() in ("prisma", "orchestrator", "")
        _bundle = self.load_shared_identity_bundle(compact=False)

        if _bundle["profile_text"]:
            sections.append(f"<!-- L4: PROFILE ({_bundle['profile_name']}) -->\n{_bundle['profile_text']}")
        if _bundle["user_profile"]:
            sections.append(f"<!-- AGENT USER PREFERENCES (user_profile.md · {self.role}) -->\n{_bundle['user_profile']}")
        if _bundle["isolated_memory"]:
            sections.append(f"<!-- AGENT ISOLATED MEMORY ({self.role}) -->\n{_bundle['isolated_memory']}")
        if _bundle["lessons_learned"]:
            sections.append(f"<!-- AGENT LESSONS LEARNED ({self.role}) -->\n{_bundle['lessons_learned']}")

        # Skills Index (Progressive Disclosure: names + short descriptions only)
        if self.skill_manager is not None:
            skill_index = self.skill_manager.build_index_prompt(self.role)
            if skill_index:
                if len(skill_index) > 8000:
                    skill_index = skill_index[:8000] + "\n... [use manage_skill(action='list') for more]" 
                sections.append(f"<!-- SKILLS INDEX (PROGRESSIVE DISCLOSURE) -->\n{skill_index}")

        if _bundle["knowledge_graph"]:
            sections.append(f"<!-- L3C: KNOWLEDGE GRAPH -->\n{_bundle['knowledge_graph']}")
        if _bundle["project_rules"]:
            sections.append(f"<!-- L3: PROJECT RULES -->\n{_bundle['project_rules']}")

        if self.lean_mode and self.role not in ("architect", "coder", "qa_reviewer"):
            # Ultra-Lean Lazy Index: announce available files in 1-2 lines instead of dumping thousands of tokens every turn
            lazy_items: list[str] = []
            if (self.memory_dir / "repo_map.md").exists():
                lazy_items.append("repo_map.md (เรียก get_repo_map)")
            if (self.memory_dir / "roadmap.md").exists():
                lazy_items.append("roadmap.md")
            if (self.memory_dir / "task_plan.md").exists():
                lazy_items.append("task_plan.md (เรียก get_next_task)")
            if self.blackboard_dir.exists():
                bbs = [f.name for f in sorted(self.blackboard_dir.glob("*.md"))]
                if bbs:
                    lazy_items.append(f"blackboard: {', '.join(bbs)}")
            if lazy_items:
                sections.append("<!-- ON-DEMAND WORKSPACE INDEX (TOKEN ECONOMY) -->\nAvailable: " + " | ".join(lazy_items))
        else:
            repo_map_text = self._read_optional(self.memory_dir / "repo_map.md")
            if repo_map_text:
                sections.append(f"<!-- L3: REPOSITORY MIND-MAP -->\n{repo_map_text[:6000]}")

            roadmap_text = self._read_optional(self.memory_dir / "roadmap.md")
            if roadmap_text:
                sections.append(f"<!-- L2: ROADMAP -->\n{roadmap_text[-6000:]}")

            task_plan_text = self._read_optional(self.memory_dir / "task_plan.md")
            if task_plan_text:
                sections.append(f"<!-- L2: TASK PLAN -->\n{task_plan_text[-6000:]}")

            if has_prior_history:
                session_summary_text = self._read_optional(_agent_dir / "session_summary.md")
                if not session_summary_text and _is_default_prof:
                    session_summary_text = self._read_optional(self.memory_dir / "session_summary.md")
                if session_summary_text:
                    sections.append(f"<!-- L2: SESSION SUMMARY -->\n{session_summary_text[-6000:]}")

            if self.blackboard_dir.exists():
                for bb_file in sorted(self.blackboard_dir.glob("*.md"))[:6]:
                    bb_text = self._read_optional(bb_file)
                    if bb_text:
                        sections.append(f"<!-- BLACKBOARD: {bb_file.name} -->\n{bb_text[-4000:]}")

        # Proactive Memory RAG / Auto-Recall across Knowledge Graph, Session Summaries & Past Sessions (v81)
        latest_user_q = ""
        for _m in reversed(self.l1_messages):
            if _m.get("role") == "user" and str(_m.get("content") or "").strip():
                latest_user_q = str(_m.get("content") or "").strip()
                break
        if latest_user_q:
            rag_ctx = self.build_auto_recall_context(latest_user_q, top_k=4, max_chars=1800)
            if rag_ctx:
                sections.append(
                    "<!-- AUTO-RECALL MEMORY RAG (HISTORICAL_ARCHIVE_ONLY) -->\n"
                    "<HISTORICAL_ARCHIVE_ONLY> ข้อมูลอ้างอิงจากห้องแชทในอดีตเท่านั้น ห้ามนำมาตอบหรือรันงานซ้ำหากผู้ใช้ไม่ได้ถามถึง:\n"
                    f"{rag_ctx}\n</HISTORICAL_ARCHIVE_ONLY>"
                )

        vp = getattr(self, "stage_viewport", None)
        if isinstance(vp, dict) and vp.get("iframe_width") and vp.get("iframe_height"):
            sections.append(
                f"<!-- STAGE VIEWPORT -->\n"
                f"Present iframe actual size: {vp.get('iframe_width')}x{vp.get('iframe_height')}px "
                f"(device={vp.get('device', 'desktop')}, aspect={vp.get('aspect', 'landscape')}, theme={vp.get('theme', 'dark')}). "
                f"Design Present HTML/charts/visuals to fit cleanly within this viewport without horizontal overflow or forced vertical scrolling."
            )

        assembled = "\n\n".join(sections).strip()
        if len(assembled) > 48000:
            assembled = assembled[:24000] + "\n\n... [system prompt capped for context economy] ...\n\n" + assembled[-22000:]
        return assembled

    @staticmethod
    def _tokenize_for_recall(text: str) -> set[str]:
        _GREETINGS = {
            "สวัสดี", "สวัสดีครับ", "สวัสดีค่ะ", "หวัดดี", "ดีครับ", "ดีค่ะ",
            "ทักทาย", "ขอบคุณ", "ขอบคุณครับ", "ขอบคุณค่ะ", "บอส",
            "hello", "hey", "hi", "good morning", "good evening",
        }
        low = str(text or "").lower().strip()
        if not low or low in STOP_WORDS or low in _GREETINGS:
            return set()
        raw_words = re.findall(r"[a-z0-9_]{3,}|[\u0e00-\u0e7f]{2,}", low)
        words = {w for w in raw_words if w not in STOP_WORDS and w not in _GREETINGS}
        if not words:
            return set()
        # Add Thai 3-char sliding n-grams only for non-greeting, non-stopword runs
        for tr in re.findall(r"[\u0e00-\u0e7f]{4,}", low)[:25]:
            if tr in STOP_WORDS or tr in _GREETINGS or tr.startswith("สวัสดี"):
                continue
            for idx in range(0, min(len(tr) - 2, 18), 2):
                words.add(tr[idx : idx + 3])
        return {w for w in words if w not in STOP_WORDS and w not in _GREETINGS}

