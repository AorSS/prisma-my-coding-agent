"""Modular mixin part 04 for TunnelProxyManager."""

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


class TunnelProxyManagerMixin04:
    def stop_tunnel(self) -> tuple[bool, str]:
        with self._lock:
            self._watchdog_stop.set()
            self._watchdog_thread = None
            self._target_port_active = None
            self._fatal_error = False
            if self._proc is not None:
                try:
                    self._proc.terminate()
                    self._proc.wait(timeout=3.0)
                except Exception:
                    try:
                        self._proc.kill()
                    except Exception:
                        pass
                self._proc = None
            self._cf_connected = False
            self._live_url = ""
            # Also clean up any lingering cloudflared processes started in Named/Quick mode
            if self.provider in ("cloudflare_named", "cloudflared_token", "cloudflared_quick"):
                try:
                    pkill_bin = shutil.which("pkill")
                    if pkill_bin:
                        subprocess.run([pkill_bin, "-f", "cloudflared tunnel"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3.0)
                except Exception:
                    pass
            return True, "หยุด Tunnel และ Watchdog เรียบร้อยแล้ว"

    def check_standalone_health(self) -> dict[str, Any]:
        url = f"http://127.0.0.1:{self.standalone_port}/_hub/health"
        try:
            with httpx.Client(timeout=0.6) as c:
                r = c.get(url)
                if r.is_success:
                    return {"online": True, "url": f"http://127.0.0.1:{self.standalone_port}", "info": r.json()}
        except Exception:
            pass
        return {"online": False, "url": f"http://127.0.0.1:{self.standalone_port}", "info": {}}

    def test_route(self, name: str) -> dict[str, Any]:
        """Test a configured reverse proxy route against both local target and Standalone Hub."""
        self.load()
        route = next((r for r in self.routes if r.name == name), None)
        if route is None:
            return {"ok": False, "error": f"ไม่พบ Route ชื่อ '{name}'"}
        pref = route.normalized_prefix()
        result: dict[str, Any] = {
            "ok": False,
            "name": route.name,
            "prefix": pref,
            "target_url": route.target_url,
            "target_status": None,
            "hub_status": None,
            "latency_ms": 0,
        }
        t0 = time.time()
        try:
            with httpx.Client(timeout=3.0, follow_redirects=False) as c:
                r_tgt = c.get(route.target_url)
                result["target_status"] = r_tgt.status_code
        except Exception as exc:
            result["target_error"] = str(exc)[:140]
        hub = self.check_standalone_health()
        if hub["online"]:
            try:
                with httpx.Client(timeout=3.0, follow_redirects=False) as c:
                    r_hub = c.get(f"http://127.0.0.1:{self.standalone_port}{pref}")
                    result["hub_status"] = r_hub.status_code
            except Exception as exc:
                result["hub_error"] = str(exc)[:140]
        result["latency_ms"] = int((time.time() - t0) * 1000)
        result["ok"] = bool(
            (result["target_status"] is not None and result["target_status"] < 500)
            and (result["hub_status"] is None or result["hub_status"] < 500)
        )
        return result

    def get_status(self) -> dict[str, Any]:
        with self._lock:
            self.load()
            pub = self.active_public_url()
            enriched_routes: list[dict[str, Any]] = []
            for r in self.routes:
                pref = r.normalized_prefix()
                enriched_routes.append(
                    {
                        "name": r.name,
                        "path_prefix": pref,
                        "target_url": r.target_url,
                        "strip_prefix": r.strip_prefix,
                        "enabled": r.enabled,
                        "description": r.description,
                        "public_url": f"{pub}{pref}" if pub else pref,
                    }
                )
            standalone = self.check_standalone_health()
            expected_port = self.standalone_port if self.mode == "standalone" else self.prisma_port
            ngrok_live = self.inspect_ngrok_tunnels() if self.provider == "ngrok" else []
            ngrok_mismatch = False
            ngrok_mismatch_detail = ""
            if self.provider == "ngrok" and ngrok_live:
                if not any(_port_matches_addr(t["addr"], expected_port) for t in ngrok_live):
                    ngrok_mismatch = True
                    addrs = ", ".join(f"{t['public_url']} → {t['addr']}" for t in ngrok_live[:2])
                    ngrok_mismatch_detail = (
                        f"ngrok ที่รันอยู่บนเครื่องกำลังชี้ไปที่ {addrs} "
                        f"แต่โหมดปัจจุบันตั้งเป้าไว้ที่พอร์ต {expected_port} (เลยเปิด /prisma แล้วเจอ Not found!)"
                    )
            return {
                "mode": self.mode,
                "provider": self.provider,
                "public_base_url": self.public_base_url,
                "active_public_url": pub,
                "has_cloudflared_token": bool(self.cloudflared_token),
                "has_ngrok_authtoken": bool(self.ngrok_authtoken),
                "ngrok_domain": self.ngrok_domain,
                "standalone_port": self.standalone_port,
                "prisma_port": self.prisma_port,
                "hide_prisma_web_on_hub": bool(self.hide_prisma_web_on_hub),
                "tunnel_running": self.is_tunnel_running(),
                "cf_connected": bool(self._cf_connected and self.is_tunnel_running()),
                "health_state": (
                    "error"
                    if self._fatal_error
                    else (
                        "healthy"
                        if (self.is_tunnel_running() and (self._cf_connected or bool(self._live_url)))
                        else ("connecting" if self.is_tunnel_running() else ("healthy" if self.provider == "external" and bool(pub) else "stopped"))
                    )
                ),
                "provider_label": {
                    "cloudflare_named": "Cloudflare Named Tunnel",
                    "cloudflared_token": "Cloudflare Named Tunnel",
                    "cloudflared_quick": "Cloudflare Quick Tunnel",
                    "ngrok": "ngrok",
                    "external": "External / Custom Domain",
                }.get(self.provider, self.provider),
                "pid": (self._proc.pid if (self._proc is not None and self._proc.poll() is None) else None),
                "watchdog_active": bool(self._watchdog_thread is not None and self._watchdog_thread.is_alive() and not self._watchdog_stop.is_set()),
                "restart_count": self._restart_count,
                "last_restart_at": self._last_restart_at,
                "has_cloudflared": bool(shutil.which("cloudflared")),
                "external_cloudflared_running": (not self.is_tunnel_running()) and self._detect_external_cloudflared(),
                "has_ngrok": bool(shutil.which("ngrok")),
                "standalone_online": standalone["online"],
                "ngrok_live_tunnels": ngrok_live,
                "ngrok_port_mismatch": ngrok_mismatch,
                "ngrok_mismatch_detail": ngrok_mismatch_detail,
                "fatal_error": self._fatal_error,
                "last_error": self._last_error,
                "recent_logs": self._logs[-8:],
                "routes": enriched_routes,
            }

