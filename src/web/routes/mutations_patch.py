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
from src.web.schemas import PayloadValidationError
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


def handle_patch(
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
        body = self._read_json()

        m_steer = re.match(r"^/api/execution/steer/([^/]+)$", path)
        if m_steer:
            item = ctx.get_controller().edit_steer(m_steer.group(1), str(body.get("text", "")))
            self._send_json({"ok": True, "item": item, "execution": ctx.get_controller().snapshot()})
            return

        m_cron_upd = re.match(r"^/api/cron/([^/]+)/([^/]+)$", path)
        if m_cron_upd:
            pid_c, jid_c = unquote(m_cron_upd.group(1)), unquote(m_cron_upd.group(2))
            upd = ctx.orchestrator.cron_manager.update_job(pid_c, jid_c, body)
            self._send_json({"ok": True, "job": upd})
            return

        m_prof_ren = re.match(r"^/api/profiles/([^/]+)$", path)
        if m_prof_ren:
            old_n = unquote(m_prof_ren.group(1))
            new_n = str(body.get("new_name", "")).strip()
            res_r = ctx.orchestrator.rename_profile(old_n, new_n)
            self._send_json({"ok": True, "renamed": res_r, "profiles": ctx.orchestrator.list_profiles()})
            return

        m_sess = re.match(r"^/api/sessions/([^/]+)$", path)
        if m_sess:
            sid = unquote(m_sess.group(1))
            if body.get("toggle_pin"):
                sess = ctx.orchestrator.session_manager.toggle_pin(sid)
            elif body.get("title"):
                sess = ctx.orchestrator.session_manager.rename_session(sid, str(body["title"]))
            else:
                raise ValueError("Provide 'title' or 'toggle_pin: true'.")
            self._send_json({"ok": True, "session": sess})
            return

        m_q = re.match(r"^/api/queue/([^/]+)$", path)
        if m_q:
            item = ctx.queue.edit_item(m_q.group(1), new_text=str(body.get("text", "")), new_role=body.get("role"))
            self._send_json({"item": item, "queue": ctx.queue.load()})
            return

        self._send_json({"error": "Not found"}, status=404)
    except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
        return
    except PayloadValidationError:
        raise
    except Exception as exc:
        self._send_json({"error": str(exc)}, status=400)


