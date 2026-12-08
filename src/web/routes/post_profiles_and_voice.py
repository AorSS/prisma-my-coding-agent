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
from src.core.key_router import GLOBAL_KEY_ROUTER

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




def handle_post_profiles_and_voice(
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
    m_prof_av_post = re.match(r"^/api/profiles/([^/]+)/avatar$", path)
    if m_prof_av_post:
        pname = urllib.parse.unquote(m_prof_av_post.group(1))
        av = ctx.orchestrator.set_profile_avatar(
            pname,
            emoji=body.get("emoji"),
            color=body.get("color"),
            image_data_url=body.get("image_data_url"),
            clear_image=bool(body.get("clear_image", False)),
        )
        self._send_json({"ok": True, "avatar": av, "profiles": ctx.orchestrator.list_profiles()})
        return True

    if path == "/api/stage":
        if isinstance(body, dict) and body.get("action") == "set_viewport" and isinstance(body.get("viewport"), dict):
            if not hasattr(ctx.orchestrator, "stage_state") or not isinstance(ctx.orchestrator.stage_state, dict):
                ctx.orchestrator.stage_state = {}
            ctx.orchestrator.stage_state["viewport"] = dict(body["viewport"])
            if hasattr(ctx.orchestrator, "memory") and ctx.orchestrator.memory is not None:
                ctx.orchestrator.memory.stage_viewport = dict(body["viewport"])
            self._send_json({"ok": True, "viewport": ctx.orchestrator.stage_state["viewport"]})
            return True
        res_s = ctx.orchestrator.registry.execute(ctx.orchestrator.active_profile, "manage_stage_board", body if isinstance(body, dict) else {"action": "get_state"})
        self._send_json({"ok": not str(res_s).startswith("ERROR"), "message": str(res_s), "stage": getattr(ctx.orchestrator, "stage_state", {})})
        return True

    if path == "/api/voice/tool-exec":
        tname = str(body.get("tool") or "").strip()
        targs = body.get("args") if isinstance(body.get("args"), dict) else {}
        tprof = str(body.get("profile") or ctx.orchestrator.active_profile or "prisma").strip()
        tsess = str(body.get("session_id") or "").strip() or None
        if not tname:
            self._send_json({"ok": False, "error": "Tool name is required"}, status=400)
            return True
        try:
            if tname == "show_voice_app":
                self._send_json({"ok": True, "tool": tname, "ui_action": "show_voice_app", "args": targs, "result": f"Displayed {targs.get('title', 'App')} on Voice Visual Canvas."})
                return True
            if tname == "edit_3d_scene":
                scene_obj, msg_3d = apply_incremental_3d_edit(ctx.orchestrator, tsess, targs)
                act_3d = str(targs.get("action") or "get_scene").strip().lower()
                if act_3d == "get_scene":
                    self._send_json({"ok": True, "tool": tname, "result": msg_3d})
                else:
                    ui_args = {
                        "title": str(scene_obj.get("title") or "Prisma 3D CAD Studio"),
                        "mode": "3d",
                        "size": "wide",
                        "content": json.dumps(scene_obj, ensure_ascii=False),
                    }
                    self._send_json({"ok": not msg_3d.startswith("ERROR"), "tool": tname, "ui_action": "show_voice_app", "args": ui_args, "result": msg_3d})
                return True
            if tname in ("dispatch_voice_job", "delegate_to_prisma"):
                task_txt = str(targs.get("task") or targs.get("prompt") or "").strip()
                title_txt = str(targs.get("title") or "").strip()
                target_prof = str(targs.get("profile") or tprof).strip() or tprof
                if not task_txt:
                    self._send_json({"ok": False, "tool": tname, "error": "Task instruction is required"}, status=400)
                    return True
                jres = ctx.voice_jobs.dispatch_job(ctx, title=title_txt, task=task_txt, profile_id=target_prof, parent_session_id=str(body.get("session_id") or ""), allow_parallel=bool(targs.get("allow_parallel", False)))
                self._send_json({"ok": bool(jres.get("ok")), "tool": tname, "job": jres, "result": json.dumps(jres, ensure_ascii=False)})
                return True
            if tname == "check_voice_jobs":
                jid = str(targs.get("job_id") or "").strip()
                if jid:
                    job = ctx.voice_jobs.get_job(ctx, jid)
                    self._send_json({"ok": bool(job), "tool": tname, "result": json.dumps(job or {"error": "not found"}, ensure_ascii=False)})
                else:
                    jobs = ctx.voice_jobs.list_jobs(ctx, limit=12)
                    self._send_json({"ok": True, "tool": tname, "result": json.dumps(jobs, ensure_ascii=False)})
                return True
            if tname == "approve_voice_job":
                jid = str(targs.get("job_id") or "").strip()
                ap_res = ctx.voice_jobs.approve_job(
                    ctx,
                    job_id=jid,
                    approved=bool(targs.get("approved", True)),
                    allow_always=bool(targs.get("allow_always", False)),
                )
                self._send_json({"ok": bool(ap_res.get("ok")), "tool": tname, "result": json.dumps(ap_res, ensure_ascii=False)})
                return True
            if tname == "recall_voice_memory":
                q_mem = str(targs.get("query") or "").strip()
                kg_hit = ctx.orchestrator.registry.execute(tprof, "query_knowledge_graph", {"query": q_mem})
                hist_hit = ctx.orchestrator.registry.execute(tprof, "recall_chat_history", {"query": q_mem, "cross_session": True, "limit": 5})
                self._send_json({"ok": True, "tool": tname, "result": f"[Knowledge Graph]\n{kg_hit}\n\n[Past Sessions]\n{hist_hit}"[:3200]})
                return True
            if tname == "ask_prisma_deep_think":
                q_dt = str(targs.get("question") or "").strip()
                dt_res = ctx.orchestrator.run_task(q_dt, mode="chat", profile_id=tprof)
                ans = dt_res.get("final_answer") if isinstance(dt_res, dict) else str(dt_res)
                self._send_json({"ok": True, "tool": tname, "result": str(ans or "")[:3200]})
                return True
            if tname == "get_weather":
                loc_q = str(targs.get("location") or "Bangkok").strip() or "Bangkok"
                w_res = ctx.orchestrator.web_tools.get_weather(loc_q)
                self._send_json({"ok": True, "tool": tname, "result": str(w_res)})
                return True
            actual_tname = "list_directory" if tname == "list_files" else tname
            prev_seq = int(getattr(ctx, "_ui_command_seq", 0))
            res_tool = ctx.orchestrator.registry.execute(tprof, actual_tname, targs)
            resp_obj: dict[str, Any] = {"ok": True, "tool": tname, "result": str(res_tool)}
            cur_seq = int(getattr(ctx, "_ui_command_seq", 0))
            if cur_seq > prev_seq and getattr(ctx, "_last_ui_command", None):
                resp_obj["ui_action"] = "ui_command"
                resp_obj["ui_command"] = ctx._last_ui_command
            self._send_json(resp_obj)
        except Exception as _te:
            self._send_json({"ok": False, "tool": tname, "error": str(_te)}, status=500)
        return True

    if path == "/api/voice/jobs/approve":
        jid = str(body.get("job_id") or "").strip()
        ap_res = ctx.voice_jobs.approve_job(
            ctx,
            job_id=jid,
            approved=bool(body.get("approved", True)),
            allow_always=bool(body.get("allow_always", False)),
        )
        self._send_json(ap_res)
        return True

    if path == "/api/voice/webrtc/offer":
        from src.web.webrtc_voice_bridge import WEBRTC_VOICE_BRIDGE
        sdp = str((body or {}).get("sdp") or "")
        sdp_type = str((body or {}).get("type") or "offer")
        cid = str((body or {}).get("client_id") or "")
        try:
            res_rtc = WEBRTC_VOICE_BRIDGE.handle_offer(sdp=sdp, sdp_type=sdp_type, client_id=cid)
            status_code = 200 if res_rtc.get("ok") else (503 if not res_rtc.get("available") else 400)
            self._send_json(res_rtc, status=status_code)
        except Exception as _we:
            self._send_json({"ok": False, "available": True, "error": str(_we)}, status=500)
        return True

    if path == "/api/voice/webrtc/close":
        from src.web.webrtc_voice_bridge import WEBRTC_VOICE_BRIDGE
        sid_rtc = str((body or {}).get("session_id") or "")
        try:
            self._send_json(WEBRTC_VOICE_BRIDGE.close_session(sid_rtc))
        except Exception as _we:
            self._send_json({"ok": False, "error": str(_we)}, status=500)
        return True

    m_prof_mod_reveal = re.match(r"^/api/profiles/([^/]+)/models/reveal-key$", path)
    if m_prof_mod_reveal:
        pname = urllib.parse.unquote(m_prof_mod_reveal.group(1)).strip().lower()
        preset_id = str((body or {}).get("id") or "").strip()
        if not preset_id:
            self._send_json({"ok": False, "error": "Missing model id"}, status=400)
            return True
        api_key = ctx.orchestrator.reveal_profile_saved_model_key(pname, preset_id)
        self._send_json({"ok": True, "api_key": api_key})
        return True

    m_prof_mod_reorder = re.match(r"^/api/profiles/([^/]+)/models/reorder$", path)
    if m_prof_mod_reorder:
        pname = urllib.parse.unquote(m_prof_mod_reorder.group(1)).strip().lower()
        ordered_ids = [str(x) for x in ((body or {}).get("ordered_ids") or []) if x]
        saved_models = ctx.orchestrator.reorder_profile_saved_models(pname, ordered_ids)
        self._send_json({"ok": True, "saved_models": saved_models})
        return True

    m_prof_mod_add_key = re.match(r"^/api/profiles/([^/]+)/models/add-key$", path)
    if m_prof_mod_add_key:
        pname = urllib.parse.unquote(m_prof_mod_add_key.group(1)).strip().lower()
        preset_id = str((body or {}).get("id") or "").strip()
        api_key = str((body or {}).get("api_key") or "").strip()
        kname = str((body or {}).get("name") or "").strip()
        if not preset_id or not api_key:
            self._send_json({"ok": False, "error": "Model and API Key are required"}, status=400)
            return True
        items = ctx.orchestrator.list_profile_saved_models(pname)
        item = next((x for x in items if str(x.get("id")) == preset_id), None)
        if not item:
            self._send_json({"ok": False, "error": "Model not found in library"}, status=404)
            return True
        k_entry = GLOBAL_KEY_ROUTER.upsert_key({
            "name": kname or f"{item.get('label') or item.get('model')} Key",
            "provider": str(item.get("provider") or "gemini_native"),
            "api_key": api_key,
            "base_url": str(item.get("base_url") or ""),
        })
        updated = ctx.orchestrator.add_key_to_profile_model_preset(pname, preset_id, k_entry["id"])
        ctx._notify_live_reload("config_reloaded")
        self._send_json({
            "ok": True,
            "key": k_entry,
            "model": updated,
            "saved_models": ctx.orchestrator.list_profile_saved_models(pname),
        })
        return True

    m_prof_voice_sess = re.match(r"^/api/profiles/([^/]+)/voice-session$", path)
    if m_prof_voice_sess:
        pname = urllib.parse.unquote(m_prof_voice_sess.group(1))
        vsess = str((body or {}).get("session_id") or "").strip() or None
        vincog = bool((body or {}).get("incognito", False))
        failed_tid = str((body or {}).get("failed_tracker_id") or "").strip()
        failed_mod = str((body or {}).get("failed_model") or "").strip()
        failed_rsn = str((body or {}).get("failed_reason") or "").strip()
        creds = ctx.orchestrator.get_profile_voice_session_credentials(pname, session_id=vsess, incognito=vincog)
        if isinstance(creds, dict):
            lib_live = []
            if hasattr(ctx.orchestrator, "list_profile_models_for_capability"):
                lib_live = ctx.orchestrator.list_profile_models_for_capability(pname, "voice_live") or []
            if lib_live:
                rt_live = GLOBAL_KEY_ROUTER.get_capability_routing(pname, "voice_live")
                if failed_tid and failed_mod:
                    GLOBAL_KEY_ROUTER.record_error(
                        failed_tid,
                        failed_mod,
                        RuntimeError(failed_rsn or "voice_live_ws_error"),
                        rt_live,
                        capability="voice_live",
                    )
                vl_cands = GLOBAL_KEY_ROUTER.select_capability_candidates(pname, "voice_live", lib_live)
                # Prefer genuine Gemini keys (AIza... or AQ....) first for Gemini Live WebSocket
                ordered_vl = sorted(
                    enumerate(vl_cands),
                    key=lambda pair: 0 if str(pair[1].get("api_key") or "").strip().startswith(("AIza", "AQ.")) else 1,
                )
                for idx_m, vc in ordered_vl:
                    lm = vc["model_entry"]
                    m_name = str(lm.get("model") or "").strip()
                    m_prov = str(lm.get("provider") or creds.get("provider") or "gemini_live").strip()
                    ak = str(vc.get("api_key") or "").strip().strip('"').strip("'")
                    if ak and GLOBAL_KEY_ROUTER._vault.is_encrypted(ak):
                        try:
                            ak = GLOBAL_KEY_ROUTER._vault.decrypt_secret(ak)
                        except Exception:
                            ak = ""
                    if not m_name or not ak or "••••" in ak:
                        continue
                    # Never overwrite an existing valid Gemini key (AIza.../AQ....) with a malformed/partial key
                    existing_ak = str(creds.get("api_key") or "").strip()
                    if m_prov in ("gemini_live", "gemini_native") and not ak.startswith(("AIza", "AQ.")) and existing_ak.startswith(("AIza", "AQ.")):
                        continue
                    creds["api_key"] = ak
                    creds["model"] = m_name
                    creds["provider"] = "gemini_live" if m_prov in ("gemini_live", "gemini_native") else m_prov
                    creds["key_name"] = str(vc.get("key_name") or "")
                    creds["key_hint"] = (ak[:6] + "..." + ak[-4:]) if len(ak) > 12 else "***"
                    creds["tracker_id"] = str(vc["tracker_id"])
                    creds["loop_count"] = len(ordered_vl)
                    creds["is_fallback"] = idx_m > 0
                    creds["from_library"] = True
                    GLOBAL_KEY_ROUTER.record_success(vc["tracker_id"], m_name, capability="voice_live", routing=rt_live)
                    break
            v_res = GLOBAL_KEY_ROUTER.resolve_voice_credentials(
                pname,
                default_provider=str(creds.get("provider") or "gemini_live"),
                default_model=str(creds.get("model") or ""),
                default_api_key=str(creds.get("api_key") or ""),
            ) if not creds.get("from_library") else {}
            if v_res.get("api_key"):
                creds["api_key"] = v_res["api_key"]
                if v_res.get("model"):
                    creds["model"] = v_res["model"]
                if v_res.get("provider"):
                    creds["provider"] = v_res["provider"]
                creds["key_name"] = v_res.get("key_name", "")
                creds["is_fallback"] = bool(v_res.get("is_fallback", False))
        self._send_json(creds)
        return True

    if path == "/api/rooms":
        members = body.get("members") if isinstance(body.get("members"), list) else [ctx.orchestrator.active_profile]
        room = ctx.orchestrator.room_manager.create_room(str(body.get("title") or "Group Room"), members=members)
        self._send_json({"ok": True, "room": room, "rooms": ctx.orchestrator.room_manager.list_rooms()})
        return True

    m_room_inv = re.match(r"^/api/rooms/([^/]+)/invite$", path)
    if m_room_inv:
        rid = urllib.parse.unquote(m_room_inv.group(1))
        room = ctx.orchestrator.room_manager.invite_member(rid, str(body.get("profile_id") or ""))
        self._send_json({"ok": True, "room": room, "rooms": ctx.orchestrator.room_manager.list_rooms()})
        return True

    m_room_kick = re.match(r"^/api/rooms/([^/]+)/kick$", path)
    if m_room_kick:
        rid = urllib.parse.unquote(m_room_kick.group(1))
        room = ctx.orchestrator.room_manager.kick_member(rid, str(body.get("profile_id") or ""))
        self._send_json({"ok": True, "room": room, "rooms": ctx.orchestrator.room_manager.list_rooms()})
        return True

    m_room_art = re.match(r"^/api/rooms/([^/]+)/artifacts$", path)
    if m_room_art:
        rid = urllib.parse.unquote(m_room_art.group(1))
        art = ctx.orchestrator.room_manager.add_artifact(
            rid,
            title=str(body.get("title") or "Presentation"),
            content=str(body.get("content") or ""),
            kind=str(body.get("kind") or "markdown"),
            sender=str(body.get("sender") or "user"),
        )
        self._send_json({"ok": True, "artifact": art, "room": ctx.orchestrator.room_manager.get_room(rid)})
        return True

    m_room_chat = re.match(r"^/api/rooms/([^/]+)/chat$", path)
    if m_room_chat:
        rid = urllib.parse.unquote(m_room_chat.group(1))
        msg_text = str(body.get("message") or "").strip()
        room = ctx.orchestrator.room_manager.get_room(rid)
        if not room:
            self._send_json({"error": "Group room not found"}, status=404)
            return True
        if not msg_text:
            self._send_json({"error": "Message is empty"}, status=400)
            return True
        ctx.orchestrator.room_manager.append_message(rid, "user", "user", msg_text)
        members = list(room.get("members") or [ctx.orchestrator.active_profile])
        mentioned = [m.lower() for m in re.findall(r"@([a-zA-Z0-9_-]+)", msg_text) if m.lower() in members]
        targets = list(dict.fromkeys(mentioned)) if mentioned else [members[0]]
        recent_hist = (room.get("messages") or [])[-12:]
        room_ctx = "\n".join(f"[{m.get('sender', 'user')}]: {m.get('content', '')}" for m in recent_hist)
        replies = []
        prev_prof = ctx.orchestrator.active_profile
        for tgt in targets:
            prompt_with_room = (
                f"[Shared Group Room: {room.get('title')} | Members: {', '.join('@'+x for x in members)} | You are @{tgt}]\n"
                f"Recent room transcript:\n{room_ctx}\n\nUser message: {msg_text}\n"
                f"ตอบในบทบาท @{tgt} ให้กระชับชัดเจน (และไม่ซ้ำกับเพื่อนร่วมห้อง)"
            )
            res_c = ctx.execute_chat(message=prompt_with_room, role=tgt)
            rep_txt = str(res_c.get("reply") or res_c.get("response") or "")
            ctx.orchestrator.room_manager.append_message(rid, "assistant", tgt, rep_txt)
            room_ctx += f"\n[@{tgt}]: {rep_txt}"
            replies.append({"sender": tgt, "reply": rep_txt})
        ctx.orchestrator.active_profile = prev_prof
        self._send_json({"ok": True, "replies": replies, "room": ctx.orchestrator.room_manager.get_room(rid)})
        return True

    if path == "/api/profiles":
        created = ctx.orchestrator.create_profile(
            name=str(body.get("name", "")),
            content=str(body.get("content", "")),
        )
        self._send_json({"ok": True, "profile": created, "profiles": ctx.orchestrator.list_profiles()})
        return True

    m_prof_act = re.match(r"^/api/profiles/([^/]+)/activate$", path)
    if m_prof_act:
        sess = ctx.orchestrator.switch_profile(unquote(m_prof_act.group(1)))
        self._send_json(
            {
                "ok": True,
                "active_profile": ctx.orchestrator.active_profile,
                "session": sess,
            }
        )
        return True


    return False
