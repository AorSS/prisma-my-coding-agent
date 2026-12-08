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
from src.web.schemas import FLOW_CONFIG_SCHEMA, TOKEN_CONFIG_SCHEMA, validate_payload
from src.web.openapi_spec import build_openapi_spec, render_docs_html




def handle_post_config_and_memory(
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
    if path == "/api/key-vault/keys":
        try:
            saved = GLOBAL_KEY_ROUTER.upsert_key(body or {})
            self._send_json({"ok": True, "key": saved, "keys": GLOBAL_KEY_ROUTER.list_keys(masked=True), "message": f"Saved API key '{saved['name']}'"})
        except ValueError as ve:
            self._send_json({"ok": False, "error": str(ve)}, status=400)
        return True

    if path == "/api/key-vault/routing":
        prof = str((body or {}).get("profile_id") or "__core__").strip() or "__core__"
        saved_r = GLOBAL_KEY_ROUTER.save_routing(prof, body or {})
        self._send_json({"ok": True, "profile_id": prof, "routing": saved_r, "message": "Saved key rotation & fallback settings"})
        return True

    if path == "/api/key-vault/reset-cooldown":
        kid = str((body or {}).get("key_id") or "").strip() or None
        n = GLOBAL_KEY_ROUTER.reset_cooldown(kid)
        self._send_json({"ok": True, "cleared": n, "stats": GLOBAL_KEY_ROUTER.get_stats(), "message": "Cooldowns reset"})
        return True

    if path == "/api/config/timezone":
        from src.config_loader import load_yaml_dict, save_yaml_dict, set_runtime_timezone
        tz_val = str((body or {}).get("timezone") or "").strip() or "Asia/Bangkok"
        set_runtime_timezone(tz_val)
        if hasattr(ctx.orchestrator, "config") and ctx.orchestrator.config is not None:
            ctx.orchestrator.config.timezone = tz_val
        if ctx.config_path and ctx.config_path.exists():
            raw_c = load_yaml_dict(ctx.config_path)
            raw_c["timezone"] = tz_val
            save_yaml_dict(ctx.config_path, raw_c)
        ctx._notify_live_reload("config_reloaded")
        self._send_json({"ok": True, "timezone": tz_val, "message": f"Timezone set to {tz_val}"})
        return True

    if path == "/api/key-vault/reset-stats":
        GLOBAL_KEY_ROUTER.reset_stats()
        self._send_json({"ok": True, "stats": GLOBAL_KEY_ROUTER.get_stats(), "message": "Usage stats cleared"})
        return True

    if path == "/api/map/refresh":
        rm = ctx.orchestrator.refresh_repo_map()
        self._send_json({"lines": len(rm.splitlines())})
        return True

    if path == "/api/compact" or path == "/api/memory/compact-now":
        did, usage = ctx.orchestrator.force_compact()
        sid_now = ctx.orchestrator.get_active_session_id()
        sdata_now = ctx.orchestrator.session_manager.load_session(sid_now, activate=False) or {}
        snap = ctx.orchestrator.memory.pyramid.get_inspector_snapshot(
            session_id=sid_now,
            l0_count=len(ctx.orchestrator.memory.l1_messages),
            raw_total=len(sdata_now.get("raw_messages") or sdata_now.get("l1_messages") or []),
            token_usage=usage,
        )
        self._send_json({"compacted": did, "token_usage": usage, "pyramid": snap})
        return True

    if path == "/api/memory/anchors":
        act = str(body.get("action") or "pin").strip().lower()
        sid_a = str(body.get("session_id") or "").strip() or ctx.orchestrator.get_active_session_id()
        if act == "unpin":
            anc_id = str(body.get("anchor_id") or "").strip()
            ok = ctx.orchestrator.memory.pyramid.unpin_anchor(anc_id)
            self._send_json({"ok": ok, "anchor_id": anc_id})
            return True
        title_a = str(body.get("title") or "").strip()
        content_a = str(body.get("content") or "").strip()
        if not content_a:
            self._send_json({"error": "Please enter anchor content"}, status=400)
            return True
        kws_raw = body.get("keywords") or []
        if isinstance(kws_raw, str):
            kws_list = [k.strip() for k in kws_raw.split(",") if k.strip()]
        else:
            kws_list = [str(k).strip() for k in kws_raw if str(k).strip()]
        always_on = bool(body.get("always_on", True))
        anc = ctx.orchestrator.memory.pyramid.pin_anchor(
            session_id=sid_a,
            profile_id=ctx.orchestrator.active_profile,
            title=title_a or content_a[:48],
            content=content_a,
            keywords=kws_list,
            always_on=always_on,
        )
        self._send_json({"ok": True, "anchor": anc})
        return True


    return False
