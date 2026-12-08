"""Modular mixin part 04 for WebAppContext."""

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


class WebAppContextMixin04:
    def start_async_chat(
        self,
        message: str,
        role: str = "",
        attachments: list[dict[str, Any]] | None = None,
        mode: str | None = None,
        depth: str | None = None,
        session_id: str | None = None,
    ) -> dict[str, Any]:
        """Run execute_chat in a resilient background thread so browser tab switches or refreshes NEVER drop the agent flow."""
        if session_id and session_id != self.orchestrator.get_active_session_id():
            try:
                self.orchestrator.resume_session(session_id)
            except Exception:
                pass
        sess_id = self.orchestrator.get_active_session_id()
        ctrl = self.get_controller(sess_id)
        # CRITICAL FIX (v66): Persist user message synchronously BEFORE returning HTTP 200
        # so GET /api/state NEVER returns empty messages[] and wipes the chat screen!
        pre_appended = False
        pre_appended_imgs: list[dict[str, Any]] = []
        bg_attachments: list[dict[str, Any]] = list(attachments or [])
        if (message.strip() or bg_attachments) and ctrl.state in ("idle", "stopped", "error"):
            try:
                # v131: Ensure RAM memory matches SQLite for sess_id before pre-appending (prevents overwriting full history!)
                _db_sess = self.orchestrator.session_manager.load_session(sess_id, activate=False) or {}
                _db_raw = list(_db_sess.get("raw_messages") or _db_sess.get("l1_messages") or [])
                if len(_db_raw) > len(self.orchestrator.memory.raw_messages):
                    self.orchestrator.memory.raw_messages = _db_raw
                    self.orchestrator.memory.l1_messages = list(_db_sess.get("l1_messages") or _db_raw)
                if bg_attachments:
                    saved_atts = self.save_attachments(bg_attachments, session_id=sess_id)
                    prompt_parts: list[str] = [message.strip()] if message.strip() else []
                    for att in saved_atts:
                        if att["is_image"]:
                            prompt_parts.append(f"[Attached Image: {att['name']} (workspace_memory/{att['saved_path']})]")
                        else:
                            excerpt = att["text_excerpt"]
                            if excerpt:
                                prompt_parts.append(f"[Attached File: {att['name']} (workspace_memory/{att['saved_path']})]\\n```\\n{excerpt}\\n```")
                            else:
                                prompt_parts.append(f"[Attached Binary File: {att['name']} ({att['mime_type']}, {att['size_bytes']} bytes, workspace_memory/{att['saved_path']})]")
                    combined_sync = "\n\n".join(prompt_parts).strip() or "(Attached files)"
                    img_payloads_sync = [
                        {"mime_type": a["mime_type"], "data": a["_b64_data"]}
                        for a in saved_atts
                        if a.get("is_image") and a.get("_b64_data")
                    ]
                    clean_atts_sync = [{k: v for k, v in a.items() if k != "_b64_data"} for a in saved_atts]
                    u_msg: dict[str, Any] = {
                        "role": "user",
                        "content": combined_sync,
                        "attachments": clean_atts_sync,
                    }
                    if img_payloads_sync:
                        u_msg["images"] = img_payloads_sync
                        pre_appended_imgs = list(img_payloads_sync)
                    self.orchestrator.memory.add_message(u_msg)
                    self.orchestrator.save_session(session_id=sess_id)
                    pre_appended = True
                    bg_attachments = []
                else:
                    self.orchestrator.memory.add_message({"role": "user", "content": message.strip()})
                    self.orchestrator.save_session(session_id=sess_id)
                    pre_appended = True
            except Exception:
                pre_appended = False
                bg_attachments = list(attachments or [])

        def _bg_run() -> dict[str, Any]:
            try:
                res = self.execute_chat(
                    message=message,
                    role=role,
                    attachments=bg_attachments,
                    mode=mode,
                    depth=depth,
                    session_id=sess_id,
                    pre_appended_user=pre_appended,
                    pre_appended_images=pre_appended_imgs if pre_appended_imgs else None,
                )
                self._notify_live_reload("chat_done")
                # Strictly AFTER final answer is delivered & saved, run background self-evolution!
                threading.Thread(
                    target=self.orchestrator.run_post_answer_self_evolution,
                    kwargs={"user_prompt": message, "final_reply": str(res.get("reply") or ""), "tool_traces": list(res.get("tool_traces") or []), "profile_id": str(res.get("role") or self.orchestrator.active_profile)},
                    name="PostAnswerEvolve",
                    daemon=True,
                ).start()
                return res
            except Exception as exc:
                try:
                    err_s = self.orchestrator.session_manager.load_session(sess_id, activate=False)
                    if err_s is not None:
                        l1_e = list(err_s.get("l1_messages") or [])
                        raw_e = list(err_s.get("raw_messages") or l1_e)
                        err_msg = {"role": "assistant", "content": f"An error occurred during execution: `{exc}`"}
                        l1_e.append(err_msg)
                        raw_e.append(err_msg)
                        self.orchestrator.session_manager.save_session(session_id=sess_id, l1_messages=l1_e, raw_messages=raw_e)
                        if self.orchestrator.get_active_session_id() == sess_id:
                            self.orchestrator.memory.l1_messages = l1_e
                            self.orchestrator.memory.raw_messages = raw_e
                except Exception:
                    pass
                ctrl.finish_run("error", f"Error: {str(exc)[:120]}")
                self._notify_live_reload("chat_done")
                raise

        job = self.start_background_job("async_chat", _bg_run)
        return {"ok": True, "async": True, "job_id": job["id"], "session_id": sess_id}

    def run_prompt_queue(self) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        while True:
            item = self.queue.next_queued()
            if item is None:
                break
            self.queue.mark_status(item["id"], "running")
            try:
                res = self.execute_chat(
                    message=item["text"],
                    role=item.get("role", self.orchestrator.active_profile),
                    attachments=item.get("attachments", []),
                )
                reply_txt = str(res.get("reply") or ("Skipped: session already running" if res.get("already_running") else ""))
                self.queue.mark_status(item["id"], "done", reply_txt)
                results.append({"id": item["id"], "status": "done", "reply": reply_txt})
            except Exception as exc:
                self.queue.mark_status(item["id"], "error", str(exc))
                results.append({"id": item["id"], "status": "error", "error": str(exc)})
                break
        return results

