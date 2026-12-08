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

from src.web.schemas import FLOW_CONFIG_SCHEMA, TOKEN_CONFIG_SCHEMA, validate_payload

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




def handle_post_channels_and_tunnel(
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
    if path == "/api/models/fetch":
        proto = str(body.get("protocol_type") or "openai_compatible")
        base_url = str(body.get("base_url") or "")
        api_key = str(body.get("api_key") or "")
        if not api_key:
            prov_name = str(body.get("provider") or "")
            pcfg = ctx.orchestrator.config.providers.get(prov_name)
            if pcfg:
                api_key = pcfg.resolved_api_key()
        models_found = fetch_remote_models(proto, base_url, api_key)
        self._send_json({"ok": True, "models": models_found, "count": len(models_found)})
        return True

    if path == "/api/config/test":
        try:
            rm = ctx.orchestrator.config.models.orchestrator
            resp = ctx.orchestrator.llm_client.chat(
                model=rm,
                messages=[{"role": "user", "content": "Reply with OK"}],
                tools=None,
                temperature=0.0,
            )
            self._send_json({"ok": True, "model": rm.display_name, "reply": resp.content[:120]})
        except Exception as exc:
            self._send_json({"ok": False, "error": str(exc)}, status=400)
        return True

    if path == "/api/config/tokens":
        ok_v, err_v = validate_payload(body, TOKEN_CONFIG_SCHEMA)
        if not ok_v:
            self._send_json({"ok": False, "code": "validation_error", "error": err_v}, status=422)
            return True
        max_req = max(1000, int(body.get("max_request_tokens", ctx.orchestrator.config.limits.max_request_tokens)))
        max_ctx = max(max_req, int(body.get("max_context_tokens", ctx.orchestrator.config.limits.max_context_tokens)))
        pct = max(30, min(95, int(body.get("compact_threshold_pct", int(round(ctx.orchestrator.config.limits.compact_threshold_ratio * 100))))))
        keep_n = max(1, min(20, int(body.get("keep_recent_turns", ctx.orchestrator.config.limits.keep_recent_turns))))
        ratio = round(pct / 100.0, 2)

        # Apply live in-memory immediately (zero disruption!)
        ctx.orchestrator.config.limits.max_request_tokens = max_req
        ctx.orchestrator.config.limits.max_context_tokens = max_ctx
        ctx.orchestrator.config.limits.compact_threshold_ratio = ratio
        ctx.orchestrator.config.limits.keep_recent_turns = keep_n

        # Persist to config.yaml
        data = yaml.safe_load(ctx.config_path.read_text(encoding="utf-8")) if ctx.config_path.exists() else {}
        if not isinstance(data, dict):
            data = {}
        lim = data.setdefault("limits", {})
        lim["max_request_tokens"] = max_req
        lim["max_context_tokens"] = max_ctx
        lim["compact_threshold_ratio"] = ratio
        lim["keep_recent_turns"] = keep_n
        ctx.config_path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")
        if hasattr(ctx, "hot_reloader") and ctx.hot_reloader is not None:
            ctx.hot_reloader.mark_config_synced()
        ctx._notify_live_reload("config_reloaded")

        self._send_json(
            {
                "ok": True,
                "message": f"Saved token quota (Max Req={max_req:,}, Auto-Compress@{pct}%)",
                "token_usage": ctx.orchestrator.get_token_usage(),
            }
        )
        return True

    if path == "/api/config/flow":
        ok_v, err_v = validate_payload(body, FLOW_CONFIG_SCHEMA)
        if not ok_v:
            self._send_json({"ok": False, "code": "validation_error", "error": err_v}, status=422)
            return True
        f_mode, f_depth, f_prof = resolve_flow_profile(
            body.get("mode", ctx.orchestrator.config.flow.mode),
            body.get("depth", ctx.orchestrator.config.flow.depth),
        )
        f_timeout = max(30, min(600, int(body.get("request_timeout_seconds", ctx.orchestrator.config.flow.request_timeout_seconds))))
        ctx.orchestrator.config.flow.mode = f_mode
        ctx.orchestrator.config.flow.depth = f_depth
        ctx.orchestrator.config.flow.request_timeout_seconds = f_timeout

        data = yaml.safe_load(ctx.config_path.read_text(encoding="utf-8")) if ctx.config_path.exists() else {}
        if not isinstance(data, dict):
            data = {}
        fl = data.setdefault("flow", {})
        fl["mode"] = f_mode
        fl["depth"] = f_depth
        fl["request_timeout_seconds"] = f_timeout
        ctx.config_path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")
        if hasattr(ctx, "hot_reloader") and ctx.hot_reloader is not None:
            ctx.hot_reloader.mark_config_synced()
        ctx._notify_live_reload("config_reloaded")
        self._send_json({
            "ok": True,
            "message": f"Flow updated: mode={f_mode} · depth={f_depth} (max {f_prof['max_turns']} turns · timeout {f_timeout}s)",
            "flow": {"mode": f_mode, "depth": f_depth, "request_timeout_seconds": f_timeout},
        })
        return True

    if path == "/api/config/security":
        allow_read = bool(body.get("allow_external_read", ctx.orchestrator.config.security.allow_external_read))
        allow_write = bool(body.get("allow_external_write", ctx.orchestrator.config.security.allow_external_write))
        auto_shell = bool(body.get("auto_approve_shell", ctx.orchestrator.config.security.auto_approve_shell))
        data = yaml.safe_load(ctx.config_path.read_text(encoding="utf-8")) if ctx.config_path.exists() else {}
        if not isinstance(data, dict):
            data = {}
        sec = data.setdefault("security", {})
        sec["allow_external_read"] = allow_read
        sec["allow_external_write"] = allow_write
        sec["auto_approve_shell"] = auto_shell
        ctx.config_path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")
        ctx.reload_config()
        ctx.get_controller().set_auto_approve_shell(auto_shell)
        self._send_json({"ok": True, "message": "Security permissions updated & hot-reloaded!", "security": sec})
        return True

    if path == "/api/config/quick":
        prov = str(body.get("provider", "gemini_native")).strip()
        api_key = str(body.get("api_key", "")).strip()
        base_url = str(body.get("base_url", "")).strip()
        proto_type = str(body.get("protocol_type", "")).strip()
        model = str(body.get("model", "gemini-3.5-flash-lite")).strip()
        data = yaml.safe_load(ctx.config_path.read_text(encoding="utf-8")) if ctx.config_path.exists() else {}
        if not isinstance(data, dict):
            data = {}
        data["default_provider"] = prov
        p_entry = data.setdefault("providers", {}).setdefault(prov, {})
        if base_url:
            p_entry["base_url"] = base_url
        if proto_type:
            p_entry["type"] = proto_type
        if api_key:
            p_entry["api_key"] = api_key
        if model:
            for role_name in ("orchestrator", "architect", "coder", "qa_reviewer", "compressor"):
                data.setdefault("models", {}).setdefault(role_name, {})
                if isinstance(data["models"][role_name], dict):
                    data["models"][role_name]["provider"] = prov
                    data["models"][role_name]["model"] = model
                else:
                    data["models"][role_name] = {"provider": prov, "model": model}
        ctx.config_path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")
        ctx.reload_config()
        try:
            ctx.orchestrator.save_profile_model_preset(
                ctx.orchestrator.active_profile,
                {"provider": prov, "protocol_type": proto_type, "base_url": base_url, "api_key": api_key, "model": model},
                activate=False,
            )
        except Exception:
            pass
        self._send_json({"ok": True, "message": f"Saved API key and configured {prov}:{model}!"})
        return True

    if path == "/api/model":
        self._send_json({"message": ctx.orchestrator.set_role_model(str(body.get("role", "orchestrator")), str(body.get("spec", "")))})
        return True

    if path == "/api/plan":
        reply = ctx.orchestrator.plan_project(str(body.get("goal", "")))
        self._send_json({"reply": reply, "todo": ctx.orchestrator.get_todo_data()})
        return True

    if path == "/api/run":
        parallel = bool(body.get("parallel", False))
        if body.get("background"):
            job = ctx.start_background_job(
                "todo_loop",
                lambda: ctx.orchestrator.run_todo_loop(auto_approve=True, parallel=parallel),
            )
            self._send_json({"background": True, "job": job})
            return True
        res = ctx.orchestrator.run_todo_loop(auto_approve=True, parallel=parallel)
        self._send_json({"result": res, "todo": ctx.orchestrator.get_todo_data()})
        return True

    if path == "/api/knowledge-graph":
        msg = ctx.orchestrator.knowledge_graph.upsert_node(
            entity=str(body.get("entity", "")),
            kind=str(body.get("kind", "decision")),
            content=str(body.get("content", "")),
            source_message_id=str(body.get("source_message_id", "")),
        )
        self._send_json({"message": msg, "nodes": ctx.orchestrator.knowledge_graph.query(limit=20)})
        return True

    if path == "/api/virtual-ram/flush":
        msg = ctx.orchestrator.virtual_ram.hard_flush(body.get("scope"))
        self._send_json({"message": msg})
        return True

    if path == "/api/checkpoints":
        msg = ctx.orchestrator.checkpoint_manager.create_checkpoint(
            label=str(body.get("label") or "Manual Checkpoint")
        )
        self._send_json({"message": msg, "checkpoints": ctx.orchestrator.checkpoint_manager.list_checkpoints()})
        return True

    m_rb = re.match(r"^/api/checkpoints/([^/]+)/rollback$", path)
    if m_rb:
        msg = ctx.orchestrator.checkpoint_manager.rollback_checkpoint(unquote(m_rb.group(1)))
        self._send_json({"message": msg, "checkpoints": ctx.orchestrator.checkpoint_manager.list_checkpoints()})
        return True


    return False
