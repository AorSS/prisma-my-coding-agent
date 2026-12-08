"""Modular mixin part 01 for TunnelProxyManager."""

from __future__ import annotations

"""Universal Tunnel & Reverse Proxy Hub Manager for Prisma (Built-in + Standalone Companion)."""
import json
import os
import re
import shutil
import subprocess
import threading
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
import httpx
HOP_BY_HOP_HEADERS = {
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailers",
    "transfer-encoding",
    "upgrade",
    "host",
    "content-length",
    "content-encoding",
}
FATAL_TUNNEL_ERROR_PATTERNS = (
    "err_ngrok_334",
    "err_ngrok_108",
    "err_ngrok_4018",
    "already online",
    "invalid authtoken",
    "authentication failed",
    "usage of ngrok requires a verified account",
    "limited to 1 simultaneous ngrok agent",
)
RESERVED_BUILTIN_PREFIXES = ("/api/", "/static/", "/_hub/")

from src.channels.tunnel_parts.models import _is_fatal_tunnel_error, _port_matches_addr, ProxyRoute


class TunnelProxyManagerMixin01:
    def _to_dict(self) -> dict[str, Any]:
        return {
            "mode": self.mode,
            "provider": self.provider,
            "public_base_url": self.public_base_url,
            "cloudflared_token": self.cloudflared_token,
            "ngrok_domain": self.ngrok_domain,
            "ngrok_authtoken": self.ngrok_authtoken,
            "standalone_port": self.standalone_port,
            "prisma_port": self.prisma_port,
            "hide_prisma_web_on_hub": bool(self.hide_prisma_web_on_hub),
            "routes": [asdict(r) for r in self.routes],
        }

    def save(self) -> None:
        with self._lock:
            self.state_path.parent.mkdir(parents=True, exist_ok=True)
            self.state_path.write_text(
                json.dumps(self._to_dict(), ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            try:
                self._mtime = self.state_path.stat().st_mtime
            except OSError:
                pass

    def load(self, force: bool = False) -> None:
        with self._lock:
            if not self.state_path.exists():
                return
            try:
                mt = self.state_path.stat().st_mtime
                if not force and mt == self._mtime:
                    return
                data = json.loads(self.state_path.read_text(encoding="utf-8"))
                self._mtime = mt
            except Exception:
                return
            if not isinstance(data, dict):
                return
            self.mode = str(data.get("mode") or self.mode)
            self.provider = str(data.get("provider") or self.provider)
            self.public_base_url = str(data.get("public_base_url") or "").strip().rstrip("/")
            self.cloudflared_token = str(data.get("cloudflared_token") or "").strip()
            self.ngrok_domain = str(data.get("ngrok_domain") or "").strip()
            self.ngrok_authtoken = str(data.get("ngrok_authtoken") or "").strip()
            self.hide_prisma_web_on_hub = bool(data.get("hide_prisma_web_on_hub", False))
            try:
                self.standalone_port = int(data.get("standalone_port") or self.standalone_port)
            except (TypeError, ValueError):
                pass
            try:
                self.prisma_port = int(data.get("prisma_port") or self.prisma_port)
            except (TypeError, ValueError):
                pass
            loaded_routes: list[ProxyRoute] = []
            for raw in data.get("routes") or []:
                if not isinstance(raw, dict) or not raw.get("name") or not raw.get("target_url"):
                    continue
                loaded_routes.append(
                    ProxyRoute(
                        name=str(raw["name"]).strip(),
                        path_prefix=str(raw.get("path_prefix") or f"/proxy/{raw['name']}").strip(),
                        target_url=str(raw["target_url"]).strip().rstrip("/"),
                        strip_prefix=bool(raw.get("strip_prefix", True)),
                        enabled=bool(raw.get("enabled", True)),
                        description=str(raw.get("description") or "").strip(),
                    )
                )
            self.routes = loaded_routes

    def update_config(self, updates: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            self.load()
            if "mode" in updates and str(updates["mode"]).strip() in ("none", "builtin", "standalone", "external"):
                self.mode = str(updates["mode"]).strip()
            if "provider" in updates:
                _pv = str(updates["provider"]).strip()
                if _pv in (
                    "cloudflared_quick",
                    "cloudflared_token",
                    "cloudflare_named",
                    "ngrok",
                    "external",
                ):
                    self.provider = _pv
            if "public_base_url" in updates:
                self.public_base_url = str(updates["public_base_url"] or "").strip().rstrip("/")
            _raw_cf_tok = updates.get("cloudflared_token") if "cloudflared_token" in updates else updates.get("token")
            if ("cloudflared_token" in updates or "token" in updates) and _raw_cf_tok is not None:
                tok = str(_raw_cf_tok).strip()
                if tok and tok != "***":
                    self.cloudflared_token = tok
            if "ngrok_domain" in updates:
                self.ngrok_domain = str(updates["ngrok_domain"] or "").strip()
            if "ngrok_authtoken" in updates and updates["ngrok_authtoken"] is not None:
                ntok = str(updates["ngrok_authtoken"]).strip()
                if ntok != "***":
                    self.ngrok_authtoken = ntok
            if "standalone_port" in updates:
                try:
                    p = int(updates["standalone_port"])
                    if 1 <= p <= 65535:
                        self.standalone_port = p
                except (TypeError, ValueError):
                    pass
            if "hide_prisma_web_on_hub" in updates:
                self.hide_prisma_web_on_hub = bool(updates["hide_prisma_web_on_hub"])
            if "prisma_port" in updates:
                try:
                    p = int(updates["prisma_port"])
                    if 1 <= p <= 65535:
                        self.prisma_port = p
                except (TypeError, ValueError):
                    pass
            self.save()
            if "standalone_port" in updates or "prisma_port" in updates:
                from src.port_manager import save_runtime_ports
                save_runtime_ports(
                    web_port=self.prisma_port,
                    hub_port=self.standalone_port,
                    state_path=self.state_path.parent / "runtime_ports.json",
                )
            return self.get_status()

    def upsert_route(
        self,
        name: str,
        target_url: str,
        path_prefix: str = "",
        strip_prefix: bool = True,
        enabled: bool = True,
        description: str = "",
    ) -> tuple[bool, str, ProxyRoute | None]:
        clean_name = re.sub(r"[^a-zA-Z0-9_-]+", "", (name or "").strip())
        if not clean_name:
            return False, "กรุณาระบุชื่อ Route (ภาษาอังกฤษ/ตัวเลข เช่น n8n, app1)", None
        target = (target_url or "").strip().rstrip("/")
        if not (target.startswith("http://") or target.startswith("https://")):
            return False, "target_url ต้องขึ้นต้นด้วย http:// หรือ https:// (เช่น http://127.0.0.1:5678)", None
        pref = (path_prefix or f"/proxy/{clean_name}").strip()
        if not pref.startswith("/"):
            pref = "/" + pref
        if len(pref) > 1:
            pref = pref.rstrip("/")
        if pref == "/" or any(pref.startswith(res.rstrip("/")) for res in RESERVED_BUILTIN_PREFIXES):
            return False, f"path_prefix '{pref}' ชนกับเส้นทางระบบของ Prisma แนะนำให้ใช้ /proxy/{clean_name} หรือชื่ออื่น", None

        route = ProxyRoute(
            name=clean_name,
            path_prefix=pref,
            target_url=target,
            strip_prefix=bool(strip_prefix),
            enabled=bool(enabled),
            description=str(description or "").strip(),
        )
        with self._lock:
            self.load()
            replaced = False
            for idx, r in enumerate(self.routes):
                if r.name == clean_name:
                    self.routes[idx] = route
                    replaced = True
                    break
            if not replaced:
                self.routes.append(route)
            self.save()
        return True, f"บันทึก Reverse Proxy Route '{clean_name}' ({pref} -> {target}) แล้ว", route

    def delete_route(self, name: str) -> bool:
        with self._lock:
            self.load()
            before = len(self.routes)
            self.routes = [r for r in self.routes if r.name != name]
            if len(self.routes) != before:
                self.save()
                return True
            return False

    def match_route(self, raw_path_with_query: str) -> tuple[ProxyRoute, str] | None:
        """Match an incoming HTTP path against enabled reverse proxy routes (longest prefix wins)."""
        self.load()
        split = urlsplit(raw_path_with_query)
        req_path = split.path or "/"
        query = f"?{split.query}" if split.query else ""

        best: ProxyRoute | None = None
        best_len = -1
        for r in self.routes:
            if not r.enabled:
                continue
            pref = r.normalized_prefix()
            if req_path == pref or req_path.startswith(pref + "/"):
                if len(pref) > best_len:
                    best = r
                    best_len = len(pref)
        if best is None:
            return None

        pref = best.normalized_prefix()
        target_has_path = (urlsplit(best.target_url).path or "").strip("/") != ""
        if best.strip_prefix:
            suffix = req_path[len(pref):]
            if not suffix:
                suffix = "" if target_has_path else "/"
            elif not suffix.startswith("/"):
                suffix = "/" + suffix
        else:
            suffix = req_path
        full_target = f"{best.target_url.rstrip('/')}{suffix}{query}"
        return best, full_target

