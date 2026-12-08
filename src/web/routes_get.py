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
from src.web.template_engine import render_html_template
from src.web.routes.static_assets import handle_static_get
from src.web.routes.streams_api import handle_streams_get
from src.web.routes.workspace_data_api import handle_workspace_data_get
from src.web.routes.workspace_map_api import handle_workspace_map_get


def handle_get(
    self: Any,
    ctx: Any,
    *,
    STATIC_DIR: Path,
    SERVER_VERSION: str,
    PROJECT_ROOT: Path,
) -> None:
    if self._maybe_reverse_proxy():
        return
    path, qs, auth_ok = self._prepare_api_request()
    if not auth_ok:
        return

    if path == "/metrics":
        from src.ops.metrics import GLOBAL_METRICS
        prom_bytes = GLOBAL_METRICS.render_prometheus(SERVER_VERSION).encode("utf-8")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
        apply_standard_security_headers(self.send_header)
        self.send_header("Content-Length", str(len(prom_bytes)))
        self.end_headers()
        self.wfile.write(prom_bytes)
        return

    if path == "/api/health":
        self._send_json(ctx.core_api.get_health(ctx, SERVER_VERSION))
        return

    if path == "/api/openapi.json":
        proto = (self.headers.get("X-Forwarded-Proto") or "http").split(",")[0].strip() or "http"
        host_hdr = (self.headers.get("X-Forwarded-Host") or self.headers.get("Host") or "").split(",")[0].strip()
        base_u = f"{proto}://{host_hdr}" if host_hdr else ""
        self._send_json(build_openapi_spec(server_version=SERVER_VERSION, base_url=base_u))
        return

    if path == "/api/docs":
        docs_html = render_docs_html(server_version=SERVER_VERSION, spec_url="/api/v1/openapi.json").encode("utf-8")
        try:
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
            self._send_cors_headers()
            self.send_header("Content-Length", str(len(docs_html)))
            self.end_headers()
            self.wfile.write(docs_html)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass
        return

    if path == "/api/core/config":
        self._send_json({"ok": True, "core_api": ctx.core_api.get_public_config()})
        return

    if handle_static_get(self, ctx, path, qs, STATIC_DIR=STATIC_DIR, SERVER_VERSION=SERVER_VERSION, PROJECT_ROOT=PROJECT_ROOT):
        return

    try:
        if path == "/api/state":
            orch = ctx.orchestrator
            ctrl = ctx.get_controller(orch.get_active_session_id())
            lite_mode = str((qs.get("lite") or [""])[0]).strip().lower() in ("1", "true", "yes")
            self._send_json(
                {
                    "server_version": SERVER_VERSION,
                    "workspace": str(ctx.workspace_root),
                    "session_id": orch.get_active_session_id(),
                    "active_profile": orch.active_profile,
                    "saved_models": orch.list_profile_saved_models(orch.active_profile),
                    "active_channel": orch.active_channel,
                    "execution": ctrl.snapshot(),
                    "running_sessions": ctx.list_running_sessions(),
                    "messages": [
                        {k: v for k, v in m.items() if k not in ("images", "_gemini_parts", "_anthropic_blocks")}
                        for m in list(getattr(orch.memory, 'raw_messages', None) or orch.memory.l1_messages)
                    ],
                    "token_usage": orch.get_token_usage(),
                    "ram_stats": orch.get_ram_stats(),
                    "todo": orch.get_todo_data(),
                    "roadmap": orch.get_roadmap(),
                    "queue": ctx.queue.load(),
                    "session_artifacts": orch.session_manager.list_session_artifacts(orch.get_active_session_id()),
                    "jobs": list(ctx.jobs.values())[-10:],
                    "events": [] if lite_mode else ctx.events[-40:],
                    "diffs": [] if lite_mode else ctx.diffs[-10:],
                    "checkpoints": [] if lite_mode else orch.checkpoint_manager.list_checkpoints()[:15],
                    "audit_logs": [] if lite_mode else orch.structured_logs.read_recent_audit(20),
                    "knowledge_graph": [] if lite_mode else orch.knowledge_graph.query(limit=20),
                    "translators": [] if lite_mode else list_translators(),
                    "models": {
                        r: {
                            "provider": orch.config.models.for_role(r).provider,
                            "model": orch.config.models.for_role(r).model,
                            "supports_tools": orch.config.models.for_role(r).supports_tools,
                        }
                        for r in ("orchestrator", "architect", "coder", "qa_reviewer", "compressor")
                    },
                    "providers": list(orch.config.providers.keys()),
                    "security": {
                        "allow_external_read": orch.config.security.allow_external_read,
                        "allow_external_write": orch.config.security.allow_external_write,
                        "auto_approve_shell": orch.config.security.auto_approve_shell,
                    },
                    "flow": {
                        "mode": orch.config.flow.mode,
                        "depth": orch.config.flow.depth,
                        "request_timeout_seconds": orch.config.flow.request_timeout_seconds,
                    },
                    "config_version": ctx._config_version,
                    "ui_version": ctx._ui_version,
                    "stage": get_stage_snapshot_for_session(orch),
                    "active_runs": [
                        {"session_id": sid_k, "profile_id": c_obj.snapshot().get("profile_id", ""), "state": c_obj.snapshot().get("state", ""), "detail": c_obj.snapshot().get("detail", "")}
                        for sid_k, c_obj in list(ctx._controllers.items())
                        if c_obj.snapshot().get("is_running") or c_obj.snapshot().get("is_paused") or c_obj.snapshot().get("pending_approval")
                    ],
                }
            )
            return

        if handle_streams_get(self, ctx, path, qs, STATIC_DIR=STATIC_DIR, SERVER_VERSION=SERVER_VERSION, PROJECT_ROOT=PROJECT_ROOT):
            return

        if handle_workspace_map_get(self, ctx, path, qs, STATIC_DIR=STATIC_DIR, SERVER_VERSION=SERVER_VERSION, PROJECT_ROOT=PROJECT_ROOT):
            return

        if path == "/api/checkpoints":
            self._send_json({"checkpoints": ctx.orchestrator.checkpoint_manager.list_checkpoints()})
            return

        if path == "/api/knowledge-graph":
            q = (qs.get("q") or [""])[0]
            k = (qs.get("kind") or [""])[0]
            self._send_json({"nodes": ctx.orchestrator.knowledge_graph.query(query=q, kind=k, limit=30)})
            return

        if path == "/api/memory/pyramid":
            target_sid = (qs.get("session_id") or [""])[0].strip() or ctx.orchestrator.get_active_session_id()
            sdata = ctx.orchestrator.session_manager.load_session(target_sid, activate=False) or {}
            l0_cnt = len(ctx.orchestrator.memory.l1_messages) if target_sid == ctx.orchestrator.get_active_session_id() else len(sdata.get("l1_messages") or [])
            raw_cnt = len(sdata.get("raw_messages") or sdata.get("l1_messages") or [])
            snap = ctx.orchestrator.memory.pyramid.get_inspector_snapshot(
                session_id=target_sid,
                l0_count=l0_cnt,
                raw_total=raw_cnt,
                token_usage=ctx.orchestrator.get_token_usage(),
            )
            self._send_json(snap)
            return

        if path == "/api/logs/full":
            self._send_json(
                {
                    "audit": ctx.orchestrator.structured_logs.read_recent_audit(100),
                    "execution": ctx.orchestrator.structured_logs.read_recent_execution(10000),
                    "verification": ctx.orchestrator.structured_logs.read_recent_verification(8000),
                    "events": ctx.events[-100:],
                    "diffs": ctx.diffs[-20:],
                }
            )
            return

        if path == "/api/logs":
            self._send_json(
                {
                    "audit": ctx.orchestrator.structured_logs.read_recent_audit(40),
                    "verification": ctx.orchestrator.structured_logs.read_recent_verification(4000),
                }
            )
            return

        if path == "/api/models/catalog":
            self._send_json({"models": MODEL_CATALOG})
            return

        if path == "/api/translators":
            self._send_json({"translators": list_translators()})
            return

        if path == "/api/jobs":
            self._send_json({"jobs": list(ctx.jobs.values())})
            return

        if handle_workspace_data_get(self, ctx, path, qs, STATIC_DIR=STATIC_DIR, SERVER_VERSION=SERVER_VERSION, PROJECT_ROOT=PROJECT_ROOT):
            return

        if path == "/api/version":
            self._send_json({"server_version": SERVER_VERSION})
            return

        if path == "/api/queue":
            self._send_json(ctx.queue.load())
            return

        self._send_json({"error": "Not found"}, status=404)
    except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
        return
    except Exception as exc:
        self._send_json({"error": str(exc)}, status=500)
