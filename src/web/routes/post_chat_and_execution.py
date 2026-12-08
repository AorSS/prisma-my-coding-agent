"""Modular HTTP route handlers for Prisma Web Control Center."""

from __future__ import annotations

import base64
import json
import mimetypes
import os
import re
import secrets
import threading
import time
import urllib.parse
from http import HTTPStatus
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

import yaml

from src.agents.base_agent import BaseAgent
from src.agents.execution_controller import ExecutionController
from src.agents.orchestrator import Orchestrator
from src.config_loader import load_config, resolve_flow_profile
from src.llm_client import LLMClient
from src.mcp.mcp_client import MCPServerConfig
from src.memory.memory_manager import MemoryManager
from src.tools.stage_tools import (
    apply_incremental_3d_edit,
    get_session_model3d,
    get_stage_snapshot_for_session,
    save_session_model3d,
)
from src.translators import list_translators
from src.translators.model_catalog import MODEL_CATALOG, fetch_remote_models
from src.web.middleware import apply_standard_security_headers
from src.web.openapi_spec import build_openapi_spec, render_docs_html




def handle_post_chat_and_execution(
    self: Any,
    ctx: Any,
    path: str,
    raw_bytes: bytes,
    body: dict[str, Any],
    *,
    STATIC_DIR: Path,
    SERVER_VERSION: str,
    PROJECT_ROOT: Path,
) -> bool:
    if path == "/api/core/keys":
        created_k = ctx.core_api.create_key(
            name=str(body.get("name") or "Mobile App Key"),
            scopes=body.get("scopes") if isinstance(body.get("scopes"), list) else None,
        )
        self._send_json({"ok": True, "key": created_k, "core_api": ctx.core_api.get_public_config()})
        return True

    # --- Live Execution Controls: Pause / Resume / Break / Mid-Run Steer ---
    if path == "/api/execution/pause":
        self._send_json(ctx.get_controller().pause())
        return True

    if path == "/api/execution/resume":
        self._send_json(ctx.get_controller().resume())
        return True

    if path == "/api/execution/stop":
        self._send_json(ctx.get_controller().stop())
        return True

    if path == "/api/execution/approve":
        ctrl_target = ctx.get_pending_approval_controller()
        self._send_json(
            ctrl_target.resolve_approval(
                approved=bool(body.get("approved", False)),
                allow_always=bool(body.get("allow_always", False)),
            )
        )
        return True

    if path == "/api/execution/auto-approve":
        self._send_json(ctx.get_controller().set_auto_approve_shell(bool(body.get("enabled", False))))
        return True

    if path == "/api/execution/steer":
        ctrl = ctx.get_controller()
        if body.get("only_if_running") and ctrl.state in ("idle", "stopped", "error"):
            self._send_json({"ok": False, "idle": True, "execution": ctrl.snapshot()})
            return True
        item = ctrl.inject_steer(str(body.get("text", "")))
        self._send_json({"ok": True, "item": item, "execution": ctrl.snapshot()})
        return True

    if path == "/api/chat/polish":
        raw_text = str(body.get("text") or "").strip()
        if not raw_text:
            self._send_json({"ok": False, "error": "Please type a message before polishing"}, status=400)
            return True
        pid = str(body.get("profile_id") or ctx.orchestrator.active_profile or "prisma").strip().lower() or "prisma"
        try:
            summ_fn = ctx.orchestrator.get_profile_summarize_fn(pid)
            from src.prompts import load_prompt
            _pol_fallback = (
                "คุณคือผู้ช่วยตรวจแก้คำผิด เรียบเรียงประโยค และออกแบบ Prompt มืออาชีพ\n"
                "จากข้อความต้นฉบับของผู้ใช้ด้านล่าง ให้สร้าง 3 เวอร์ชันเป็น JSON object เท่านั้น (ห้ามมีคำอธิบายนอก JSON):\n"
                '{"grammar": "...", "rewrite": "...", "prompt": "..."}\n'
                "- grammar: แก้เฉพาะคำพิมพ์ผิด ตัวสะกด ตกหล่น วรรณยุกต์ และไวยากรณ์ โดยคงเจตนาและน้ำเสียงเดิมของผู้ใช้\n"
                "- rewrite: เรียบเรียงประโยคใหม่ให้ชัดเจน กระชับ อ่านลื่น และสื่อความหมายตรงประเด็น\n"
                "- prompt: แปลงเป็น Prompt คำสั่งที่ชัดเจน มีโครงสร้าง/เงื่อนไขหรือตัวอย่างสั้นๆ เพื่อให้ AI ตอบได้แม่นยำที่สุด\n"
                "ใช้ภาษาเดียวกับข้อความต้นฉบับ"
            )
            prompt_str = load_prompt("chat_polish_guidelines.md", fallback=_pol_fallback) + f"\n\nข้อความต้นฉบับ:\n{raw_text[:2500]}"
            raw_out = str(summ_fn(prompt_str) or "").strip()
            import re as _re_pol
            m_json = _re_pol.search(r"\{[\s\S]*\}", raw_out)
            parsed = json.loads(m_json.group(0)) if m_json else {}
            g_txt = str(parsed.get("grammar") or raw_text).strip()
            r_txt = str(parsed.get("rewrite") or g_txt).strip()
            p_txt = str(parsed.get("prompt") or r_txt).strip()
            self._send_json({
                "ok": True,
                "original": raw_text,
                "options": [
                    {"id": "grammar", "label": "Fix Spelling & Grammar", "desc": "Keep original tone while fixing typos and grammar", "text": g_txt},
                    {"id": "rewrite", "label": "Rewrite Clearly", "desc": "Improve clarity, flow, and conciseness", "text": r_txt},
                    {"id": "prompt", "label": "Pro AI Prompt", "desc": "Add clear structure and constraints for accurate AI output", "text": p_txt},
                ],
            })
        except Exception as exc:
            self._send_json({"ok": False, "error": f"Failed to polish text: {exc}"}, status=500)
        return True

    m_prompt_assist = re.match(r"^/api/sessions/([^/]+)/prompt/assist$", path)
    if m_prompt_assist:
        from src.memory.room_prompt import (
            append_room_prompt_assist_turn,
            clear_room_prompt_assist_history,
            read_room_prompt_assist_history,
        )
        sid = unquote(m_prompt_assist.group(1)).strip()
        pid = str(body.get("profile_id") or ctx.orchestrator.active_profile or "prisma").strip().lower() or "prisma"
        if sid:
            try:
                sess = ctx.orchestrator.session_manager.load_session(sid, activate=False)
                if sess and sess.get("profile_id"):
                    pid = str(sess["profile_id"]).strip().lower() or pid
            except (OSError, ValueError, KeyError):
                pid = pid or "prisma"
        if body.get("clear_history"):
            clear_room_prompt_assist_history(ctx.orchestrator.memory_dir, sid, pid)
            self._send_json({"ok": True, "assist_history": []})
            return True
        instruction = str(body.get("instruction") or "").strip()
        if not instruction:
            self._send_json({"ok": False, "error": "Please enter a question or edit instruction."}, status=400)
            return True
        current_prompt = str(body.get("current_prompt") or "")[:12000]
        persisted_hist = read_room_prompt_assist_history(ctx.orchestrator.memory_dir, sid, pid)
        history = body.get("history") if isinstance(body.get("history"), list) and body.get("history") else persisted_hist
        hist_lines = []
        for turn in history[-8:]:
            if isinstance(turn, dict):
                r_lbl = "User" if str(turn.get("role") or "") == "user" else "Assistant"
                c_txt = str(turn.get("content") or "").strip()[:1000]
                if c_txt:
                    hist_lines.append(f"{r_lbl}: {c_txt}")
        hist_block = ("\n\nPrior Prompt-Editor Chat:\n" + "\n".join(hist_lines)) if hist_lines else ""
        assist_prompt = (
            "You are a dedicated Room Project Prompt (.md) Assistant helping the user inspect, discuss, or refine "
            "this room's Markdown Project Prompt WITHOUT disturbing the main chat room.\n"
            "Return ONLY a valid JSON object (no markdown fences outside JSON):\n"
            '{"reply": "...", "updated_prompt": "..."}\n'
            "- `reply`: Helpful, concise response in the same language as the user's instruction.\n"
            "- `updated_prompt`: If the user asked to edit, add, remove, translate, or rewrite the prompt, provide the COMPLETE updated Markdown prompt here; "
            "if the user only asked a question without requesting an edit, set `updated_prompt` to an empty string `""`.\n\n"
            f"Current Room Project Prompt (.md):\n```markdown\n{current_prompt or '(empty)'}\n```"
            f"{hist_block}\n\n"
            f"User Request:\n{instruction[:3000]}"
        )
        try:
            summ_fn = ctx.orchestrator.get_profile_summarize_fn(pid)
            raw_out = str(summ_fn(assist_prompt) or "").strip()
            m_json = re.search(r"\{[\s\S]*\}", raw_out)
            parsed = json.loads(m_json.group(0)) if m_json else {}
            reply_txt = str(parsed.get("reply") or raw_out or "Done.").strip()
            updated_txt = str(parsed.get("updated_prompt") or "").strip()
            new_hist = append_room_prompt_assist_turn(
                ctx.orchestrator.memory_dir, sid, pid, instruction, reply_txt, updated_txt
            )
            self._send_json({"ok": True, "reply": reply_txt, "updated_prompt": updated_txt, "assist_history": new_hist})
        except (ValueError, KeyError, RuntimeError, OSError, json.JSONDecodeError) as exc:
            self._send_json({"ok": False, "error": f"Prompt assistant failed: {exc}"}, status=500)
        return True

    if path == "/api/chat":
        if isinstance(body.get("stage_viewport"), dict) and hasattr(ctx, "orchestrator"):
            if not hasattr(ctx.orchestrator, "stage_state") or not isinstance(ctx.orchestrator.stage_state, dict):
                ctx.orchestrator.stage_state = {}
            ctx.orchestrator.stage_state["viewport"] = dict(body["stage_viewport"])
            if hasattr(ctx.orchestrator, "memory") and ctx.orchestrator.memory is not None:
                ctx.orchestrator.memory.stage_viewport = dict(body["stage_viewport"])
        if body.get("enqueue"):
            saved = ctx.save_attachments(body.get("attachments") or [], session_id=body.get("session_id"))
            item = ctx.queue.add_item(
                text=str(body.get("message", "")),
                role=str(body.get("role") or ctx.orchestrator.active_profile),
                attachments=saved,
            )
            self._send_json({"queued": True, "item": item, "queue": ctx.queue.load()})
            return True
        if body.get("async"):
            started = ctx.start_async_chat(
                message=str(body.get("message", "")),
                role=str(body.get("role") or ctx.orchestrator.active_profile),
                attachments=body.get("attachments") or [],
                mode=body.get("mode") or None,
                depth=body.get("depth") or None,
                session_id=body.get("session_id") or None,
            )
            self._send_json(started)
            return True
        res = ctx.execute_chat(
            message=str(body.get("message", "")),
            role=str(body.get("role") or ctx.orchestrator.active_profile),
            attachments=body.get("attachments") or [],
            mode=body.get("mode") or None,
            depth=body.get("depth") or None,
            session_id=body.get("session_id") or None,
        )
        self._send_json(res)
        return True

    if path == "/api/cron":
        job = ctx.orchestrator.cron_manager.create_job(
            profile_id=str(body.get("profile_id") or ctx.orchestrator.active_profile),
            name=str(body.get("name") or "AI Cron Task"),
            prompt=str(body.get("prompt") or ""),
            schedule_type=str(body.get("schedule_type") or "daily"),
            schedule_value=str(body.get("schedule_value") or "08:00"),
            weekdays=str(body.get("weekdays") or ""),
            enabled=bool(body.get("enabled", True)),
            notify_channel=str(body.get("notify_channel") or ""),
            notify_chat_id=str(body.get("notify_chat_id") or ""),
        )
        self._send_json({"ok": True, "job": job, "jobs": ctx.orchestrator.cron_manager.list_jobs(profile_id=job["profile_id"])})
        return True

    m_cron_run = re.match(r"^/api/cron/([^/]+)/([^/]+)/run$", path)
    if m_cron_run:
        pid_c, jid_c = unquote(m_cron_run.group(1)), unquote(m_cron_run.group(2))
        res_c = ctx.orchestrator.cron_manager.run_job_now(pid_c, jid_c)
        self._send_json(res_c, status=200 if res_c.get("ok") else 400)
        return True

    m_prof_clone = re.match(r"^/api/profiles/([^/]+)/clone-from$", path)
    if m_prof_clone:
        tgt_p = unquote(m_prof_clone.group(1)).strip().lower()
        res_cl = ctx.orchestrator.clone_profile_settings(
            source_profile=str(body.get("source_profile", "")),
            target_profile=tgt_p,
            include_config=bool(body.get("include_config", True)),
            include_base_skill_states=bool(body.get("include_base_skill_states", True)),
            include_private_skills=bool(body.get("include_private_skills", False)),
            append_saved_models=bool(body.get("append_saved_models", False)),
        )
        ctx._notify_live_reload("config_reloaded")
        res_cl["saved_models"] = ctx.orchestrator.list_profile_saved_models(tgt_p)
        self._send_json(res_cl)
        return True

    m_prof_m_act = re.match(r"^/api/profiles/([^/]+)/models/activate$", path)
    if m_prof_m_act:
        pname = unquote(m_prof_m_act.group(1)).strip().lower()
        preset_id = str(body.get("id") or body.get("preset_id") or "").strip()
        activated = ctx.orchestrator.activate_profile_model_preset(pname, preset_id)
        ctx._notify_live_reload("config_reloaded")
        self._send_json({
            "ok": True,
            "profile_id": pname,
            "activated": activated,
            "saved_models": ctx.orchestrator.list_profile_saved_models(pname),
            "message": f"Switched @{pname} model to {activated['id']}",
        })
        return True

    m_prof_m_add = re.match(r"^/api/profiles/([^/]+)/models$", path)
    if m_prof_m_add:
        pname = unquote(m_prof_m_add.group(1)).strip().lower()
        saved_m = ctx.orchestrator.save_profile_model_preset(pname, body, activate=bool(body.get("activate", True)))
        ctx._notify_live_reload("config_reloaded")
        self._send_json({
            "ok": True,
            "profile_id": pname,
            "model_preset": saved_m,
            "saved_models": ctx.orchestrator.list_profile_saved_models(pname),
            "message": f"Saved model config {saved_m['id']} for @{pname}",
        })
        return True

    if path == "/api/skills/copy":
        msg = ctx.orchestrator.copy_skill_from_profile(
            source_profile=str(body.get("source_profile", "")),
            skill_name=str(body.get("skill_name") or body.get("name") or ""),
            target_profile=str(body.get("target_profile") or ctx.orchestrator.active_profile),
        )
        ok_cp = msg.startswith("OK:")
        self._send_json({"ok": ok_cp, "message": msg}, status=200 if ok_cp else 400)
        return True

    if path == "/api/skills/import":
        scope = str(body.get("scope") or "profile").strip().lower()
        pid = str(body.get("profile_id") or ctx.orchestrator.active_profile)
        sm = (
            ctx.orchestrator.skill_manager
            if scope in ("base", "global", "shared")
            else ctx.orchestrator.get_profile_skill_manager(pid)
        )
        res = sm.import_external_skill(
            source=str(body.get("source") or ""),
            name=str(body.get("name") or ""),
            adapt_tools=bool(body.get("adapt_tools", True)),
        )
        self._send_json(res, status=200 if res.get("ok") else 400)
        return True


    return False
