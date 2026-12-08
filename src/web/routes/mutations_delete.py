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


def handle_delete(
    self: Any,
    ctx: Any,
    *,
    STATIC_DIR: Path,
    SERVER_VERSION: str,
    PROJECT_ROOT: Path,
) -> None:
    if self._maybe_reverse_proxy():
        return
    path, _, auth_ok = self._prepare_api_request()
    if not auth_ok:
        return
    try:
        m_del_kv = re.match(r"^/api/key-vault/keys/([^/]+)$", path)
        if m_del_kv:
            kid = unquote(m_del_kv.group(1))
            removed = GLOBAL_KEY_ROUTER.delete_key(kid)
            self._send_json({"ok": removed, "keys": GLOBAL_KEY_ROUTER.list_keys(masked=True)}, status=200 if removed else 404)
            return
        m_del_ckey = re.match(r"^/api/core/keys/([^/]+)$", path)
        if m_del_ckey:
            kid = unquote(m_del_ckey.group(1))
            revoked = ctx.core_api.revoke_key(kid)
            self._send_json({"ok": revoked, "revoked": revoked, "core_api": ctx.core_api.get_public_config()}, status=200 if revoked else 404)
            return
        m_del_rt = re.match(r"^/api/tunnel/routes/([^/]+)$", path)
        if m_del_rt:
            rname = unquote(m_del_rt.group(1))
            ctx.tunnel_manager.delete_route(rname)
            self._send_json({"ok": True, "status": ctx.tunnel_manager.get_status()})
            return

        m_del_ch = re.match(r"^/api/channels/([^/]+)$", path)
        if m_del_ch:
            cname = unquote(m_del_ch.group(1))
            ctx.bot_bridge.remove_channel(cname)
            if ctx.config_path and ctx.config_path.exists():
                cdata = yaml.safe_load(ctx.config_path.read_text(encoding="utf-8")) or {}
                if isinstance(cdata.get("channels"), dict) and cname in cdata["channels"]:
                    cdata["channels"].pop(cname, None)
                    ctx.config_path.write_text(yaml.safe_dump(cdata, sort_keys=False, allow_unicode=True), encoding="utf-8")
            self._send_json({"ok": True, "channels": ctx.bot_bridge.list_channels()})
            return

        m_steer = re.match(r"^/api/execution/steer/([^/]+)$", path)
        if m_steer:
            deleted = ctx.get_controller().delete_steer(m_steer.group(1))
            self._send_json({"deleted": deleted, "execution": ctx.get_controller().snapshot()})
            return

        m_prof_m_del = re.match(r"^/api/profiles/([^/]+)/models/(.+)$", path)
        if m_prof_m_del:
            pname = unquote(m_prof_m_del.group(1)).strip().lower()
            pid_m = unquote(m_prof_m_del.group(2)).strip()
            try:
                deleted = ctx.orchestrator.delete_profile_model_preset(pname, pid_m)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, status=400)
                return
            if deleted:
                ctx._notify_live_reload("config_reloaded")
            self._send_json({"deleted": deleted, "saved_models": ctx.orchestrator.list_profile_saved_models(pname)})
            return

        m_prof_cfg_del = re.match(r"^/api/profiles/([^/]+)/config$", path)
        if m_prof_cfg_del:
            pname = unquote(m_prof_cfg_del.group(1)).strip().lower()
            ctx.orchestrator.reset_profile_config(pname)
            ctx._notify_live_reload("config_reloaded")
            self._send_json({"ok": True, "message": f"Reset @{pname} settings back to Core defaults"})
            return

        m_cron_del = re.match(r"^/api/cron/([^/]+)/([^/]+)$", path)
        if m_cron_del:
            pid_c, jid_c = unquote(m_cron_del.group(1)), unquote(m_cron_del.group(2))
            ok_del = ctx.orchestrator.cron_manager.delete_job(pid_c, jid_c)
            self._send_json({"deleted": ok_del})
            return

        m_sess_art_del = re.match(r"^/api/sessions/([^/]+)/artifacts/([^/]+)$", path)
        if m_sess_art_del:
            sid = unquote(m_sess_art_del.group(1)).strip()
            aid = unquote(m_sess_art_del.group(2)).strip()
            arts = ctx.orchestrator.session_manager.remove_session_artifact(sid, aid)
            self._send_json({"ok": True, "session_artifacts": arts})
            return

        m_prof = re.match(r"^/api/profiles/([^/]+)$", path)
        if m_prof:
            msg = ctx.orchestrator.delete_profile(unquote(m_prof.group(1)))
            self._send_json({"message": msg, "profiles": ctx.orchestrator.list_profiles()})
            return

        m_sess = re.match(r"^/api/sessions/([^/]+)$", path)
        if m_sess:
            sid = unquote(m_sess.group(1))
            ctx.orchestrator.session_manager.delete_session(sid)
            active = ctx.orchestrator.session_manager.ensure_active_session()
            ctx.orchestrator.memory.l1_messages = list(active.get("l1_messages", []))
            self._send_json({"deleted": True, "active_session_id": active["id"]})
            return

        m_q = re.match(r"^/api/queue/([^/]+)$", path)
        if m_q:
            deleted = ctx.queue.delete_item(m_q.group(1))
            self._send_json({"deleted": deleted, "queue": ctx.queue.load()})
            return

        self._send_json({"error": "Not found"}, status=404)
    except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
        return
    except Exception as exc:
        self._send_json({"error": str(exc)}, status=400)
