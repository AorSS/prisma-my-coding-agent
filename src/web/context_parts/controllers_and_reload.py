"""Modular mixin part 01 for WebAppContext."""

from __future__ import annotations

import argparse
import base64
import json
import os
import mimetypes
import re
import secrets
import sys
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
import time
import urllib.parse
from urllib.parse import parse_qs, unquote, urlparse
import yaml
from src.agents.base_agent import BaseAgent
from src.agents.execution_controller import ExecutionController
from src.agents.orchestrator import Orchestrator
from src.tools.stage_tools import apply_incremental_3d_edit, get_session_model3d, get_stage_snapshot_for_session, save_session_model3d
from src.config_loader import load_config, resolve_flow_profile
from src.hot_reload import HotReloadWatcher
from src.llm_client import LLMClient
from src.mcp.mcp_client import MCPServerConfig
from src.memory.memory_manager import MemoryManager
from src.translators import list_translators
from src.translators.model_catalog import MODEL_CATALOG, fetch_remote_models
from src.web.voice_jobs import VoiceJobManager
from src.web.core_api import CoreAPIManager
from src.web.middleware import apply_standard_security_headers
from src.web.openapi_spec import build_openapi_spec, render_docs_html
from src.web.queue_manager import PromptQueueManager
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
SERVER_VERSION = "v217"


