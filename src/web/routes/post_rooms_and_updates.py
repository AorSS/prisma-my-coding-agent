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




def handle_post_rooms_and_updates(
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
    if path == "/api/system/gc":
        gc_res = ctx.orchestrator.cleanup_memory(force_compact=bool(body.get("compact", False)))
        self._send_json(gc_res)
        return True

    if path == "/api/system/auto-update/config":
        st_cu = ctx.cloud_updater.update_config(body or {})
        self._send_json(st_cu)
        return True

    if path == "/api/system/auto-update/check":
        st_cu = ctx.cloud_updater.check_now()
        self._send_json(st_cu)
        return True

    if path == "/api/system/auto-update/apply":
        auto_rst = bool(body.get("auto_restart", True)) if isinstance(body, dict) else True
        res_cu = ctx.cloud_updater.apply_cloud_update(auto_restart=auto_rst)
        if res_cu.get("updated_count", 0) > 0 or res_cu.get("deleted_count", 0) > 0:
            ctx._notify_live_reload("ui_reloaded", bump_ui=True)
        self._send_json(res_cu)
        return True

    if path == "/api/system/update":
        from src.updater import apply_safe_update
        upd_res = apply_safe_update(
            project_root=PROJECT_ROOT,
            source_path=body.get("source_path") or None,
            zip_base64=body.get("zip_base64") or None,
            dry_run=bool(body.get("dry_run", False)),
        )
        if not upd_res.get("dry_run") and (upd_res.get("updated_count", 0) > 0 or upd_res.get("deleted_count", 0) > 0):
            ctx._notify_live_reload("ui_reloaded", bump_ui=True)
        self._send_json(upd_res)
        return True

    if path == "/api/queue":
        item = ctx.queue.add_item(
            text=str(body.get("text", "")),
            role=str(body.get("role") or ctx.orchestrator.active_profile),
            attachments=body.get("attachments") or [],
        )
        self._send_json({"item": item, "queue": ctx.queue.load()})
        return True

    if path == "/api/queue/run":
        if body.get("background"):
            job = ctx.start_background_job("prompt_queue", ctx.run_prompt_queue)
            self._send_json({"background": True, "job": job})
            return True
        results = ctx.run_prompt_queue()
        self._send_json({"results": results, "queue": ctx.queue.load()})
        return True

    if path == "/api/queue/pause":
        self._send_json(ctx.queue.set_paused(bool(body.get("paused", True))))
        return True

    m_move = re.match(r"^/api/queue/([^/]+)/move$", path)
    if m_move:
        self._send_json({"items": ctx.queue.move_item(m_move.group(1), str(body.get("direction", "up")))})
        return True

    if path == "/api/sessions":
        sess = ctx.orchestrator.new_session(
            title=str(body.get("title") or "New Session"),
            profile_id=str(body.get("profile_id") or ctx.orchestrator.active_profile),
            channel=str(body.get("channel") or "web"),
        )
        self._send_json({"session": sess})
        return True

    m_resume = re.match(r"^/api/sessions/([^/]+)/resume$", path)
    if m_resume:
        self._send_json({"session": ctx.orchestrator.resume_session(unquote(m_resume.group(1)))})
        return True

    if path == "/api/voice/evolve":
        v_prof = str((body or {}).get("profile_id") or ctx.orchestrator.active_profile or "prisma").strip().lower()
        v_sid = str((body or {}).get("session_id") or ctx.orchestrator.get_active_session_id()).strip()
        v_turns = (body or {}).get("turns") if isinstance((body or {}).get("turns"), list) else None
        def _run_v_evo():
            try:
                ctx.orchestrator.evolve_from_voice_turns(v_prof, v_sid, v_turns)
            except Exception:
                pass
        threading.Thread(target=_run_v_evo, daemon=True).start()
        if hasattr(ctx, "schedule_background_compaction"):
            ctx.schedule_background_compaction(v_sid, v_prof)
        self._send_json({"ok": True, "scheduled": True})
        return True

    m_sess_art = re.match(r"^/api/sessions/([^/]+)/artifacts$", path)
    if m_sess_art:
        sid = unquote(m_sess_art.group(1)).strip() or ctx.orchestrator.get_active_session_id()
        art = ctx.orchestrator.session_manager.add_session_artifact(
            sid,
            title=str((body or {}).get("title") or "Presentation"),
            content=str((body or {}).get("content") or ""),
            kind=str((body or {}).get("kind") or "html"),
            sender=str((body or {}).get("sender") or ctx.orchestrator.active_profile or "prisma"),
        )
        ctx._notify_live_reload("state_updated")
        self._send_json({"ok": True, "artifact": art, "session_artifacts": ctx.orchestrator.session_manager.list_session_artifacts(sid)})
        return True

    m_voice_turn = re.match(r"^/api/sessions/([^/]+)/voice-turn$", path)
    if m_voice_turn:
        from src.memory.voice_transcriber import (
            looks_like_garbled_asr,
            resolve_voice_transcriber_config,
            transcribe_wav_base64_with_gemini,
        )
        sid = unquote(m_voice_turn.group(1)).strip() or ctx.orchestrator.get_active_session_id()
        u_txt = re.sub(r"[\u0600-\u06FF\u0900-\u097F\u0980-\u0D7F]+", "", str(body.get("user_text") or "")).strip()
        a_txt = str(body.get("assistant_text") or "").strip()
        p_id = str(body.get("profile_id") or ctx.orchestrator.active_profile or "prisma").strip().lower()
        wav_b64 = str(body.get("user_audio_wav_b64") or "").strip()
        shadow_mode = str(body.get("shadow_asr_mode") or "always").strip().lower()
        if not u_txt and not a_txt and not wav_b64:
            self._send_json({"ok": True, "session_id": sid, "saved": 0})
            return True

        _vcfg = ctx.orchestrator.get_profile_voice_config(p_id, mask_key=False) if hasattr(ctx.orchestrator, "get_profile_voice_config") else {}
        if not str(body.get("shadow_asr_mode") or "").strip():
            shadow_mode = str(_vcfg.get("asr_mode") or "always").strip().lower()
        req_shadow_model = str(body.get("shadow_asr_model") or _vcfg.get("asr_model") or "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"
        req_shadow_ep = str(body.get("shadow_asr_endpoint") or _vcfg.get("asr_endpoint") or "google_direct").strip() or "google_direct"
        api_key_s, lang_s, voice_model_s = resolve_voice_transcriber_config(ctx.orchestrator, p_id) if wav_b64 else ("", "en-US", "gemini-3.8-live")
        if str(_vcfg.get("asr_api_key") or "").strip():
            api_key_s = str(_vcfg.get("asr_api_key") or "").strip()

        # Resolve main profile config when user chooses follow_main (read from AppConfig.models & provider)
        _p_cfg = ctx.orchestrator.get_profile_config(p_id) if hasattr(ctx.orchestrator, "get_profile_config") else getattr(ctx.orchestrator, "config", None)
        _p_rm = _p_cfg.models.for_role(p_id) if (_p_cfg is not None and hasattr(_p_cfg, "models")) else None
        _p_prov = _p_cfg.get_provider(_p_rm.provider) if (_p_cfg is not None and _p_rm is not None and hasattr(_p_cfg, "get_provider")) else None

        eff_model_s = req_shadow_model
        if req_shadow_model == "follow_main":
            _main_mod = str(getattr(_p_rm, "model", "") or getattr(_p_cfg, "model", "") or "").strip()
            eff_model_s = _main_mod or "gemini-3.5-flash-lite"
        elif req_shadow_model == "follow_voice":
            eff_model_s = voice_model_s or "gemini-3.8-live"

        eff_ep_url = ""
        eff_ep_label = "google_direct"
        eff_key_s = api_key_s
        if req_shadow_ep == "follow_main" and _p_cfg is not None:
            _mb = str(getattr(_p_prov, "base_url", "") or getattr(_p_cfg, "base_url", "") or "").strip()
            _mk = str(
                (_p_prov.resolved_api_key() if (_p_prov is not None and hasattr(_p_prov, "resolved_api_key")) else getattr(_p_prov, "api_key", ""))
                or getattr(_p_cfg, "api_key", "")
                or ""
            ).strip()
            if _mb:
                eff_ep_url = _mb
                eff_ep_label = _mb
            if _mk:
                eff_key_s = _mk
        elif req_shadow_ep not in ("google_direct", ""):
            eff_ep_url = req_shadow_ep
            eff_ep_label = req_shadow_ep
            if "generativelanguage.googleapis.com" not in req_shadow_ep.lower() and _p_cfg is not None:
                _mk = str(
                    (_p_prov.resolved_api_key() if (_p_prov is not None and hasattr(_p_prov, "resolved_api_key")) else getattr(_p_prov, "api_key", ""))
                    or getattr(_p_cfg, "api_key", "")
                    or ""
                ).strip()
                if _mk:
                    eff_key_s = _mk

        _has_lib_asr = bool(ctx.orchestrator.list_profile_models_for_capability(p_id, "asr")) if hasattr(ctx.orchestrator, "list_profile_models_for_capability") else False
        eff_is_live = (req_shadow_model == "follow_voice") or ("live" in eff_model_s.lower() and not eff_ep_url)
        eff_is_google = (not eff_ep_url) or ("generativelanguage.googleapis.com" in eff_ep_url.lower())
        want_shadow = bool(
            wav_b64
            and (eff_key_s or not eff_is_google or _has_lib_asr)
            and shadow_mode != "off"
            and (shadow_mode == "always" or looks_like_garbled_asr(u_txt, lang_s))
        )
        turn_id = f"vt_{int(time.time() * 1000)}_{secrets.token_hex(3)}" if want_shadow else ""
        placeholder_txt = "Transcribing audio..."
        init_u_txt = u_txt if u_txt else (placeholder_txt if want_shadow else "")

        saved_cnt = 0
        asr_context_hint = ""
        with ctx._get_session_lock(sid):
            sdata = ctx.orchestrator.session_manager.load_session(sid, activate=False) or {}
            # Never feed assistant_text or session title into Shadow ASR prompt (prevents assistant-side echo into user bubble)
            asr_context_hint = ""
            l1_m = list(sdata.get("l1_messages") or [])
            raw_m = list(sdata.get("raw_messages") or l1_m)
            now_iso = time.strftime("%Y-%m-%dT%H:%M:%S")
            if init_u_txt:
                um: dict[str, Any] = {"role": "user", "content": init_u_txt, "channel": "voice", "ts": now_iso}
                if turn_id:
                    um["voice_turn_id"] = turn_id
                l1_m.append(um)
                raw_m.append(um)
                saved_cnt += 1
            if a_txt:
                am = {"role": "assistant", "content": a_txt, "channel": "voice", "ts": now_iso}
                l1_m.append(am)
                raw_m.append(am)
                saved_cnt += 1
            ctx.orchestrator.session_manager.save_session(
                l1_messages=l1_m,
                raw_messages=raw_m,
                profile_id=p_id,
                channel="web",
                session_id=sid,
            )
            if ctx.orchestrator.get_active_session_id() == sid:
                ctx.orchestrator.memory.l1_messages = list(l1_m)
                ctx.orchestrator.memory.raw_messages = list(raw_m)
        if hasattr(ctx, "bg_compactor") and ctx.bg_compactor is not None:
            ctx.bg_compactor.invalidate_cache(sid)

        if want_shadow:
            def _run_shadow_asr() -> None:
                clean_txt = ""
                asr_diags: list[str] = []
                used_label = f"{eff_model_s} @ {eff_ep_label}"
                try:
                    _lib_asr = ctx.orchestrator.list_profile_models_for_capability(p_id, "asr") if hasattr(ctx.orchestrator, "list_profile_models_for_capability") else []
                    if _lib_asr:
                        from src.core.key_router import GLOBAL_KEY_ROUTER as _g_kr
                        kr = getattr(ctx.orchestrator, "key_router", None) or _g_kr
                        kr_rt = kr.get_capability_routing(p_id, "asr")
                        asr_cands = kr.select_capability_candidates(p_id, "asr", _lib_asr)
                        for ac in asr_cands:
                            cand = ac["model_entry"]
                            c_mod = str(cand.get("model") or "").strip()
                            c_url = str(cand.get("base_url") or "").strip()
                            ak = str(ac.get("api_key") or eff_key_s).strip()
                            tid = str(ac["tracker_id"])
                            if not c_mod or not ak:
                                continue
                            used_label = f"{c_mod} @ {c_url or 'google_direct'}"
                            out_try = transcribe_wav_base64_with_gemini(
                                wav_b64,
                                api_key=ak,
                                lang=lang_s,
                                models=(c_mod,),
                                context_hint=asr_context_hint,
                                voice_model=c_mod,
                                diag_cb=asr_diags.append,
                                live_only=("live" in c_mod.lower() and not c_url),
                                endpoint_url=c_url,
                            )
                            if out_try:
                                clean_txt = out_try
                                kr.record_success(tid, c_mod, capability="asr", routing=kr_rt)
                                break
                            if asr_diags and any(x in asr_diags[-1] for x in ("429", "401", "403", "500", "503")):
                                kr.record_error(tid, c_mod, RuntimeError(asr_diags[-1]), kr_rt, capability="asr")
                    if not clean_txt and not _lib_asr and req_shadow_model != "from_library":
                        clean_txt = transcribe_wav_base64_with_gemini(
                            wav_b64,
                            api_key=eff_key_s,
                            lang=lang_s,
                            models=(eff_model_s,),
                            context_hint=asr_context_hint,
                            voice_model=eff_model_s,
                            diag_cb=asr_diags.append,
                            live_only=eff_is_live,
                            endpoint_url=eff_ep_url,
                        )
                except Exception as exc:
                    asr_diags.append(f"exc: {exc}")
                    import logging
                    logging.getLogger(__name__).warning("Shadow ASR thread error: %s", exc)
                if hasattr(ctx.orchestrator, "structured_logs"):
                    try:
                        summary = " | ".join(asr_diags[-4:]) or ("ok" if clean_txt else "empty")
                        ctx.orchestrator.structured_logs.log_audit(
                            "voice_asr",
                            p_id,
                            f"Shadow ASR ({used_label}) -> {'OK: ' + clean_txt[:80] if clean_txt else 'FAILED'} [{summary[:220]}]",
                        )
                    except Exception:
                        pass
                try:
                    with ctx._get_session_lock(sid):
                        cur = ctx.orchestrator.session_manager.load_session(sid, activate=False) or {}
                        cur_l1 = list(cur.get("l1_messages") or [])
                        cur_raw = list(cur.get("raw_messages") or cur_l1)
                        changed = False
                        removed_placeholder = False
                        for lst in (cur_l1, cur_raw):
                            for i in range(len(lst) - 1, -1, -1):
                                if isinstance(lst[i], dict) and lst[i].get("voice_turn_id") == turn_id:
                                    if clean_txt and a_txt and (clean_txt.strip() == a_txt.strip() or (len(a_txt.strip()) >= 20 and a_txt.strip()[:40] in clean_txt)):
                                        clean_txt = ""
                                    if clean_txt:
                                        lst[i] = {**lst[i], "content": clean_txt}
                                        lst[i].pop("voice_turn_id", None)
                                        changed = True
                                    elif lst[i].get("content") == placeholder_txt:
                                        lst.pop(i)
                                        changed = True
                                        removed_placeholder = True
                                    else:
                                        lst[i] = dict(lst[i])
                                        lst[i].pop("voice_turn_id", None)
                                        changed = True
                                    break
                        if changed:
                            ctx.orchestrator.session_manager.save_session(
                                l1_messages=cur_l1,
                                raw_messages=cur_raw,
                                profile_id=p_id,
                                channel="web",
                                session_id=sid,
                                allow_empty=removed_placeholder,
                            )
                            if ctx.orchestrator.get_active_session_id() == sid:
                                ctx.orchestrator.memory.l1_messages = list(cur_l1)
                                ctx.orchestrator.memory.raw_messages = list(cur_raw)
                except Exception as exc:
                    import logging
                    logging.getLogger(__name__).warning("Shadow ASR session sync error: %s", exc)
                finally:
                    try:
                        if hasattr(ctx, "bg_compactor") and ctx.bg_compactor is not None:
                            ctx.bg_compactor.invalidate_cache(sid)
                        if hasattr(ctx, "schedule_background_compaction"):
                            ctx.schedule_background_compaction(sid, p_id)
                        ctx._schedule_session_summary(sid)
                    except Exception as exc:
                        import logging
                        logging.getLogger(__name__).debug("Shadow ASR post-sync hook warning: %s", exc)
                    ctx._notify_live_reload("voice_synced")

            threading.Thread(target=_run_shadow_asr, name=f"VoiceASR-{sid[-4:]}", daemon=True).start()
            compaction_queued = True
        else:
            compaction_queued = bool(ctx.schedule_background_compaction(sid, p_id)) if hasattr(ctx, "schedule_background_compaction") else False
            ctx._schedule_session_summary(sid)
        ctx._notify_live_reload("voice_synced")
        self._send_json({
            "ok": True,
            "session_id": sid,
            "saved": saved_cnt,
            "compaction_queued": compaction_queued,
            "shadow_asr_queued": want_shadow,
        })
        return True

    if path == "/api/skills":
        prof_t = str(body.get("profile_id") or ctx.orchestrator.active_profile).strip().lower()
        sm_t = ctx.orchestrator.get_profile_skill_manager(prof_t)
        msg = sm_t.create_skill(
            name=str(body.get("name", "")),
            description=str(body.get("description", "")),
            instructions=str(body.get("instructions", "")),
        )
        self._send_json({"message": msg})
        return True

    m_toggle = re.match(r"^/api/skills/([^/]+)/toggle$", path)
    if m_toggle:
        prof_t = str(body.get("profile_id") or ctx.orchestrator.active_profile).strip().lower()
        sm_t = ctx.orchestrator.get_profile_skill_manager(prof_t)
        self._send_json({"message": sm_t.set_enabled(m_toggle.group(1), bool(body.get("enabled", True)))})
        return True

    m_use = re.match(r"^/api/skills/([^/]+)/use$", path)
    if m_use:
        self._send_json({"message": ctx.orchestrator.use_skill(m_use.group(1))})
        return True

    if path == "/api/mcp":
        cfg = MCPServerConfig(
            name=str(body.get("name", "")).strip(),
            transport=str(body.get("transport", "http")).lower(),
            enabled=bool(body.get("enabled", True)),
            url=str(body.get("url", "")),
            command=str(body.get("command", "")),
            args=list(body.get("args") or []),
        )
        if not cfg.name:
            raise ValueError("MCP server name is required.")
        ctx.mcp_manager.add_server(cfg)
        self._send_json({"ok": True, "servers": ctx.mcp_manager.list_servers()})
        return True

    m_mcp_tog = re.match(r"^/api/mcp/([^/]+)/toggle$", path)
    if m_mcp_tog:
        msg = ctx.mcp_manager.set_enabled(m_mcp_tog.group(1), bool(body.get("enabled", True)))
        self._send_json({"message": msg, "servers": ctx.mcp_manager.list_servers()})
        return True

    m_tg_cmd = re.match(r"^/api/channels/([^/]+)/register-commands$", path)
    if m_tg_cmd:
        ok, msg = ctx.bot_bridge.register_telegram_commands(unquote(m_tg_cmd.group(1)))
        self._send_json({"ok": ok, "message": msg}, status=200 if ok else 400)
        return True

    m_tg_wh = re.match(r"^/api/channels/([^/]+)/set-webhook$", path)
    if m_tg_wh:
        cname = unquote(m_tg_wh.group(1))
        ok, msg, wh_url = ctx.bot_bridge.set_telegram_webhook(cname, str(body.get("public_base_url", "")))
        if ok:
            ucfg = ctx.bot_bridge.channels.get(cname)
            if ucfg:
                ctx.persist_yaml_section("channels", cname, {
                    "type": ucfg.type, "enabled": ucfg.enabled, "bot_token": ucfg.bot_token,
                    "bot_token_env": ucfg.bot_token_env, "channel_secret": ucfg.channel_secret,
                    "verify_token": ucfg.verify_token, "default_role": ucfg.default_role,
                    "mode": ucfg.mode, "public_base_url": ucfg.public_base_url,
                })
        self._send_json({"ok": ok, "message": msg, "webhook_url": wh_url, "channels": ctx.bot_bridge.list_channels()}, status=200 if ok else 400)
        return True


    return False
