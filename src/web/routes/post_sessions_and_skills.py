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




def handle_post_sessions_and_skills(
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
    m_tg_poll = re.match(r"^/api/channels/([^/]+)/toggle-polling$", path)
    if m_tg_poll:
        cname = unquote(m_tg_poll.group(1))
        enable_poll = bool(body.get("enabled", True))
        if enable_poll:
            ucfg = ctx.bot_bridge.channels.get(cname)
            if ucfg:
                ucfg.mode = "polling"
            ok, msg = ctx.bot_bridge.start_telegram_polling(cname)
        else:
            ctx.bot_bridge.stop_telegram_polling(cname)
            ok, msg = True, f"Stopped Long Polling for '{cname}'"
        self._send_json({"ok": ok, "message": msg, "channels": ctx.bot_bridge.list_channels()}, status=200 if ok else 400)
        return True

    m_tg_diag = re.match(r"^/api/channels/([^/]+)/diagnose$", path)
    if m_tg_diag:
        cname = unquote(m_tg_diag.group(1))
        report = ctx.bot_bridge.diagnose_telegram(cname)
        self._send_json({"ok": bool(report.get("ok")), "report": report, "channels": ctx.bot_bridge.list_channels()}, status=200)
        return True

    if path == "/api/autostart/os":
        svc = str(body.get("service", "")).strip()
        en = bool(body.get("enabled", True))
        ok, msg, os_st = ctx.autostart.set_os_autostart(svc, en)
        self._send_json({"ok": ok, "message": msg, "os_autostart": os_st, "status": ctx.autostart.get_full_status()}, status=200 if ok else 400)
        return True

    if path == "/api/tunnel/start":
        pre_upd: dict[str, Any] = {}
        for _k in ("mode", "provider", "public_base_url", "cloudflared_token", "token", "ngrok_domain", "ngrok_authtoken"):
            if _k in body and body.get(_k) is not None and str(body.get(_k)).strip():
                pre_upd[_k] = body.get(_k)
        if pre_upd:
            ctx.tunnel_manager.update_config(pre_upd)
        port_arg = body.get("target_port")
        repl = bool(body.get("replace_existing", False))
        ok, msg, pub_url = ctx.tunnel_manager.start_tunnel(
            target_port=int(port_arg) if port_arg else None,
            replace_existing=repl,
        )
        bound_count = 0
        if ok and pub_url and ctx.autostart.get_flag("auto_bind_webhooks"):
            for cname, ccfg in list(ctx.bot_bridge.channels.items()):
                if ccfg.type == "telegram" and ccfg.enabled:
                    ok_w, _, _ = ctx.bot_bridge.set_telegram_webhook(cname, pub_url)
                    if ok_w:
                        bound_count += 1
        if bound_count:
            msg += f" (auto-bound Webhook for {bound_count} bot(s))"
        self._send_json({"ok": ok, "message": msg, "public_url": pub_url, "bound_webhooks": bound_count, "status": ctx.tunnel_manager.get_status()}, status=200 if ok else 400)
        return True

    if path == "/api/tunnel/stop":
        ok, msg = ctx.tunnel_manager.stop_tunnel()
        self._send_json({"ok": ok, "message": msg, "status": ctx.tunnel_manager.get_status()})
        return True

    if path == "/api/tunnel/restart":
        ctx.tunnel_manager.stop_tunnel()
        ok, msg, pub_url = ctx.tunnel_manager.start_tunnel()
        self._send_json({"ok": ok, "message": msg, "public_url": pub_url, "status": ctx.tunnel_manager.get_status()}, status=200 if ok else 400)
        return True

    if path == "/api/stage/3d/export":
        sid = str(body.get("session_id") or ctx.orchestrator.get_active_session_id())
        scene = body.get("model3d") if isinstance(body.get("model3d"), dict) else get_session_model3d(ctx.orchestrator, sid)
        safe_title = re.sub(r"[^a-zA-Z0-9_-]+", "_", str(scene.get("title") or "prisma_3d_scene")).strip("_") or "prisma_3d_scene"
        out_dir = ctx.workspace_root / "workspace_3d_scenes"
        out_dir.mkdir(parents=True, exist_ok=True)
        out_file = out_dir / f"{safe_title}_{sid[-6:]}.json"
        out_file.write_text(json.dumps(scene, ensure_ascii=False, indent=2), encoding="utf-8")
        self._send_json({"ok": True, "saved_path": str(out_file.relative_to(ctx.workspace_root).as_posix()), "scene": scene})
        return True

    if path == "/api/stage/3d/import":
        sid = str(body.get("session_id") or ctx.orchestrator.get_active_session_id())
        scene = body.get("scene") if isinstance(body.get("scene"), dict) else body
        if not isinstance(scene, dict):
            self._send_json({"ok": False, "error": "Invalid 3D scene JSON"}, status=400)
            return True
        saved_m = save_session_model3d(ctx.orchestrator, dict(scene), sid)
        st_ref = getattr(ctx.orchestrator, "stage_state", {})
        if isinstance(st_ref, dict):
            st_ref["open"] = True
            st_ref["mode"] = "model3d"
            st_ref["version"] = int(st_ref.get("version", 0)) + 1
        ctx._notify_live_reload("stage_updated")
        self._send_json({"ok": True, "scene": saved_m, "stage": get_stage_snapshot_for_session(ctx.orchestrator, sid)})
        return True

    if path == "/api/server/restart":
        ctx.schedule_server_restart(0.9)
        self._send_json({"ok": True, "message": "Restarting Prisma Server in 1 second — page will reload automatically"})
        return True

    m_tg_rst = re.match(r"^/api/channels/([^/]+)/restart$", path)
    if m_tg_rst:
        cname = unquote(m_tg_rst.group(1))
        ctx.bot_bridge.stop_telegram_polling(cname)
        ucfg = ctx.bot_bridge.channels.get(cname)
        if ucfg:
            ucfg.enabled = True
            ucfg.mode = "polling"
        ok, msg = ctx.bot_bridge.start_telegram_polling(cname)
        self._send_json({"ok": ok, "message": msg, "channels": ctx.bot_bridge.list_channels()}, status=200 if ok else 400)
        return True

    if path == "/api/tunnel/routes":
        ok, msg, _ = ctx.tunnel_manager.upsert_route(
            name=str(body.get("name", "")),
            target_url=str(body.get("target_url", "")),
            path_prefix=str(body.get("path_prefix", "")),
            strip_prefix=bool(body.get("strip_prefix", True)),
            enabled=bool(body.get("enabled", True)),
            description=str(body.get("description", "")),
        )
        self._send_json({"ok": ok, "message": msg, "status": ctx.tunnel_manager.get_status()}, status=200 if ok else 400)
        return True

    if path == "/api/tunnel/test-route":
        rname = str(body.get("name", "")).strip()
        res = ctx.tunnel_manager.test_route(rname)
        self._send_json(res, status=200 if res.get("ok") else 400)
        return True

    if path == "/api/tunnel/bind-webhooks":
        base = str(body.get("public_base_url") or ctx.tunnel_manager.active_public_url()).strip().rstrip("/")
        if not base.startswith("https://"):
            self._send_json({"ok": False, "error": "No HTTPS Public URL available — start a Tunnel or enter an https:// domain first"}, status=400)
            return True
        results = []
        for cname, ccfg in list(ctx.bot_bridge.channels.items()):
            if ccfg.type == "telegram" and ccfg.enabled:
                ok_w, msg_w, wh_u = ctx.bot_bridge.set_telegram_webhook(cname, base)
                if ok_w:
                    ctx.persist_yaml_section("channels", cname, {
                        "type": ccfg.type, "enabled": ccfg.enabled, "bot_token": ccfg.bot_token,
                        "bot_token_env": ccfg.bot_token_env, "channel_secret": ccfg.channel_secret,
                        "verify_token": ccfg.verify_token, "default_role": ccfg.default_role,
                        "mode": ccfg.mode, "public_base_url": ccfg.public_base_url,
                    })
                results.append({"channel": cname, "ok": ok_w, "message": msg_w, "webhook_url": wh_u})
        self._send_json({"ok": True, "public_base_url": base, "results": results, "channels": ctx.bot_bridge.list_channels()})
        return True

    if path == "/api/mcp/sync":
        self._send_json(ctx.mcp_manager.sync_tools_into_registry(ctx.orchestrator.registry))
        return True

    # Multi-Bot Webhooks
    m_tg = re.match(r"^/api/webhooks/telegram(?:/([^/]+))?$", path)
    if m_tg:
        bot_name = m_tg.group(1) or "telegram"
        res = ctx.bot_bridge.handle_telegram_webhook(
            body, bot_name=bot_name, send_reply=bool(body.get("_send_reply", True))
        )
        self._send_json(res, status=200 if res.get("ok") else 400)
        return True

    m_ln = re.match(r"^/api/webhooks/line(?:/([^/]+))?$", path)
    if m_ln:
        bot_name = m_ln.group(1) or "line"
        sig = self.headers.get("X-Line-Signature", "")
        res = ctx.bot_bridge.handle_line_webhook(
            body, bot_name=bot_name, raw_body=raw_bytes, signature=sig, send_reply=bool(body.get("_send_reply", True))
        )
        self._send_json(res, status=200 if res.get("ok") else 400)
        return True

    m_fb = re.match(r"^/api/webhooks/facebook(?:/([^/]+))?$", path)
    if m_fb:
        bot_name = m_fb.group(1) or "facebook"
        res = ctx.bot_bridge.handle_facebook_webhook(
            body, bot_name=bot_name, send_reply=bool(body.get("_send_reply", True))
        )
        self._send_json(res, status=200 if res.get("ok") else 400)
        return True

    m_custom_wh = re.match(r"^/api/webhooks/custom/([^/]+)$", path)
    if m_custom_wh:
        auth = self.headers.get("Authorization", "")
        res = ctx.bot_bridge.handle_custom_webhook(m_custom_wh.group(1), body, auth_header=auth)
        self._send_json(res, status=200 if res.get("ok") else 401)
        return True

    if path == "/api/tts":
        import urllib.parse as _up
        import urllib.request as _ur
        text = str(body.get("text") or "").strip()
        lang = str(body.get("lang") or "en").strip().split("-")[0].lower() or "en"
        voice_hint = str(body.get("voice") or "").strip()
        prefer_ai_voice = bool(body.get("prefer_ai_voice", False))
        if not text:
            self._send_json({"error": "Empty text"}, status=400)
            return True
        # v266: Optional neural AI voice via edge_tts when installed in venv
        if prefer_ai_voice or voice_hint:
            try:
                import asyncio as _asyncio
                import edge_tts as _edge_tts  # type: ignore
                male_voices = {"puck", "fenrir", "charon", "orus", "enceladus", "niwat"}
                if voice_hint and "neural" in voice_hint.lower():
                    edge_voice = voice_hint
                elif lang == "th":
                    edge_voice = "th-TH-NiwatNeural" if voice_hint.lower() in male_voices else "th-TH-PremwadeeNeural"
                else:
                    edge_voice = "en-US-GuyNeural" if voice_hint.lower() in male_voices else "en-US-JennyNeural"
                async def _synth_edge() -> bytes:
                    comm = _edge_tts.Communicate(text[:4000], edge_voice)
                    buf = bytearray()
                    async for chunk in comm.stream():
                        if chunk.get("type") == "audio":
                            buf.extend(chunk.get("data") or b"")
                    return bytes(buf)
                neural_bytes = _asyncio.run(_synth_edge())
                if len(neural_bytes) > 128:
                    self.send_response(HTTPStatus.OK)
                    self.send_header("Content-Type", "audio/mpeg")
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Content-Length", str(len(neural_bytes)))
                    self.end_headers()
                    self.wfile.write(neural_bytes)
                    return True
            except Exception as _edge_err:
                import logging as _lg; _lg.getLogger(__name__).debug("edge_tts unavailable or failed, falling back to Google TTS: %s", _edge_err)
        # Split into <=160 char chunks cleanly (including continuous Thai without spaces)
        chunks: list[str] = []
        cur = ""
        for raw_part in re.split(r"([\.\!\?\n]+|\s+)", text[:4000]):
            sub_parts = [raw_part[i:i + 150] for i in range(0, len(raw_part), 150)] if len(raw_part) > 150 else [raw_part]
            for part in sub_parts:
                if len(cur) + len(part) > 160 and cur.strip():
                    chunks.append(cur.strip())
                    cur = part
                else:
                    cur += part
        if cur.strip():
            chunks.append(cur.strip())
        audio_buf = bytearray()
        try:
            for ch in chunks[:28]:
                q = _up.quote(ch)
                url = f"https://translate.googleapis.com/translate_tts?ie=UTF-8&client=tw-ob&tl={lang}&q={q}"
                req_tts = _ur.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with _ur.urlopen(req_tts, timeout=12) as resp_tts:
                    audio_buf.extend(resp_tts.read())
        except Exception as _tts_err:
            if not audio_buf:
                self._send_json({"error": f"TTS unavailable: {_tts_err}"}, status=502)
                return True
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "audio/mpeg")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(audio_buf)))
        self.end_headers()
        self.wfile.write(bytes(audio_buf))
        return True


    return False