class WebAppContextMixin01:
    def _get_session_lock(self, session_id: str) -> threading.RLock:
        with self._meta_lock:
            if session_id not in self._session_locks:
                self._session_locks[session_id] = threading.RLock()
            return self._session_locks[session_id]

    def _resolve_thread_session_id(self) -> str | None:
        try:
            from src.tools.memory_tools import get_memory_tool_context
            sid = get_memory_tool_context()[0]
            if sid and str(sid).strip():
                return str(sid).strip()
        except Exception:
            pass
        return None

    def get_controller(self, session_id: str | None = None) -> ExecutionController:
        if session_id is None:
            tl_ctrl = getattr(self._thread_local, "controller", None)
            if tl_ctrl is not None:
                return tl_ctrl
        sid = session_id or self.orchestrator.get_active_session_id()
        with self._meta_lock:
            if sid not in self._controllers:
                auto_sh = bool(getattr(self.orchestrator.config.security, "auto_approve_shell", False))
                self._controllers[sid] = ExecutionController(session_id=sid, auto_approve_shell=auto_sh)
            return self._controllers[sid]

    def get_pending_approval_controller(self) -> ExecutionController:
        """Return whichever controller currently has a pending approval, or the active session controller."""
        with self._meta_lock:
            for c in self._controllers.values():
                if c.pending_approval is not None:
                    return c
        return self.get_controller()

    def list_running_sessions(self) -> list[dict[str, Any]]:
        """Return metadata for all currently running/paused/awaiting-approval Web sessions."""
        running: list[dict[str, Any]] = []
        with self._meta_lock:
            items = list(self._controllers.items())
        sess_titles: dict[str, tuple[str, str]] = {}
        try:
            for s in self.orchestrator.session_manager.list_sessions():
                sess_titles[str(s.get("id") or "")] = (
                    str(s.get("title") or "New Chat"),
                    str(s.get("profile_id") or self.orchestrator.active_profile),
                )
        except Exception:
            pass
        for sid, c in items:
            if sid.startswith("ch_"):
                continue
            snap = c.snapshot()
            if snap.get("is_running") or snap.get("is_paused") or snap.get("pending_approval"):
                title, prof = sess_titles.get(sid, ("Active Chat", self.orchestrator.active_profile))
                running.append(
                    {
                        "session_id": sid,
                        "title": title,
                        "profile_id": prof,
                        "state": snap.get("state", "running"),
                        "elapsed_s": snap.get("elapsed_s", 0.0),
                        "current_phase": snap.get("current_phase", ""),
                    }
                )
        return running

    def emit_ui_command(self, cmd: dict[str, Any]) -> dict[str, Any]:
        with self._live_cond:
            self._ui_command_seq = int(getattr(self, "_ui_command_seq", 0)) + 1
            payload = dict(cmd or {})
            payload["seq"] = self._ui_command_seq
            self._last_ui_command = payload
        self._notify_live_reload("ui_command", bump_ui=False)
        return payload

    def _notify_live_reload(self, event_name: str, bump_ui: bool = False) -> None:
        with self._live_cond:
            if bump_ui:
                self._ui_version += 1
            else:
                self._config_version += 1
            self._last_reload_event = event_name
            self._live_cond.notify_all()
            for c in list(self._controllers.values()):
                with c._cond:
                    c._bump()
        if event_name == "chat_done" and getattr(self, "_pending_py_reload", False):
            self.hot_reload_python_backend(["deferred_python_change"])

    def hot_reload_python_backend(self, changed_files: list[str]) -> None:
        """Safely auto-restart Prisma in-place (preserving bound port) when backend .py files change."""
        if os.environ.get("PRISMA_DISABLE_PY_AUTORELOAD") == "1" or "unittest" in sys.modules:
            return
        if getattr(self, "_py_restart_scheduled", False):
            return
        active_sessions = self.get_running_sessions()
        active_voice_jobs = []
        if hasattr(self, "voice_jobs") and self.voice_jobs is not None:
            active_voice_jobs = [
                j for j in self.voice_jobs.list_jobs(self)
                if j.get("status") in ("running", "awaiting_approval")
            ]
        if active_sessions or active_voice_jobs:
            self._pending_py_reload = True
            return
        self._pending_py_reload = False
        self._py_restart_scheduled = True
        self._notify_live_reload("backend_restarting", bump_ui=False)
        self.schedule_server_restart(delay_seconds=0.6)

    def hot_reload_config_in_place(self, event_name: str = "config_reloaded") -> None:
        """Hot-reload config.yaml in-place without dropping sessions, controllers, or server connections."""
        with self._meta_lock:
            try:
                fresh = self.orchestrator.reload_config_in_place(self.config_path)
                for c in self._controllers.values():
                    if fresh.security.auto_approve_shell and not c.auto_approve_shell:
                        c.set_auto_approve_shell(True)
                self._notify_live_reload(event_name)
            except Exception:
                # Ignore transient half-written YAML while user/AI is mid-save
                pass

    def _schedule_session_summary(self, session_id: str) -> None:
        """Run non-blocking background auto-title & auto-summary for the session (never blocks chat)."""
        def _worker() -> None:
            try:
                sess = self.orchestrator.session_manager.load_session(session_id, activate=False)
                msgs = list(sess.get("l1_messages") or [])
                if not msgs:
                    return
                ui_locale = str(getattr(self, "ui_locale", "en") or "en").strip().lower().split("-")[0]
                title, summary = self.orchestrator.session_manager.build_fallback_title_and_summary(msgs, locale=ui_locale)
                if len(msgs) >= 4 and not sess.get("manual_title"):
                    try:
                        prof = str(sess.get("profile_id") or self.orchestrator.active_profile or "prisma")
                        sum_fn = self.orchestrator.get_profile_summarize_fn(prof)
                        if callable(sum_fn):
                            conv_snip = "\n".join(
                                f"{m.get('role', 'user')}: {str(m.get('content') or '').strip()[:160]}"
                                for m in msgs[-8:]
                                if str(m.get("content") or "").strip()
                            )
                            _LANG_NAMES = {
                                "th": "Thai", "en": "English", "ja": "Japanese", "zh": "Chinese",
                                "ko": "Korean", "es": "Spanish", "fr": "French", "de": "German",
                                "vi": "Vietnamese", "ar": "Arabic",
                            }
                            lang_name = _LANG_NAMES.get(ui_locale, "English")
                            title_prompt = (
                                "ตั้งชื่อหัวข้อห้องแชทภาษาไทยสั้นๆ 3-7 คำ ให้ตรงกับเนื้อหาที่คุยกัน (ตอบเฉพาะชื่อหัวข้อ ไม่ต้องใส่เครื่องหมายคำพูดหรือคำอธิบาย):\n"
                                if ui_locale == "th"
                                else f"Write a concise 3-7 word chat room title in {lang_name} matching this conversation (output ONLY the title, no quotes or explanation):\n"
                            )
                            ai_t = str(sum_fn(title_prompt + conv_snip[:1400]) or "").strip().splitlines()[0].strip(" \"'`#*")
                            if 3 <= len(ai_t) <= 60:
                                title = ai_t
                    except Exception:
                        pass
                if title or summary:
                    self.orchestrator.session_manager.update_session_metadata(
                        session_id,
                        title=title,
                        summary=summary,
                        only_if_generic_title=True,
                    )
                    self._notify_live_reload("sessions_updated")
            except Exception:
                pass

        threading.Thread(target=_worker, name=f"SessSummary-{session_id[-4:]}", daemon=True).start()

    def schedule_background_compaction(self, session_id: str, profile_id: str | None = None, force: bool = False) -> bool:
        """Trigger silent 20-50 Dual-Trigger background compaction (shared by Voice & Text modes; never triggers chat replies)."""
        compactor = getattr(self, "bg_compactor", None)
        if compactor is None:
            return False
        return compactor.schedule(session_id=session_id, profile_id=profile_id, force=force)

    def schedule_server_restart(self, delay_seconds: float = 0.9) -> None:
        """Cleanly save session, stop pollers/tunnel, and re-exec the Prisma process in-place."""
        def _do_restart() -> None:
            time.sleep(max(0.3, float(delay_seconds)))
            try:
                self.orchestrator.save_session()
            except Exception:
                pass
            try:
                self.shutdown()
            except Exception:
                pass
            restart_argv = list(sys.argv)
            bound_port = getattr(self, "server_port", None)
            if isinstance(bound_port, int) and 1 <= bound_port <= 65535:
                if "--port" in restart_argv:
                    idx = restart_argv.index("--port")
                    if idx + 1 < len(restart_argv):
                        restart_argv[idx + 1] = str(bound_port)
                else:
                    restart_argv.extend(["--port", str(bound_port)])
            try:
                os.execv(sys.executable, [sys.executable] + restart_argv)
            except Exception:
                os._exit(0)
        threading.Thread(target=_do_restart, name="Prisma-SelfRestart", daemon=True).start()

    def shutdown(self) -> None:
        if hasattr(self, "bg_compactor") and self.bg_compactor is not None:
            self.bg_compactor.shutdown()
        if hasattr(self, "bot_bridge") and self.bot_bridge is not None:
            try:
                self.bot_bridge.stop_all_telegram_pollers()
            except Exception:
                pass
        if hasattr(self, 'tunnel_manager') and self.tunnel_manager is not None:
            try:
                self.tunnel_manager.stop_tunnel()
            except Exception:
                pass
        if hasattr(self, "orchestrator") and hasattr(self.orchestrator, "cron_manager"):
            try:
                self.orchestrator.cron_manager.stop()
            except Exception:
                pass
        if hasattr(self, "hot_reloader") and self.hot_reloader is not None:
            self.hot_reloader.stop()

    def _build_orchestrator(self) -> Orchestrator:
        cfg = load_config(self.config_path)

        def on_event(et: str, msg: str) -> None:
            with self._meta_lock:
                self.events.append({"type": et, "message": msg})
                if len(self.events) > 200:
                    self.events[:] = self.events[-200:]

        def on_diff(path: str, diff_text: str) -> None:
            with self._meta_lock:
                self.diffs.append({"path": path, "diff": diff_text})
                if len(self.diffs) > 50:
                    self.diffs[:] = self.diffs[-50:]

        return Orchestrator(
            config=cfg,
            workspace_root=self.workspace_root,
            profiles_dir=self.profiles_dir,
            skills_dir=self.skills_dir,
            config_path=self.config_path,
            llm_client=self._custom_llm,
            on_diff=on_diff,
            on_event=on_event,
            confirm_shell_fn=lambda cmd: self.get_controller(self._resolve_thread_session_id()).request_shell_approval(cmd, timeout=180.0),
            confirm_external_fn=lambda kind, target: self.get_controller(self._resolve_thread_session_id()).request_approval(kind, target, timeout=180.0),
            approve_plan_fn=lambda r, p: True,
        )

