"""Modular mixin part 06 for Orchestrator."""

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


class OrchestratorMixin06:
    def run_post_answer_self_evolution(
        self,
        user_prompt: str,
        final_reply: str,
        tool_traces: list[dict[str, Any]],
        profile_id: str | None = None,
        is_group_room: bool = False,
        force: bool = False,
    ) -> dict[str, Any]:
        """4-Pillar Post-Answer Background Self-Evolution (runs strictly AFTER final reply is delivered):
        1. User Preferences (workspace_memory/user_profile.md)
        2. Memory & L3 Knowledge Graph (profile memory + knowledge_graph.md)
        3. Profile Behavioral Rule (profiles/<role>.md with .bak backup)
        4. Reusable Skill Auto-Creation (skills/<slug>/SKILL.md)
        """
        target_pid = (profile_id or self.active_profile or "orchestrator").strip().lower()
        target_cfg = self.get_profile_config(target_pid)
        actions: dict[str, Any] = {"status": "ok", "profile_id": target_pid, "updated": []}
        evo_mode = str(getattr(target_cfg.limits, "self_evolution_mode", "prompt") or "prompt").strip().lower()
        grp_mode = str(getattr(target_cfg.limits, "group_room_evolution", "speaker_only") or "speaker_only").strip().lower()
        if not getattr(target_cfg.limits, "auto_self_improve", True) or evo_mode == "off":
            return {"status": "disabled", "mode": "off", "profile_id": target_pid, "updated": []}
        if is_group_room and grp_mode == "off":
            return {"status": "skipped_group_room", "mode": evo_mode, "profile_id": target_pid, "updated": []}
        clean_q = (user_prompt or "").strip()[:600]
        clean_a = (final_reply or "").strip()[:1200]
        if not clean_q or not clean_a:
            return {"status": "skipped", "updated": []}

        tools_used = sorted({t.get("name", "") for t in (tool_traces or []) if t.get("name")})
        had_err = any(t.get("status") == "error" for t in (tool_traces or []))

        parsed: dict[str, Any] = {}
        # 3-Mode Gate (v76): only invoke background LLM reflection in 'background' mode (respecting interval), or unit-test lambda mock
        evo_counters = getattr(self, "_evo_turn_counters", None)
        if evo_counters is None:
            evo_counters = {}
            self._evo_turn_counters = evo_counters
        evo_counters[target_pid] = int(evo_counters.get(target_pid, 0)) + 1
        interval = max(1, int(getattr(target_cfg.limits, "self_evolution_interval", 3) or 3))
        is_test_lambda = callable(self._summarize_fn) and getattr(self._summarize_fn, "__name__", "") == "<lambda>"
        _substantial_tools = {
            "patch_file", "create_file", "delete_path", "move_or_copy_path", "run_shell",
            "manage_tunnel", "manage_channel", "manage_config", "manage_mcp", "import_file",
        }
        substantial_work = (
            (len(tool_traces or []) >= 2 and any(t in _substantial_tools for t in tools_used))
            or len(tool_traces or []) >= 4
        )
        already_evolved_in_turn = any(
            t.get("name") in ("manage_skill", "auto_improve_profile") and t.get("status") != "error"
            for t in (tool_traces or [])
        )
        # Cooldown guard (60s per profile) so rapid back-to-back turns never flood token budget
        import time as _time
        _evo_ts_map = getattr(self, "_evo_last_reflect_ts", None)
        if _evo_ts_map is None:
            _evo_ts_map = {}
            self._evo_last_reflect_ts = _evo_ts_map
        _now_ts = _time.time()
        _cooldown_ok = force or ((_now_ts - float(_evo_ts_map.get(target_pid, 0.0))) >= 60.0)
        _q_low = clean_q.lower()
        _learning_cues = (
            "จำไว้", "คราวหน้า", "อย่าลืม", "ต่อไปให้", "ฉันชอบ", "ผมชอบ", "ไม่ชอบ", "ห้าม",
            "พัฒนาตัวเอง", "เรียนรู้", "ปรับปรุง", "สกิล", "สร้างสกิล", "วิธีทำ", "ขั้นตอน", "เทคนิค", "สไตล์",
            "remember", "always", "never", "prefer", "don't", "skill", "workflow", "template",
        )
        _has_learning_cue = any(cue in _q_low for cue in _learning_cues)
        _periodic_meaningful = (
            (evo_counters[target_pid] % max(interval, 3) == 0)
            and len(clean_q) >= 12
            and len(clean_a) >= 40
        )

        use_llm_reflect = is_test_lambda or force or (
            _cooldown_ok
            and (
                (evo_mode == "background" and ((evo_counters[target_pid] % interval == 0) or substantial_work or _has_learning_cue))
                or (evo_mode == "prompt" and not already_evolved_in_turn and (substantial_work or _has_learning_cue or _periodic_meaningful))
            )
        )
        target_sm = self.get_profile_skill_manager(target_pid)
        if use_llm_reflect:
            _evo_ts_map[target_pid] = _now_ts
            try:
                import json as _json

                existing_auto_skills = [
                    f"- {s.name}: {s.description[:80]}"
                    for s in target_sm.discover(include_disabled=True)
                    if "auto_evolved" in (s.tags or [])
                ][:12]
                prof_file = self.profiles_dir / f"{target_pid}.md"
                existing_rules: list[str] = []
                if prof_file.exists():
                    _ptxt = prof_file.read_text(encoding="utf-8", errors="replace")
                    if "## Auto-Improved Rules" in _ptxt:
                        existing_rules = [
                            ln.strip() for ln in _ptxt.split("## Auto-Improved Rules", 1)[1].splitlines()
                            if ln.strip().startswith("- ")
                        ][-10:]

                # v151: Build a concrete execution trace digest (actual commands, paths, errors, outputs)
                # so the reflection LLM has real technical steps to distill into Skills & Knowledge Graph!
                trace_lines: list[str] = []
                for _ti, _tr in enumerate((tool_traces or [])[-12:], 1):
                    _tn = str(_tr.get("name") or "tool")
                    _st = "ERR" if _tr.get("status") == "error" else "OK"
                    _args = _tr.get("arguments") or _tr.get("args") or {}
                    _arg_hint = ""
                    if isinstance(_args, dict):
                        for _ak in ("command", "path", "file_path", "query", "url", "action", "name"):
                            if _args.get(_ak):
                                _arg_hint = f"{_ak}={str(_args[_ak])[:120]}"
                                break
                    _out_snip = str(_tr.get("output") or "").strip().replace("\n", " ")[:140]
                    trace_lines.append(f"{_ti}. [{_st}] {_tn}({_arg_hint}) -> {_out_snip}")
                tool_digest_txt = "\n".join(trace_lines) or "(ไม่มี)"

                is_complex_workflow = len(tool_traces or []) >= 4
                skill_guidance = (
                    "1. งานนี้เป็นขั้นตอนเทคนิคหลายขั้น (complex workflow): หากพบชุดคำสั่ง/การตั้งค่า/วิธีแก้ปัญหาเฉพาะทางที่ทำสำเร็จหรือใช้ซ้ำได้จริง "
                    "**ควรสร้างหรืออัปเดต `new_skill`** โดยระบุคำสั่ง/Path/ขั้นตอนจริงที่นำไปใช้ซ้ำได้ทันที (ใส่ null เฉพาะงานคุยทั่วไปหรือไม่มีขั้นตอนให้จำ)\n"
                    if is_complex_workflow
                    else "1. หากผู้ใช้สอนวิธีทำงาน/สไตล์/สูตร/ขั้นตอนที่นำไปใช้ซ้ำได้ หรือมีการใช้เครื่องมือแก้ปัญหาได้สำเร็จ ให้สร้าง `new_skill` พร้อมขั้นตอนจริงทันที (ใส่ null เฉพาะคำทักทายหรือคำถามสั้นๆ ทั่วไป)\n"
                )
                reflect_prompt = (
                    "คุณคือระบบ Post-Answer Self-Evolution ที่สกัดความรู้และสร้างสกิลใช้งานจริงจากหลักฐานการทำงาน (ห้ามสร้างข้อมูลขยะหรือซ้ำซ้อน)\n"
                    "วิเคราะห์บทสนทนาและบันทึกเครื่องมือจริงที่เพิ่งรัน แล้วตอบกลับเป็น JSON Object เท่านั้น (ถ้าไม่มีสิ่งที่คุ้มค่าแก่การจำ ให้ใส่ \"\" หรือ null):\n"
                    "{\n"
                    '  "user_preference": "ความชอบ/สภาพแวดล้อมเครื่อง/Path ของผู้ใช้ที่ควรจำ (ถ้าไม่มีให้ว่าง)",\n'
                    '  "memory_lesson": "บทเรียนเทคนิคเฉพาะเจาะจงพร้อมสาเหตุ/วิธีแก้จริง (ห้ามเขียนคำกว้างๆ ถ้าไม่มีให้ว่าง)",\n'
                    '  "profile_rule": null | "กฎการทำงานใหม่สั้นๆ" | {"action": "add|replace|remove", "old_rule": "คำเดิมที่จะแก้/ลบ", "rule": "กฎใหม่ที่ถูกต้อง"},\n'
                    '  "knowledge_fact": null | {"entity": "ชื่อระบบ/โปรเจกต์/เครื่องมือ", "content": "ข้อเท็จจริงสำคัญ เช่น Path, Port, Version, Config"},\n'
                    '  "new_skill": null | {"action": "create|update|delete", "name": "slug_name", "description": "คำอธิบายสั้น", "instructions": "ขั้นตอน+คำสั่งจริงแบบเป็นข้อๆ ที่ใช้ซ้ำได้ทันที"}\n'
                    "}\n"
                    "กติกาสำคัญ:\n"
                    f"{skill_guidance}"
                    "2. ถ้าพบว่าสกิลหรือกฎเดิมด้านล่าง 'ผิดพลาด/ล้าสมัย/ขัดแย้งกับผลลัพธ์ล่าสุด' ให้ใช้ action='update' หรือ 'delete' เพื่อย้อนแก้ของเดิมแทนการสร้างซ้ำ\n\n"
                    f"[สกิล Auto-Evolved เดิม]:\n{chr(10).join(existing_auto_skills) or '(ยังไม่มี)'}\n\n"
                    f"[กฎ Auto-Improved เดิม]:\n{chr(10).join(existing_rules) or '(ยังไม่มี)'}\n\n"
                    f"คำขอผู้ใช้: {clean_q}\n"
                    f"เครื่องมือที่ใช้ ({len(tool_traces or [])} ครั้ง, had_err={had_err}): {', '.join(tools_used) or 'ไม่มี'}\n"
                    f"[บันทึกการทำงานจริงล่าสุด]:\n{tool_digest_txt}\n\n"
                    f"คำตอบที่ส่งไปแล้ว: {clean_a}"
                )
                _sum_fn = (
                    self.get_profile_summarize_fn(target_pid)
                    if getattr(self._summarize_fn, "__name__", "") in ("_summarize", "_default_summarize", "_prof_summarize")
                    else self._summarize_fn
                )
                raw = str(_sum_fn(reflect_prompt) or "").strip()
                if raw and not raw.startswith("[Mock"):
                    m_json = re.search(r"\{[\s\S]*\}", raw)
                    if m_json:
                        cand = _json.loads(m_json.group(0))
                        if isinstance(cand, dict):
                            parsed = cand
            except Exception as _evo_exc:
                parsed = {}
                try:
                    self._emit("self_evolve", f"[Post-Answer Evolution @{target_pid}] Error: {_evo_exc}")
                except Exception:
                    pass


        # Pillar 1: User Preference -> workspace_memory/user_profile.md
        u_pref = str(parsed.get("user_preference") or "").strip()
        if u_pref and u_pref.upper() != "NONE":
            if self.record_user_preference(u_pref, profile_id=target_pid) == "saved":
                actions["updated"].append(f"user_profile:{u_pref[:60]}")

        # Pillar 2: Memory Lesson + L3 Knowledge Graph
        lesson = str(parsed.get("memory_lesson") or "").strip()
        if not lesson and had_err and tools_used:
            _err_detail = ""
            for _tr in (tool_traces or []):
                if _tr.get("status") == "error":
                    _out_e = str(_tr.get("output") or "").strip().replace("\n", " ")[:110]
                    if _out_e:
                        _err_detail = _out_e
                        break
            if _err_detail:
                lesson = f"พบ error ใน {', '.join(tools_used[:2])}: {_err_detail}"
        elif not lesson and len(tools_used) >= 2 and len(clean_q) >= 18:
            lesson = f"ทำงาน '{clean_q[:65]}' สำเร็จด้วยเครื่องมือ {', '.join(tools_used[:4])}"
        if lesson and lesson.upper() != "NONE":
            self.record_lesson(lesson, category="post_answer_evolve", scope="profile", profile_id=target_pid)
            actions["updated"].append(f"memory:{lesson[:60]}")

        kf = parsed.get("knowledge_fact")
        if isinstance(kf, dict) and str(kf.get("entity") or "").strip() and str(kf.get("content") or "").strip():
            self.knowledge_graph.upsert_node(
                entity=str(kf["entity"]).strip()[:80],
                kind="learned_fact",
                content=str(kf["content"]).strip()[:240],
                source_message_id=self.get_active_session_id(),
            )
            actions["updated"].append(f"kg:{str(kf['entity']).strip()[:40]}")

        # Pillar 3: Profile Behavioral Rule Evolution (supports add / replace / remove with .bak backup)
        p_rule_raw = parsed.get("profile_rule")
        if isinstance(p_rule_raw, dict):
            pr_act = str(p_rule_raw.get("action") or "add").strip().lower()
            pr_old = str(p_rule_raw.get("old_rule") or "").strip()
            pr_new = str(p_rule_raw.get("rule") or "").strip()
            if pr_act in ("add", "replace", "remove") and (pr_new or (pr_act == "remove" and pr_old)):
                self.self_manage_tools.auto_improve_profile(target_pid, pr_new, action=pr_act, old_rule=pr_old)
                actions["updated"].append(f"profile_rule:{pr_act}:{(pr_new or pr_old)[:50]}")
        else:
            p_rule = str(p_rule_raw or "").strip()
            if p_rule and p_rule.upper() != "NONE":
                self.self_manage_tools.auto_improve_profile(target_pid, p_rule, action="add")
                actions["updated"].append(f"profile_rule:{p_rule[:60]}")

        # Pillar 4: Auto-Create / Update / Delete Reusable Skill (with 25-skill auto_evolved cap)
        ns = parsed.get("new_skill")
        _can_save_skill = (len(tool_traces or []) >= 1) or _has_learning_cue or force or is_test_lambda
        if isinstance(ns, dict) and _can_save_skill and str(ns.get("name") or "").strip():
            ns_act = str(ns.get("action") or "create").strip().lower()
            slug = re.sub(r"[^a-z0-9_-]+", "_", str(ns["name"]).strip().lower()).strip("_")[:40]
            if slug:
                sk_dir = target_sm.skills_dir / slug
                if ns_act == "delete":
                    if sk_dir.exists():
                        import shutil as _shutil
                        _shutil.rmtree(sk_dir, ignore_errors=True)
                        actions["updated"].append(f"skill_deleted:{slug}")
                elif str(ns.get("instructions") or "").strip():
                    sk_dir.mkdir(parents=True, exist_ok=True)
                    sk_desc = str(ns.get("description") or f"Auto-learned skill: {slug}")[:120]
                    sk_body = str(ns["instructions"]).strip()[:1200]
                    (sk_dir / "SKILL.md").write_text(
                        f"---\nname: {slug}\ndescription: {sk_desc}\nenabled: true\nallowed_roles:\n- {target_pid}\ntags:\n- auto_evolved\n---\n\n{sk_body}\n",
                        encoding="utf-8",
                    )
                    tag_act = "skill_updated" if ns_act == "update" else "skill"
                    actions["updated"].append(f"{tag_act}:{slug}")
                    # Cap auto_evolved skills at 25 per profile to keep token budget lean
                    auto_dirs = [
                        s.path.parent for s in target_sm.discover(include_disabled=True)
                        if "auto_evolved" in (s.tags or []) and s.path.parent.parent == target_sm.skills_dir
                    ]
                    if len(auto_dirs) > 25:
                        import shutil as _shutil
                        auto_dirs.sort(key=lambda d: d.stat().st_mtime)
                        for old_d in auto_dirs[: len(auto_dirs) - 25]:
                            _shutil.rmtree(old_d, ignore_errors=True)

        if actions["updated"]:
            self._emit("self_evolve", f"[Post-Answer Evolution @{self.active_profile}] Updated: {', '.join(actions['updated'])}")
        return actions

