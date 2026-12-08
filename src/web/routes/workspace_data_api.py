"""Sessions, rooms, profiles, skills, MCP, cron, tunnel, channels, config, and link-preview GET routes."""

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
from urllib.parse import parse_qs, unquote, urlparse

import yaml

from src.core.key_router import GLOBAL_KEY_ROUTER
from src.translators import list_translators
from src.web.middleware import apply_standard_security_headers
from src.web.template_engine import render_html_template


def handle_workspace_data_get(
    self: Any,
    ctx: Any,
    path: str,
    qs: dict[str, Any],
    *,
    STATIC_DIR: Path,
    SERVER_VERSION: str,
    PROJECT_ROOT: Path,
) -> bool:
    if path == "/api/sessions":
        prof = (qs.get("profile") or [""])[0] or None
        chan = (qs.get("channel") or [""])[0] or None
        q = (qs.get("q") or [""])[0] or None
        self._send_json(
            {
                "active_session_id": ctx.orchestrator.get_active_session_id(),
                "active_profile": ctx.orchestrator.active_profile,
                "sessions": ctx.orchestrator.list_sessions(profile_id=prof, channel=chan, query=q),
            }
        )
        return True

    if path == "/api/key-vault":
        prof = (qs.get("profile") or [""])[0].strip() or "__core__"
        self._send_json({
            "profile_id": prof,
            "keys": GLOBAL_KEY_ROUTER.list_keys(masked=True),
            "routing": GLOBAL_KEY_ROUTER.get_routing(prof),
            "stats": GLOBAL_KEY_ROUTER.get_stats(),
        })
        return True

    if path == "/api/sessions/search":
        q = (qs.get("q") or [""])[0]
        prof = (qs.get("profile") or [""])[0] or None
        chan = (qs.get("channel") or [""])[0] or None
        matches = ctx.orchestrator.session_manager.search_sessions(query=q, profile_id=prof, channel=chan)
        self._send_json({"query": q, "matches": matches})
        return True

    m_room_prompt = re.match(r"^/api/sessions/([^/]+)/prompt$", path)
    if m_room_prompt:
        from src.memory.room_prompt import read_room_prompt, read_room_prompt_assist_history
        sid = unquote(m_room_prompt.group(1))
        pid = str(ctx.orchestrator.active_profile or "prisma")
        if sid:
            try:
                sess = ctx.orchestrator.session_manager.load_session(sid, activate=False)
                if sess and sess.get("profile_id"):
                    pid = str(sess["profile_id"])
            except (OSError, ValueError, KeyError):
                pid = str(ctx.orchestrator.active_profile or 'prisma')
        info = read_room_prompt(ctx.orchestrator.memory_dir, sid, pid)
        assist_history = read_room_prompt_assist_history(ctx.orchestrator.memory_dir, sid, pid)
        self._send_json({"ok": True, **info, "assist_history": assist_history})
        return True

    m_export = re.match(r"^/api/sessions/([^/]+)/export$", path)
    if m_export:
        md = ctx.orchestrator.session_manager.export_session_markdown(unquote(m_export.group(1)))
        data = md.encode("utf-8")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/markdown; charset=utf-8")
        self.send_header("Content-Disposition", f'attachment; filename="{m_export.group(1)}.md"')
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
        return True

    m_prof_av_get = re.match(r"^/api/profiles/([^/]+)/avatar$", path)
    if m_prof_av_get:
        pname = urllib.parse.unquote(m_prof_av_get.group(1))
        av = ctx.orchestrator.get_profile_avatar(pname)
        if not av.get("has_image"):
            self._send_json(av)
            return True
        img_path = ctx.orchestrator.memory.get_agent_dir(av["profile_id"]) / av["image_file"]
        ext = img_path.suffix.lower().lstrip(".")
        ctype = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp", "gif": "image/gif"}.get(ext, "application/octet-stream")
        data_bytes = img_path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data_bytes)))
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
        self.end_headers()
        self.wfile.write(data_bytes)
        return True

    if path == "/api/voice/jobs":
        self._send_json({"ok": True, "jobs": ctx.voice_jobs.list_jobs(ctx)})
        return True

    if path == "/api/voice/webrtc/status":
        from src.web.webrtc_voice_bridge import WEBRTC_VOICE_BRIDGE
        self._send_json(WEBRTC_VOICE_BRIDGE.get_status())
        return True

    m_prof_voice_get = re.match(r"^/api/profiles/([^/]+)/voice$", path)
    if m_prof_voice_get:
        pname = urllib.parse.unquote(m_prof_voice_get.group(1))
        v_cfg = ctx.orchestrator.get_profile_voice_config(pname, mask_key=True)
        if isinstance(v_cfg, dict) and hasattr(ctx.orchestrator, "list_profile_models_for_capability"):
            has_vl = bool(ctx.orchestrator.list_profile_models_for_capability(pname, "voice_live"))
            v_cfg["has_voice_live_model"] = has_vl
            if has_vl:
                v_cfg["mode"] = "native_realtime"
        self._send_json({"ok": True, "voice": v_cfg})
        return True

    if path == "/api/rooms":
        self._send_json({"rooms": ctx.orchestrator.room_manager.list_rooms()})
        return True

    m_room_get = re.match(r"^/api/rooms/([^/]+)$", path)
    if m_room_get:
        rid = urllib.parse.unquote(m_room_get.group(1))
        room = ctx.orchestrator.room_manager.get_room(rid)
        if not room:
            self._send_json({"error": "Group room not found"}, status=404)
            return True
        self._send_json({"room": room})
        return True

    if path == "/api/profiles":
        self._send_json(
            {
                "active_profile": ctx.orchestrator.active_profile,
                "profiles": ctx.orchestrator.list_profiles(),
            }
        )
        return True

    m_prof_models_get = re.match(r"^/api/profiles/([^/]+)/models$", path)
    if m_prof_models_get:
        pname = unquote(m_prof_models_get.group(1)).strip().lower()
        self._send_json({"profile_id": pname, "saved_models": ctx.orchestrator.list_profile_saved_models(pname)})
        return True

    m_prof_cfg_get = re.match(r"^/api/profiles/([^/]+)/config$", path)
    if m_prof_cfg_get:
        pname = unquote(m_prof_cfg_get.group(1)).strip().lower()
        cpath = ctx.orchestrator.get_profile_config_path(pname)
        eff = ctx.orchestrator.get_profile_config(pname)
        rm = eff.models.for_role(pname)
        pcfg = eff.get_provider(rm.provider)
        self._send_json({
            "profile_id": pname,
            "has_override": cpath.exists(),
            "config_path": str(cpath.relative_to(ctx.orchestrator.memory_dir).as_posix()),
            "override_yaml": cpath.read_text(encoding="utf-8") if cpath.exists() else "",
            "saved_models": ctx.orchestrator.list_profile_saved_models(pname),
            "effective": {
                "provider": rm.provider,
                "model": rm.model,
                "protocol_type": pcfg.type,
                "base_url": pcfg.base_url,
                "max_request_tokens": eff.limits.max_request_tokens,
                "max_context_tokens": eff.limits.max_context_tokens,
                "compact_threshold_pct": int(round(eff.limits.compact_threshold_ratio * 100)),
                "keep_recent_turns": eff.limits.keep_recent_turns,
                "auto_self_improve": bool(getattr(eff.limits, "auto_self_improve", True)),
                "allow_external_read": eff.security.allow_external_read,
                "allow_external_write": eff.security.allow_external_write,
                "auto_approve_shell": eff.security.auto_approve_shell,
            },
        })
        return True

    if path == "/api/skills":
        prof_q = (qs.get("profile") or [""])[0].strip().lower() or ctx.orchestrator.active_profile
        sm = ctx.orchestrator.get_profile_skill_manager(prof_q)
        skills = [
            {
                "name": sk.name,
                "description": sk.description,
                "enabled": sk.enabled,
                "allowed_roles": sk.allowed_roles,
                "tags": sk.tags,
                "owner": getattr(sk, "owner", "base"),
                "raw_content": sk.path.read_text(encoding="utf-8", errors="replace"),
            }
            for sk in sm.discover(include_disabled=True)
        ]
        self._send_json({"profile_id": prof_q, "skills_dir": str(sm.skills_dir.name), "skills": skills})
        return True

    if path == "/api/mcp":
        self._send_json(
            {
                "servers": ctx.mcp_manager.list_servers(),
                "tools": [
                    {"name": t.qualified_name, "server": t.server_name, "description": t.description}
                    for t in ctx.mcp_manager.discovered_tools.values()
                ],
            }
        )
        return True

    if path == "/api/cron":
        prof = (qs.get("profile") or [""])[0] or None
        jobs = ctx.orchestrator.cron_manager.list_jobs(profile_id=prof)
        runs = ctx.orchestrator.cron_manager.read_recent_runs(prof or ctx.orchestrator.active_profile, limit=15)
        self._send_json({"jobs": jobs, "runs": runs})
        return True

    if path == "/api/tunnel":
        self._send_json(ctx.tunnel_manager.get_status())
        return True

    if path == "/api/system/docs":
        _whitelist = [
            ("README.md", "README", PROJECT_ROOT / "README.md"),
            ("USER_MANUAL.md", "User Manual", PROJECT_ROOT / "docs" / "USER_MANUAL.md"),
            ("MASTER_BLUEPRINT.md", "Master Blueprint", PROJECT_ROOT / "docs" / "MASTER_BLUEPRINT.md"),
            ("ARCHITECTURE.md", "Architecture", PROJECT_ROOT / "docs" / "ARCHITECTURE.md"),
            ("TOOLS_REFERENCE.md", "Tools Reference", PROJECT_ROOT / "docs" / "TOOLS_REFERENCE.md"),
            ("DEVELOPER_GUIDE.md", "Developer Guide", PROJECT_ROOT / "docs" / "DEVELOPER_GUIDE.md"),
            ("PROJECT_INDEX.md", "Project Index", PROJECT_ROOT / "docs" / "PROJECT_INDEX.md"),
            ("SECURITY.md", "Security", PROJECT_ROOT / "docs" / "SECURITY.md"),
            ("CONTRIBUTING.md", "Contributing", PROJECT_ROOT / "docs" / "CONTRIBUTING.md"),
            ("CHANGELOG.md", "Changelog", PROJECT_ROOT / "CHANGELOG.md"),
            ("LICENSE", "MIT License", PROJECT_ROOT / "LICENSE"),
        ]
        by_id = {doc_id: (label, fp) for doc_id, label, fp in _whitelist}
        req_id = ((qs.get("name") or [""])[0] or "README.md").strip()
        if req_id not in by_id:
            req_id = "README.md"
        sel_label, sel_fp = by_id[req_id]
        content = sel_fp.read_text(encoding="utf-8", errors="replace") if sel_fp.exists() else ""
        self._send_json(
            {
                "version": SERVER_VERSION,
                "selected": req_id,
                "title": sel_label,
                "content": content,
                "docs": [{"id": d_id, "title": lbl, "exists": fp.exists()} for d_id, lbl, fp in _whitelist],
            }
        )
        return True

    if path == "/api/system/auto-update":
        self._send_json(ctx.cloud_updater.get_status())
        return True

    if path == "/api/autostart":
        st_as = ctx.autostart.get_full_status()
        cur_lim = ctx.orchestrator.config.limits
        st_as["evolution"] = {
            "profile": ctx.orchestrator.active_profile,
            "self_evolution_mode": getattr(cur_lim, "self_evolution_mode", "prompt"),
            "self_evolution_interval": getattr(cur_lim, "self_evolution_interval", 3),
            "group_room_evolution": getattr(cur_lim, "group_room_evolution", "speaker_only"),
        }
        self._send_json(st_as)
        return True

    if path == "/api/channels":
        self._send_json({"channels": ctx.bot_bridge.list_channels()})
        return True

    if path == "/api/config":
        raw_yaml = ctx.config_path.read_text(encoding="utf-8") if ctx.config_path.exists() else ""
        self._send_json(
            {
                "config_yaml": raw_yaml,
                "providers": list(ctx.orchestrator.config.providers.keys()),
                "default_provider": ctx.orchestrator.config.default_provider,
                "timezone": getattr(ctx.orchestrator.config, "timezone", "Asia/Bangkok"),
                "translators": list_translators(),
                "provider_details": {
                    k: {"type": v.type, "base_url": v.base_url}
                    for k, v in ctx.orchestrator.config.providers.items()
                },
                "models": {
                    r: ctx.orchestrator.config.models.for_role(r).display_name
                    for r in ("orchestrator", "architect", "coder", "qa_reviewer", "compressor")
                },
                "security": {
                    "allow_external_read": ctx.orchestrator.config.security.allow_external_read,
                    "allow_external_write": ctx.orchestrator.config.security.allow_external_write,
                    "auto_approve_shell": ctx.orchestrator.config.security.auto_approve_shell,
                },
                "flow": {
                    "mode": ctx.orchestrator.config.flow.mode,
                    "depth": ctx.orchestrator.config.flow.depth,
                    "request_timeout_seconds": ctx.orchestrator.config.flow.request_timeout_seconds,
                },
            }
        )
        return True

    if path == "/api/link-preview":
        raw_url = str((qs.get("url") or [""])[0]).strip()
        if not (raw_url.startswith("http://") or raw_url.startswith("https://")):
            self._send_json({"ok": False, "error": "Invalid URL"}, status=400)
            return True
        try:
            import ipaddress, socket
            u_parts = urlparse(raw_url)
            host = (u_parts.hostname or "").strip().lower()
            if not host or host in ("localhost", "127.0.0.1", "0.0.0.0", "::1") or host.endswith(".local"):
                self._send_json({"ok": False, "error": "Local/private host blocked"}, status=400)
                return True
            try:
                ip_obj = ipaddress.ip_address(socket.gethostbyname(host))
                if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local:
                    self._send_json({"ok": False, "error": "Private IP blocked"}, status=400)
                    return True
            except Exception:
                pass
            cache = getattr(ctx, "_link_preview_cache", None)
            if cache is None:
                cache = {}
                ctx._link_preview_cache = cache
            if raw_url in cache:
                self._send_json(cache[raw_url])
                return True
            import httpx as _hx
            with _hx.Client(timeout=4.5, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0 PrismaLinkPreview/1.0"}) as hc:
                hr = hc.get(raw_url)
                ct = (hr.headers.get("content-type") or "").lower()
                if not hr.is_success or "text/html" not in ct:
                    self._send_json({"ok": False, "url": raw_url})
                    return True
                snippet = hr.text[:65000]
            def _meta(prop: str) -> str:
                m1 = re.search(rf'<meta[^>]+(?:property|name)=["\']{re.escape(prop)}["\'][^>]+content=["\']([^"\']+)["\']', snippet, re.I)
                if m1:
                    return m1.group(1).strip()
                m2 = re.search(rf'<meta[^>]+content=["\']([^"\']+)["\'][^>]+(?:property|name)=["\']{re.escape(prop)}["\']', snippet, re.I)
                return m2.group(1).strip() if m2 else ""
            m_title = re.search(r"<title[^>]*>(.*?)</title>", snippet, re.I | re.S)
            title = _meta("og:title") or _meta("twitter:title") or (re.sub(r"\s+", " ", m_title.group(1)).strip() if m_title else host)
            desc = _meta("og:description") or _meta("twitter:description") or _meta("description")
            img = _meta("og:image") or _meta("twitter:image")
            site = _meta("og:site_name") or host
            res_lp = {"ok": True, "url": raw_url, "title": title[:160], "description": desc[:260], "image": img[:500], "site_name": site[:80]}
            if len(cache) > 120:
                cache.clear()
            cache[raw_url] = res_lp
            self._send_json(res_lp)
        except Exception:
            self._send_json({"ok": False, "url": raw_url})
        return True


    return False
