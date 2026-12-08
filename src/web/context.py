"""Local Browser Control Center Server with Live Execution Progress, Pause/Resume/Break, Mid-Run Steering, Isolated Profiles & Cross-Channel Sessions."""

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
from src.memory.background_compactor import UnifiedBackgroundCompactor
from src.translators import list_translators
from src.translators.model_catalog import MODEL_CATALOG, fetch_remote_models
from src.web.voice_jobs import VoiceJobManager
from src.web.core_api import CoreAPIManager
from src.web.middleware import apply_standard_security_headers
from src.web.openapi_spec import build_openapi_spec, render_docs_html
from src.web.queue_manager import PromptQueueManager

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
STATIC_DIR = Path(__file__).resolve().parent / "static"
SERVER_VERSION = "v1.0.0-alpha"


from src.web.context_parts.controllers_and_reload import WebAppContextMixin01
from src.web.context_parts.config_and_uploads import WebAppContextMixin02
from src.web.context_parts.chat_execution import WebAppContextMixin03
from src.web.context_parts.async_chat_and_queue import WebAppContextMixin04


class WebAppContext(WebAppContextMixin01, WebAppContextMixin02, WebAppContextMixin03, WebAppContextMixin04):
    """Thread-safe holder with Per-Session Locking, Live ExecutionControllers, Background Jobs, RAM Guard, MCP, and Multi-Bot Bridge."""

    def __init__(
        self,
        workspace_root: str | Path,
        config_path: str | Path,
        profiles_dir: str | Path | None = None,
        skills_dir: str | Path | None = None,
        llm_client: LLMClient | None = None,
        api_only: bool = False,
    ) -> None:
        self.workspace_root = Path(workspace_root).resolve()
        self.config_path = Path(config_path).resolve()
        self.profiles_dir = Path(profiles_dir).resolve() if profiles_dir else (PROJECT_ROOT / "profiles")
        self.skills_dir = Path(skills_dir).resolve() if skills_dir else (PROJECT_ROOT / "skills")
        self._custom_llm = llm_client

        self._meta_lock = threading.RLock()
        self._thread_local = threading.local()
        self._session_locks: dict[str, threading.RLock] = {}
        self._controllers: dict[str, ExecutionController] = {}
        self.jobs: dict[str, dict[str, Any]] = {}
        self.events: list[dict[str, str]] = []
        self.diffs: list[dict[str, str]] = []

        self.orchestrator = self._build_orchestrator()
        self.voice_jobs = VoiceJobManager()
        self.bg_compactor = UnifiedBackgroundCompactor(
            self.orchestrator,
            session_lock_fn=self._get_session_lock,
            on_compacted_fn=lambda _sid: self._notify_live_reload("state_updated"),
        )
        self.orchestrator.bg_compactor = self.bg_compactor
        self.api_only = bool(api_only)
        self.core_api = CoreAPIManager(self.orchestrator.memory_dir)
        self.queue = PromptQueueManager(self.orchestrator.memory_dir)
        self.uploads_dir = self.orchestrator.memory_dir / "uploads"
        self.uploads_dir.mkdir(parents=True, exist_ok=True)
        self.mcp_manager = self.orchestrator.mcp_manager
        self.bot_bridge = self.orchestrator.bot_bridge
        self.tunnel_manager = self.orchestrator.tunnel_manager
        self.autostart = self.orchestrator.autostart_manager
        from src.cloud_updater import CloudAutoUpdater
        def _on_cloud_upd_found(cand):
            self._notify_live_reload("cloud_update_available")
        self.cloud_updater = CloudAutoUpdater(
            project_root=PROJECT_ROOT,
            current_version_fn=lambda: SERVER_VERSION,
            on_update_found=_on_cloud_upd_found,
            on_request_restart=lambda delay: self.schedule_server_restart(delay),
        )
        self.cloud_updater.start_background_loop()

        def _on_tunnel_url_changed(new_url: str) -> None:
            if new_url and self.autostart.get_flag("auto_bind_webhooks"):
                for cname, ccfg in list(self.bot_bridge.channels.items()):
                    if ccfg.type == "telegram" and ccfg.enabled:
                        try:
                            self.bot_bridge.set_telegram_webhook(cname, new_url)
                        except Exception:
                            pass
        self.tunnel_manager.on_url_change = _on_tunnel_url_changed
        self.orchestrator._server_restart_callback = self.schedule_server_restart
        self.orchestrator._on_stage_updated = lambda _st: self._notify_live_reload("stage_updated")
        self.orchestrator._emit_ui_command = self.emit_ui_command
        self.bot_bridge.chat_callback = self.execute_chat
        self.bot_bridge.orchestrator = self.orchestrator
        self.bot_bridge.controller_getter = lambda ch: self.get_controller(f"ch_{ch}")
        # Selectable Auto-Boot Services (v69): Telegram, Standalone Tunnel Hub, Managed Tunnel + Auto-Bind Webhooks
        def _auto_boot_services() -> None:
            try:
                time.sleep(0.2)
                if self._custom_llm is None and self.autostart.get_flag("auto_start_standalone_hub"):
                    st_h = self.tunnel_manager.check_standalone_health()
                    if not st_h.get("online"):
                        import subprocess as _sp
                        hub_py = PROJECT_ROOT / "tunnel_hub.py"
                        if hub_py.exists():
                            popen_kw: dict[str, Any] = {
                                "cwd": str(PROJECT_ROOT),
                                "stdout": _sp.DEVNULL,
                                "stderr": _sp.DEVNULL,
                            }
                            if os.name != "nt":
                                popen_kw["start_new_session"] = True
                            _sp.Popen(
                                [sys.executable, str(hub_py), "--port", str(self.tunnel_manager.standalone_port), "--prisma-port", str(self.tunnel_manager.prisma_port)],
                                **popen_kw,
                            )
                            time.sleep(0.8)

                if self.autostart.get_flag("auto_start_tunnel"):
                    t_ok, _, pub_url = self.tunnel_manager.start_tunnel()
                    if t_ok and pub_url and self.autostart.get_flag("auto_bind_webhooks"):
                        for cname, ccfg in list(self.bot_bridge.channels.items()):
                            if ccfg.type == "telegram" and ccfg.enabled:
                                self.bot_bridge.set_telegram_webhook(cname, pub_url)

                if self.autostart.get_flag("auto_start_telegram"):
                    for cname, ccfg in list(self.bot_bridge.channels.items()):
                        if ccfg.type == "telegram" and ccfg.enabled:
                            tok = ccfg.resolved_token()
                            if tok and tok != "YOUR_TELEGRAM_BOT_TOKEN":
                                if (ccfg.mode or "polling").lower() == "polling":
                                    self.bot_bridge.start_telegram_polling(cname)
                                else:
                                    self.bot_bridge.register_telegram_commands(cname)
            except Exception:
                pass
        threading.Thread(target=_auto_boot_services, name="Prisma-AutoBoot", daemon=True).start()

        # Nuxt/Next-style Live Hot-Reload state & file watcher
        self._live_cond = threading.Condition(self._meta_lock)
        self._config_version: int = 1
        self._ui_version: int = 1
        self._last_reload_event: str = ""
        self._ui_command_seq: int = 0
        self._last_ui_command: dict[str, Any] | None = None
        self._pending_py_reload: bool = False
        self._py_restart_scheduled: bool = False
        self.hot_reloader = HotReloadWatcher(
            config_path=self.config_path,
            profiles_dir=self.profiles_dir,
            skills_dir=self.skills_dir,
            static_dir=STATIC_DIR,
            python_dirs=[PROJECT_ROOT / "src", PROJECT_ROOT / "run.py"],
            poll_interval=1.5,
            on_config_change=lambda: self.hot_reload_config_in_place("config_reloaded"),
            on_profiles_change=lambda: self._notify_live_reload("profiles_reloaded"),
            on_skills_change=lambda: self._notify_live_reload("skills_reloaded"),
            on_ui_change=lambda: self._notify_live_reload("ui_reloaded", bump_ui=True),
            on_python_change=self.hot_reload_python_backend,
        )
        if self.autostart.get_flag("auto_start_hot_reload"):
            self.hot_reloader.start()
        if self.autostart.get_flag("auto_start_cron"):
            self.orchestrator.cron_manager.start(poll_seconds=15.0)

        from src.framework import PrismaFramework
        self.framework = PrismaFramework(app_name="prisma", version=SERVER_VERSION)
        self.framework.register_builtin_modules()
        self.framework.container.register("orchestrator", self.orchestrator)
        self.framework.container.register("session_manager", self.orchestrator.session_manager)
        self.framework.container.register("bot_bridge", self.bot_bridge)
        self.framework.container.register("tunnel_manager", self.tunnel_manager)
        self.framework.container.register("cloud_updater", self.cloud_updater)
        self.framework.lifecycle.register_service("orchestrator", category="core", health_fn=lambda: self.orchestrator is not None)
        self.framework.lifecycle.register_service("bot_bridge", category="channels", stop_fn=self.bot_bridge.stop_all_telegram_pollers)
        self.framework.lifecycle.register_service("tunnel_manager", category="network", stop_fn=self.tunnel_manager.stop_tunnel)
        self.framework.lifecycle.register_service("cron_manager", category="automation", stop_fn=self.orchestrator.cron_manager.stop)
        self.framework.lifecycle.register_service("hot_reloader", category="dev", stop_fn=self.hot_reloader.stop)



