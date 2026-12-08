"""Modular mixin part 02 for WebAppContext."""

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


class WebAppContextMixin02:
    def persist_yaml_section(self, section: str, key: str, value: dict[str, Any]) -> None:
        with self._meta_lock:
            data = yaml.safe_load(self.config_path.read_text(encoding="utf-8")) if self.config_path.exists() else {}
            if not isinstance(data, dict):
                data = {}
            data.setdefault(section, {})[key] = value
            self.config_path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")

    def reload_config(self) -> None:
        with self._meta_lock:
            self.orchestrator.reload_config_in_place(self.config_path)
            if hasattr(self, "hot_reloader") and self.hot_reloader is not None:
                self.hot_reloader.mark_config_synced()
            self._notify_live_reload("config_reloaded")

    def start_background_job(self, name: str, fn: Any) -> dict[str, Any]:
        job_id = f"job_{secrets.token_hex(3)}"
        job_record: dict[str, Any] = {"id": job_id, "name": name, "status": "running", "result": None, "error": ""}
        with self._meta_lock:
            self.jobs[job_id] = job_record
            if len(self.jobs) > 30:
                oldest_key = next(iter(self.jobs))
                self.jobs.pop(oldest_key, None)

        def _worker() -> None:
            try:
                res = fn()
                with self._meta_lock:
                    job_record["status"] = "done"
                    job_record["result"] = res
            except Exception as exc:
                with self._meta_lock:
                    job_record["status"] = "error"
                    job_record["error"] = str(exc)

        threading.Thread(target=_worker, daemon=True).start()
        return job_record

    def save_attachments(self, attachments: list[dict[str, Any]], session_id: str | None = None) -> list[dict[str, Any]]:
        sess_id = (str(session_id).strip() if session_id else "") or self.orchestrator.get_active_session_id()
        target_dir = self.uploads_dir / sess_id
        target_dir.mkdir(parents=True, exist_ok=True)
        saved: list[dict[str, Any]] = []

        for raw in attachments or []:
            orig_name = Path(str(raw.get("name") or "attachment.bin")).name
            safe_name = re.sub(r"[^a-zA-Z0-9._-]+", "_", orig_name)
            mime = str(raw.get("mime_type") or mimetypes.guess_type(safe_name)[0] or "application/octet-stream")
            b64 = str(raw.get("content_base64") or "")
            text_content = raw.get("text_content")

            file_path = target_dir / safe_name
            if file_path.exists():
                stem, suf = file_path.stem, file_path.suffix
                counter = 1
                while (target_dir / f"{stem}_{counter}{suf}").exists():
                    counter += 1
                safe_name = f"{stem}_{counter}{suf}"
                file_path = target_dir / safe_name
            size_bytes = 0
            if b64:
                if "," in b64 and b64.startswith("data:"):
                    b64 = b64.split(",", 1)[1]
                raw_bytes = base64.b64decode(b64)
                self.orchestrator.resource_guard.validate_upload_size(len(raw_bytes), safe_name)
                file_path.write_bytes(raw_bytes)
                size_bytes = len(raw_bytes)
                if text_content is None and not mime.startswith("image/") and mime != "application/pdf":
                    try:
                        text_content = raw_bytes.decode("utf-8", errors="replace")[:12000]
                    except Exception:
                        text_content = ""
            elif text_content is not None:
                encoded = str(text_content).encode("utf-8")
                self.orchestrator.resource_guard.validate_upload_size(len(encoded), safe_name)
                file_path.write_bytes(encoded)
                size_bytes = len(encoded)

            saved.append(
                {
                    "name": safe_name,
                    "mime_type": mime,
                    "size_bytes": size_bytes,
                    "saved_path": file_path.relative_to(self.orchestrator.memory_dir).as_posix(),
                    "preview_url": f"/api/uploads/{sess_id}/{safe_name}",
                    "is_image": mime.startswith("image/"),
                    "_b64_data": b64 if mime.startswith("image/") else "",
                    "text_excerpt": str(text_content or "")[:8000] if not mime.startswith("image/") else "",
                }
            )
        return saved

