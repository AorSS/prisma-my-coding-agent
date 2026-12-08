"""SSE live event streams and execution status GET routes."""

from __future__ import annotations

import base64
import json
import mimetypes
import os
import re
import time
import urllib.parse
from http import HTTPStatus
from pathlib import Path
from typing import Any
from urllib.parse import unquote

import yaml

from src.web.middleware import apply_standard_security_headers
from src.web.template_engine import render_html_template


def handle_streams_get(
    self: Any,
    ctx: Any,
    path: str,
    qs: dict[str, Any],
    *,
    STATIC_DIR: Path,
    SERVER_VERSION: str,
    PROJECT_ROOT: Path,
) -> bool:
    if path == "/api/events/stream":
        focus_sid = (qs.get("session_id") or [""])[0].strip()
        once_only = ((qs.get("once") or [""])[0].strip().lower() in ("1", "true", "yes"))
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store, no-cache")
        self.send_header("Connection", "close" if once_only else "keep-alive")
        if once_only:
            self.close_connection = True
        self._send_cors_headers()
        self.end_headers()

        def _build_unified_event() -> tuple[str, dict[str, Any], tuple[Any, ...]]:
            sid_target = focus_sid or ctx.orchestrator.get_active_session_id()
            c = ctx.get_pending_approval_controller() if not focus_sid else ctx.get_controller(sid_target)
            exec_snap = c.snapshot()
            running_list = ctx.list_running_sessions()
            vjobs = ctx.voice_jobs.list_jobs(ctx, limit=12) if hasattr(ctx, "voice_jobs") and ctx.voice_jobs else []
            pending_approvals: list[dict[str, Any]] = []
            if exec_snap.get("pending_approval"):
                pending_approvals.append({
                    "source": "execution",
                    "session_id": exec_snap.get("session_id", sid_target),
                    "approval": exec_snap.get("pending_approval"),
                })
            for vj in vjobs:
                if vj.get("status") == "awaiting_approval" and vj.get("pending_approval"):
                    pending_approvals.append({
                        "source": "voice_job",
                        "job_id": vj.get("job_id"),
                        "title": vj.get("title"),
                        "session_id": vj.get("session_id"),
                        "approval": vj.get("pending_approval"),
                    })
            ev_type = "approval_required" if pending_approvals else (ctx._last_reload_event or "snapshot")
            payload = {
                "event_type": ev_type,
                "server_version": SERVER_VERSION,
                "session_id": sid_target,
                "active_profile": ctx.orchestrator.active_profile,
                "execution": exec_snap,
                "running_sessions": running_list,
                "voice_jobs": vjobs,
                "pending_approvals": pending_approvals,
                "config_version": ctx._config_version,
                "ui_version": ctx._ui_version,
                "reload_event": ctx._last_reload_event,
                "timestamp": ctx.core_api._now_iso(),
            }
            vjobs_sig = tuple((j.get("job_id"), j.get("status"), bool(j.get("pending_approval"))) for j in vjobs)
            run_sig = tuple((r.get("session_id"), r.get("state")) for r in running_list)
            sig = (
                exec_snap.get("version"),
                exec_snap.get("state"),
                bool(exec_snap.get("pending_approval")),
                ctx._config_version,
                ctx._ui_version,
                ctx._last_reload_event,
                vjobs_sig,
                run_sig,
            )
            return ev_type, payload, sig

        try:
            ev_t, pay, last_sig = _build_unified_event()
            self.wfile.write(f"event: {ev_t}\ndata: {json.dumps(pay, ensure_ascii=False)}\n\n".encode("utf-8"))
            self.wfile.flush()
            if not once_only:
                for _ in range(600):
                    c = ctx.get_pending_approval_controller() if not focus_sid else ctx.get_controller(focus_sid)
                    c.wait_for_change(pay["execution"].get("version", 0), timeout=15.0)
                    ev_t, pay, sig = _build_unified_event()
                    if sig != last_sig:
                        last_sig = sig
                        self.wfile.write(f"event: {ev_t}\ndata: {json.dumps(pay, ensure_ascii=False)}\n\n".encode("utf-8"))
                        self.wfile.flush()
                    else:
                        self.wfile.write(b": keepalive\n\n")
                        self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        return True

    if path == "/api/execution/stream":
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store, no-cache")
        self.send_header("Connection", "keep-alive")
        self._send_cors_headers()
        self.end_headers()

        def _build_stream_payload() -> dict[str, Any]:
            c = ctx.get_pending_approval_controller()
            s = c.snapshot()
            s["config_version"] = ctx._config_version
            s["ui_version"] = ctx._ui_version
            s["reload_event"] = ctx._last_reload_event
            s["ui_command"] = getattr(ctx, "_last_ui_command", None)
            return s

        snap = _build_stream_payload()
        last_sig = (snap["version"], snap["config_version"], snap["ui_version"], snap["session_id"], (snap.get("ui_command") or {}).get("seq", 0))
        try:
            self.wfile.write(f"data: {json.dumps(snap, ensure_ascii=False)}\n\n".encode("utf-8"))
            self.wfile.flush()
            for _ in range(600):
                c = ctx.get_pending_approval_controller()
                c.wait_for_change(snap["version"], timeout=15.0)
                snap = _build_stream_payload()
                sig = (snap["version"], snap["config_version"], snap["ui_version"], snap["session_id"], (snap.get("ui_command") or {}).get("seq", 0))
                if sig != last_sig:
                    last_sig = sig
                    self.wfile.write(f"data: {json.dumps(snap, ensure_ascii=False)}\n\n".encode("utf-8"))
                    self.wfile.flush()
                else:
                    self.wfile.write(b": keepalive\n\n")
                    self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        return True

    if path == "/api/execution/status":
        ctrl = ctx.get_controller()
        self._send_json(ctrl.snapshot())
        return True


    return False
