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


def handle_put(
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

        m_sess_prompt = re.match(r"^/api/sessions/([^/]+)/prompt$", path)
        if m_sess_prompt:
            from src.memory.room_prompt import write_room_prompt
            sid = unquote(m_sess_prompt.group(1))
            pid = str(body.get("profile_id") or ctx.orchestrator.active_profile or "prisma")
            if not body.get("profile_id") and sid:
                try:
                    sess = ctx.orchestrator.session_manager.load_session(sid, activate=False)
                    if sess and sess.get("profile_id"):
                        pid = str(sess["profile_id"])
                except (OSError, ValueError, KeyError):
                    pid = str(ctx.orchestrator.active_profile or "prisma")
            content = str(body.get("content") or "")
            mode = str(body.get("mode") or "replace")
            info = write_room_prompt(ctx.orchestrator.memory_dir, sid, content=content, profile_id=pid, mode=mode)
            ctx._notify_live_reload("state_updated")
            self._send_json({"ok": True, **info})
            return

        if path == "/api/core/config":
            updated_cfg = ctx.core_api.update_config(body if isinstance(body, dict) else {})
            self._send_json({"ok": True, "core_api": updated_cfg})
            return

        m_room_del = re.match(r"^/api/rooms/([^/]+)$", path)
        if m_room_del:
            rid = urllib.parse.unquote(m_room_del.group(1))
            ok = ctx.orchestrator.room_manager.delete_room(rid)
            self._send_json({"ok": ok, "rooms": ctx.orchestrator.room_manager.list_rooms()})
            return

        m_prof = re.match(r"^/api/profiles/([^/]+)$", path)
        if m_prof:
            name = re.sub(r"[^a-zA-Z0-9_-]+", "", unquote(m_prof.group(1)))
            (ctx.profiles_dir / f"{name}.md").write_text(str(body.get("content", "")).strip() + "\n", encoding="utf-8")
            self._send_json({"ok": True, "profile": name})
            return

        m_prof_mod_caps = re.match(r"^/api/profiles/([^/]+)/models/capabilities$", path)
        if m_prof_mod_caps:
            pname = unquote(m_prof_mod_caps.group(1)).strip().lower()
            preset_id = str(body.get("id") or "").strip()
            caps = list(body.get("capabilities") or [])
            kids = body.get("key_ids")
            updated = ctx.orchestrator.update_profile_model_capabilities(pname, preset_id, caps, key_ids=kids)
            ctx._notify_live_reload("config_reloaded")
            self._send_json({
                "ok": True,
                "model": updated,
                "saved_models": ctx.orchestrator.list_profile_saved_models(pname),
            })
            return

        m_prof_voice_put = re.match(r"^/api/profiles/([^/]+)/voice$", path)
        if m_prof_voice_put:
            pname = urllib.parse.unquote(m_prof_voice_put.group(1))
            saved_v = ctx.orchestrator.save_profile_voice_config(pname, body)
            self._send_json({"ok": True, "voice": saved_v})
            return

        m_prof_cfg_put = re.match(r"^/api/profiles/([^/]+)/config$", path)
        if m_prof_cfg_put:
            pname = unquote(m_prof_cfg_put.group(1)).strip().lower()
            if "config_yaml" in body and body["config_yaml"] is not None:
                parsed_ov = yaml.safe_load(str(body["config_yaml"])) or {}
                if not isinstance(parsed_ov, dict):
                    raise ValueError("Profile config YAML must be a mapping.")
                ctx.orchestrator.save_profile_config_override(pname, parsed_ov, merge=False)
            else:
                ov: dict[str, Any] = {}
                prov = str(body.get("provider") or "").strip()
                model = str(body.get("model") or "").strip()
                raw_caps = body.get("capabilities")
                _activate_chat = (not isinstance(raw_caps, list)) or ("chat" in [str(c).strip().lower() for c in raw_caps])
                if prov:
                    if _activate_chat:
                        ov["default_provider"] = prov
                    p_ent: dict[str, Any] = {}
                    if body.get("base_url"):
                        p_ent["base_url"] = str(body["base_url"]).strip()
                    if body.get("protocol_type"):
                        p_ent["type"] = str(body["protocol_type"]).strip()
                    if body.get("api_key"):
                        p_ent["api_key"] = str(body["api_key"]).strip()
                    if p_ent:
                        ov.setdefault("providers", {})[prov] = p_ent
                if (model or prov) and _activate_chat:
                    rm_cur = ctx.orchestrator.get_profile_config(pname).models.for_role(pname)
                    ov.setdefault("models", {})["orchestrator"] = {
                        "provider": prov or rm_cur.provider,
                        "model": model or rm_cur.model,
                    }
                lim_ov: dict[str, Any] = {}
                if body.get("max_request_tokens") is not None:
                    lim_ov["max_request_tokens"] = max(1000, int(body["max_request_tokens"]))
                if body.get("max_context_tokens") is not None:
                    lim_ov["max_context_tokens"] = max(1000, int(body["max_context_tokens"]))
                if body.get("compact_threshold_pct") is not None:
                    lim_ov["compact_threshold_ratio"] = round(max(30, min(95, int(body["compact_threshold_pct"]))) / 100.0, 2)
                if body.get("keep_recent_turns") is not None:
                    lim_ov["keep_recent_turns"] = max(1, min(20, int(body["keep_recent_turns"])))
                if body.get("auto_self_improve") is not None:
                    lim_ov["auto_self_improve"] = bool(body["auto_self_improve"])
                if lim_ov:
                    ov["limits"] = lim_ov
                sec_ov: dict[str, Any] = {}
                for sk_k in ("allow_external_read", "allow_external_write", "auto_approve_shell"):
                    if body.get(sk_k) is not None:
                        sec_ov[sk_k] = bool(body[sk_k])
                if sec_ov:
                    ov["security"] = sec_ov
                ctx.orchestrator.save_profile_config_override(pname, ov, merge=True)
                if model or prov:
                    preset_payload = dict(body)
                    raw_ak = str(body.get("api_key") or "").strip()
                    if raw_ak:
                        from src.core.key_router import GLOBAL_KEY_ROUTER
                        existing_k = next(
                            (k for k in GLOBAL_KEY_ROUTER.list_keys(masked=False)
                             if str(k.get("api_key") or "").strip() == raw_ak and str(k.get("provider") or "") == prov),
                            None,
                        )
                        if not existing_k:
                            k_lbl = str(body.get("key_name") or body.get("label") or f"{prov}:{model}").strip()
                            existing_k = GLOBAL_KEY_ROUTER.upsert_key({
                                "name": k_lbl,
                                "provider": prov,
                                "api_key": raw_ak,
                                "base_url": str(body.get("base_url") or "").strip(),
                            })
                        if existing_k and existing_k.get("id"):
                            kids = [str(x).strip() for x in (preset_payload.get("key_ids") or []) if str(x).strip()]
                            if existing_k["id"] not in kids:
                                kids.append(existing_k["id"])
                            preset_payload["key_ids"] = kids
                    saved_preset = ctx.orchestrator.save_profile_model_preset(pname, preset_payload, activate=False, require_label=bool(body.get("require_label", False)))
                else:
                    saved_preset = None
            ctx._notify_live_reload("config_reloaded")
            _msg_out = f"Saved profile settings for @{pname} (isolated from Core)" if _activate_chat else f"Added model {(saved_preset or {}).get('label') or model or prov} to @{pname} library"
            self._send_json({
                "ok": True,
                "profile_id": pname,
                "activated_chat": _activate_chat,
                "saved_models": ctx.orchestrator.list_profile_saved_models(pname),
                "message": _msg_out,
            })
            return

        m_skill = re.match(r"^/api/skills/([^/]+)$", path)
        if m_skill:
            slug = re.sub(r"[^a-zA-Z0-9_-]+", "", unquote(m_skill.group(1)))
            prof_t = str(body.get("profile_id") or ctx.orchestrator.active_profile).strip().lower()
            sm_t = ctx.orchestrator.get_profile_skill_manager(prof_t)
            target = sm_t.skills_dir / slug / "SKILL.md"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(str(body.get("raw_content", "")).strip() + "\n", encoding="utf-8")
            self._send_json({"ok": True, "skill": slug, "profile_id": prof_t})
            return

        if path == "/api/tunnel":
            st = ctx.tunnel_manager.update_config(body)
            self._send_json({"ok": True, "status": st})
            return

        if path == "/api/autostart":
            flags = ctx.autostart.update_flags(body)
            self._send_json({"ok": True, "status": ctx.autostart.get_full_status(), "flags": flags})
            return

        if path == "/api/evolution-config":
            prof = str(body.get("profile") or ctx.orchestrator.active_profile).strip()
            em = str(body.get("self_evolution_mode") or "prompt").strip().lower()
            if em not in ("off", "prompt", "background"):
                em = "prompt"
            ei = max(1, int(body.get("self_evolution_interval") or 3))
            eg = str(body.get("group_room_evolution") or "speaker_only").strip().lower()
            if eg not in ("speaker_only", "off"):
                eg = "speaker_only"
            ctx.orchestrator.save_profile_config(
                prof,
                {"limits": {"self_evolution_mode": em, "self_evolution_interval": ei, "group_room_evolution": eg}},
            )
            ctx.orchestrator.config = ctx.orchestrator.get_profile_config(ctx.orchestrator.active_profile)
            ctx.orchestrator.memory.config = ctx.orchestrator.config
            ctx.orchestrator.agent.config = ctx.orchestrator.config
            self._send_json({"ok": True, "profile": prof, "self_evolution_mode": em, "self_evolution_interval": ei, "group_room_evolution": eg})
            return

        m_chan = re.match(r"^/api/channels/([^/]+)$", path)
        if m_chan:
            cname = re.sub(r"[^a-zA-Z0-9_-]+", "", unquote(m_chan.group(1)))
            ch_updates = dict(body)
            if not (ch_updates.get("default_role") or "").strip():
                existing_c = ctx.bot_bridge.channels.get(cname)
                ch_updates["default_role"] = (existing_c.default_role if existing_c else ctx.orchestrator.active_profile)
            if (ch_updates.get("bot_token") or "").strip():
                ch_updates["bot_token"] = str(ch_updates["bot_token"]).strip()
                ch_updates["bot_token_env"] = ""
            updated_ch = ctx.bot_bridge.update_channel(cname, ch_updates)
            if updated_ch.type == "telegram" and updated_ch.enabled:
                conflicts = ctx.bot_bridge.find_token_conflicts(cname, updated_ch.resolved_token())
                if conflicts:
                    c_txt = ", ".join(f"{c['channel']} (@{c['default_role']})" for c in conflicts)
                    self._send_json(
                        {
                            "ok": False,
                            "error": f"Token conflicts with another active channel ({c_txt}) — 1 Telegram bot can only bind to 1 profile",
                            "channels": ctx.bot_bridge.list_channels(),
                        },
                        status=409,
                    )
                    return
            ctx.persist_yaml_section(
                "channels",
                cname,
                {
                    "type": updated_ch.type,
                    "enabled": updated_ch.enabled,
                    "bot_token": updated_ch.bot_token,
                    "bot_token_env": updated_ch.bot_token_env,
                    "channel_secret": updated_ch.channel_secret,
                    "verify_token": updated_ch.verify_token,
                    "default_role": updated_ch.default_role,
                    "mode": updated_ch.mode,
                    "public_base_url": updated_ch.public_base_url,
                },
            )
            poll_msg = ""
            if updated_ch.type == "telegram":
                if updated_ch.enabled and (updated_ch.mode or "polling").lower() == "polling":
                    _, poll_msg = ctx.bot_bridge.start_telegram_polling(cname)
                else:
                    ctx.bot_bridge.stop_telegram_polling(cname)
                    if updated_ch.enabled:
                        threading.Thread(target=ctx.bot_bridge.register_telegram_commands, args=(cname,), daemon=True).start()
            self._send_json({"ok": True, "message": poll_msg, "channels": ctx.bot_bridge.list_channels()})
            return

        if path == "/api/config":
            yaml_text = str(body.get("config_yaml", ""))
            parsed_yaml = yaml.safe_load(yaml_text)
            if not isinstance(parsed_yaml, dict):
                raise ValueError("config.yaml must be a valid YAML mapping.")
            ctx.config_path.write_text(yaml_text, encoding="utf-8")
            ctx.reload_config()
            self._send_json({"ok": True, "message": "Saved config.yaml and hot-reloaded."})
            return

        self._send_json({"error": "Not found"}, status=404)
    except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
        return
    except PayloadValidationError:
        raise
    except Exception as exc:
        self._send_json({"error": str(exc)}, status=400)


