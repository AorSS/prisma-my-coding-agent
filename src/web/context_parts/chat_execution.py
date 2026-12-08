"""Modular mixin part 03 for WebAppContext."""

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


class WebAppContextMixin03:
    def execute_chat(
        self,
        message: str,
        role: str = "",
        attachments: list[dict[str, Any]] | None = None,
        channel: str = "web",
        mode: str | None = None,
        depth: str | None = None,
        session_id: str | None = None,
        chat_id: Any = None,
        on_progress_event: Any | None = None,
        pre_appended_user: bool = False,
        pre_appended_images: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Execute a Native ReAct prompt under a per-session lock with live ExecutionController & tool trace persistence."""
        role_key = (role or self.orchestrator.active_profile or "orchestrator").strip().lower()
        # v131: Never mutate active_session_id inside execute_chat — stay strictly bound to the target session_id!
        sess_id = (str(session_id).strip() if (not channel or channel == "web") and session_id else "") or self.orchestrator.get_active_session_id()
        ctrl = self.get_controller(f"ch_{channel}") if (channel and channel != "web") else self.get_controller(sess_id)
        if ctrl.state not in ("idle", "stopped", "error"):
            return {"ok": True, "already_running": True, "session_id": sess_id}

        with self._get_session_lock(sess_id):
            saved_atts = self.save_attachments(attachments or [], session_id=sess_id)
            prompt_parts: list[str] = [message.strip()] if message.strip() else []

            for att in saved_atts:
                if att["is_image"]:
                    prompt_parts.append(
                        f"[Attached Image: {att['name']} (workspace_memory/{att['saved_path']})]"
                    )
                else:
                    excerpt = att["text_excerpt"]
                    if excerpt:
                        prompt_parts.append(
                            f"[Attached File: {att['name']} (workspace_memory/{att['saved_path']})]\n"
                            f"```\n{excerpt}\n```"
                        )
                    else:
                        prompt_parts.append(
                            f"[Attached Binary File: {att['name']} ({att['mime_type']}, {att['size_bytes']} bytes, workspace_memory/{att['saved_path']})]"
                        )

            combined_prompt = "\n\n".join(prompt_parts).strip() or "(Empty message)"
            img_payloads = [
                {"mime_type": a["mime_type"], "data": a["_b64_data"]}
                for a in saved_atts
                if a.get("is_image") and a.get("_b64_data")
            ]
            clean_atts = [{k: v for k, v in a.items() if k != "_b64_data"} for a in saved_atts]

            # If message arrived from an external bot channel, persist it into a dedicated channel session
            if channel and channel != "web":
                ch_sess = None
                if session_id:
                    try:
                        ch_sess = self.orchestrator.session_manager.load_session(session_id, activate=False)
                    except Exception:
                        ch_sess = None
                if ch_sess is None:
                    ch_sess = self.orchestrator.session_manager.find_or_create_channel_session(
                        channel=channel,
                        profile_id=role_key,
                    )
                prof_cfg = self.orchestrator.get_profile_config(role_key)
                prof_sm = self.orchestrator.get_profile_skill_manager(role_key)
                prof_llm = self.orchestrator.get_profile_llm_client(role_key)
                sub_mem = MemoryManager(
                    role=role_key,
                    config=prof_cfg,
                    profiles_dir=self.profiles_dir,
                    workspace_memory_dir=self.orchestrator.memory_dir,
                    summarize_fn=self.orchestrator.get_profile_summarize_fn(role_key),
                    skill_manager=prof_sm,
                )
                sub_mem.l1_messages = list(ch_sess.get("l1_messages", []))
                sub_mem.raw_messages = list(ch_sess.get("raw_messages") or ch_sess.get("l1_messages", []))
                ch_cfg_obj = self.bot_bridge.channels.get(channel) if hasattr(self, "bot_bridge") else None
                ch_type_str = (ch_cfg_obj.type if ch_cfg_obj else "telegram")
                sub_mem.active_session_meta = {
                    "id": ch_sess["id"],
                    "title": ch_sess.get("title", ""),
                    "channel": channel,
                    "channel_type": ch_type_str,
                    "chat_id": str(chat_id) if chat_id is not None else "",
                }

                def _ch_on_event(et: str, emsg: str) -> None:
                    if self.orchestrator.on_event is not None:
                        self.orchestrator.on_event(et, emsg)
                    if on_progress_event is not None:
                        try:
                            on_progress_event(et, emsg)
                        except Exception:
                            pass

                ch_ctrl = self.get_controller(f"ch_{channel}")
                sub_agent = BaseAgent(
                    role=role_key,
                    config=prof_cfg,
                    llm_client=prof_llm,
                    memory_manager=sub_mem,
                    tool_registry=self.orchestrator.registry,
                    delegation_depth=0,
                    on_event=_ch_on_event,
                    controller=ch_ctrl,
                )
                prev_tl = getattr(self._thread_local, "controller", None)
                self._thread_local.controller = ch_ctrl
                try:
                    if img_payloads:
                        sub_mem.add_message(
                            {
                                "role": "user",
                                "content": combined_prompt,
                                "images": img_payloads,
                                "attachments": clean_atts,
                            }
                        )
                        reply = sub_agent.run(
                            combined_prompt,
                            controller=ch_ctrl,
                            append_user_message=False,
                            mode=mode or "chat",
                        )
                    else:
                        reply = sub_agent.run(combined_prompt, controller=ch_ctrl, mode=mode or "chat")
                        if clean_atts:
                            for _cm in reversed(sub_mem.l1_messages):
                                if _cm.get("role") == "user":
                                    _cm["attachments"] = clean_atts
                                    break
                finally:
                    self._thread_local.controller = prev_tl
                self.orchestrator.session_manager.save_session(
                    l1_messages=sub_mem.l1_messages,
                    raw_messages=sub_mem.raw_messages,
                    profile_id=role_key,
                    channel=channel,
                    session_id=ch_sess["id"],
                )
                threading.Thread(
                    target=self.orchestrator.run_post_answer_self_evolution,
                    kwargs={"user_prompt": combined_prompt, "final_reply": reply, "tool_traces": list(sub_agent.last_tool_traces), "profile_id": role_key},
                    name=f"ChEvolve-{role_key}",
                    daemon=True,
                ).start()
                return {
                    "reply": reply,
                    "role": role_key,
                    "channel": channel,
                    "tool_traces": list(sub_agent.last_tool_traces),
                    "attachments": clean_atts,
                    "token_usage": self.orchestrator.get_token_usage(),
                    "ram_stats": self.orchestrator.get_ram_stats(),
                    "session_id": ch_sess["id"],
                }

            # Standard Web UI Native ReAct execution on active profile (or switched role)
            if role_key != self.orchestrator.active_profile and (self.profiles_dir / f"{role_key}.md").exists():
                self.orchestrator.active_profile = role_key
                self.orchestrator.memory.role = role_key
                self.orchestrator.agent.role = role_key

            # v131: Strictly isolated per target_sess_id so switching sessions mid-run NEVER loses or cross-contaminates replies!
            target_sess_id = sess_id
            web_sess_data = None
            try:
                web_sess_data = self.orchestrator.session_manager.load_session(target_sess_id, activate=False)
            except Exception:
                web_sess_data = None

            if web_sess_data is not None:
                web_prof_cfg = self.orchestrator.get_profile_config(role_key)
                web_prof_sm = self.orchestrator.get_profile_skill_manager(role_key)
                web_prof_llm = self.orchestrator.get_profile_llm_client(role_key)
                web_mem = MemoryManager(
                    role=role_key,
                    config=web_prof_cfg,
                    profiles_dir=self.profiles_dir,
                    workspace_memory_dir=self.orchestrator.memory_dir,
                    summarize_fn=self.orchestrator.get_profile_summarize_fn(role_key),
                    skill_manager=web_prof_sm,
                )
                web_mem.l1_messages = list(web_sess_data.get("l1_messages") or [])
                web_mem.raw_messages = list(web_sess_data.get("raw_messages") or web_mem.l1_messages)
                web_mem.active_session_meta = {
                    "id": target_sess_id,
                    "session_id": target_sess_id,
                    "channel": "web",
                    "channel_type": "web",
                    "title": str(web_sess_data.get("title") or ""),
                }
                if img_payloads:
                    web_mem.add_message(
                        {
                            "role": "user",
                            "content": combined_prompt,
                            "images": img_payloads,
                            "attachments": clean_atts,
                        }
                    )
                elif not pre_appended_user:
                    web_mem.add_message({"role": "user", "content": combined_prompt})
                elif pre_appended_user:
                    # v131 CRITICAL FIX: Re-attach image base64 payloads onto the latest pre-appended user message
                    # (SQLite strips raw base64 on save_session, so reloading web_sess_data lost `images`!)
                    for _um in reversed(web_mem.l1_messages):
                        if _um.get("role") == "user":
                            if pre_appended_images:
                                _um["images"] = list(pre_appended_images)
                            elif not _um.get("images") and isinstance(_um.get("attachments"), list):
                                _rehydrated: list[dict[str, Any]] = []
                                for _att in _um.get("attachments") or []:
                                    if _att.get("is_image") and _att.get("saved_path"):
                                        _img_f = (self.orchestrator.memory_dir / str(_att["saved_path"])).resolve()
                                        if _img_f.exists() and _img_f.is_file():
                                            try:
                                                _rehydrated.append({
                                                    "mime_type": str(_att.get("mime_type") or "image/png"),
                                                    "data": base64.b64encode(_img_f.read_bytes()).decode("ascii"),
                                                })
                                            except Exception:
                                                pass
                                if _rehydrated:
                                    _um["images"] = _rehydrated
                            break

                web_agent = BaseAgent(
                    role=role_key,
                    config=web_prof_cfg,
                    llm_client=web_prof_llm,
                    memory_manager=web_mem,
                    tool_registry=self.orchestrator.registry,
                    delegation_depth=0,
                    on_event=self.orchestrator.on_event,
                )
                self._thread_local.controller = ctrl
                try:
                    reply = web_agent.run(
                        combined_prompt,
                        append_user_message=False,
                        controller=ctrl,
                        mode=mode,
                        depth=depth,
                        defer_finish=True,
                    )
                    if clean_atts:
                        for msg in reversed(web_mem.raw_messages):
                            if msg.get("role") == "user":
                                msg["attachments"] = clean_atts
                                break
                    # Persist strictly into target_sess_id BEFORE marking ctrl idle (prevents UI missing reply race!)
                    self.orchestrator.session_manager.save_session(
                        l1_messages=web_mem.l1_messages,
                        raw_messages=web_mem.raw_messages,
                        profile_id=role_key,
                        channel="web",
                        session_id=target_sess_id,
                    )
                    # Sync live active memory ONLY if user is currently viewing target_sess_id
                    if self.orchestrator.get_active_session_id() == target_sess_id:
                        self.orchestrator.memory.l1_messages = list(web_mem.l1_messages)
                        self.orchestrator.memory.raw_messages = list(web_mem.raw_messages)
                    self.orchestrator.agent.last_tool_traces = list(web_agent.last_tool_traces)
                    self.orchestrator.agent.last_run_stopped = web_agent.last_run_stopped
                    self.orchestrator.agent.last_run_was_steered = web_agent.last_run_was_steered
                finally:
                    self._thread_local.controller = None
                    if ctrl is not None and ctrl.state not in ("idle", "stopped", "error"):
                        ctrl.finish_run("idle", "Completed")
            else:
                if img_payloads:
                    self.orchestrator.memory.add_message(
                        {
                            "role": "user",
                            "content": combined_prompt,
                            "images": img_payloads,
                            "attachments": clean_atts,
                        }
                    )
                    reply = self.orchestrator.handle_user_message(
                        combined_prompt,
                        controller=ctrl,
                        append_user_message=False,
                        mode=mode,
                        depth=depth,
                    )
                else:
                    reply = self.orchestrator.handle_user_message(
                        combined_prompt,
                        controller=ctrl,
                        append_user_message=(not pre_appended_user),
                        mode=mode,
                        depth=depth,
                    )
                    if clean_atts:
                        for msg in reversed(self.orchestrator.memory.l1_messages):
                            if msg.get("role") == "user":
                                msg["attachments"] = clean_atts
                                break
                        self.orchestrator.save_session(session_id=target_sess_id)

            # Auto-populate Left Stage Presentation Board when reply contains code/tables/structured output
            try:
                rep_str = str(reply or "").strip()
                if rep_str and ("```" in rep_str or "|---" in rep_str or len(rep_str) >= 480):
                    st_dict = getattr(self.orchestrator, "stage_state", None)
                    if isinstance(st_dict, dict):
                        first_ln = next((ln.strip().lstrip("# ").strip() for ln in rep_str.splitlines() if ln.strip() and not ln.strip().startswith("```")), "AI Summary")
                        import uuid as _uuid_st
                        st_dict.setdefault("items", []).insert(0, {
                            "id": f"auto_{_uuid_st.uuid4().hex[:8]}",
                            "title": first_ln[:90],
                            "kind": "code" if "```" in rep_str else "markdown",
                            "content": rep_str[:16000],
                            "profile": self.orchestrator.active_profile,
                            "session_id": self.orchestrator.get_active_session_id(),
                            "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
                        })
                        st_dict["items"] = st_dict["items"][:50]
                        st_dict["version"] = int(st_dict.get("version", 0)) + 1
            except Exception:
                pass
            self._schedule_session_summary(sess_id)
            if hasattr(self, "bg_compactor") and self.bg_compactor is not None:
                self.bg_compactor.invalidate_cache(sess_id)
            self.schedule_background_compaction(sess_id, self.orchestrator.active_profile)
            return {
                "reply": reply,
                "role": self.orchestrator.active_profile,
                "tool_traces": list(self.orchestrator.agent.last_tool_traces),
                "stopped": self.orchestrator.agent.last_run_stopped,
                "steered": self.orchestrator.agent.last_run_was_steered,
                "attachments": clean_atts,
                "token_usage": self.orchestrator.get_token_usage(),
                "ram_stats": self.orchestrator.get_ram_stats(),
                "session_id": sess_id,
            }

