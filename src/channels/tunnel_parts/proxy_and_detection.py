"""Modular mixin part 02 for TunnelProxyManager."""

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


class TunnelProxyManagerMixin02:
    @staticmethod
    def forward_http(
        method: str,
        target_url: str,
        headers: dict[str, str],
        body: bytes = b"",
        client_ip: str = "127.0.0.1",
        orig_host: str = "",
        timeout: float = 60.0,
    ) -> tuple[int, list[tuple[str, str]], bytes]:
        """Forward an HTTP request cleanly to a local/upstream service."""
        fwd_headers: dict[str, str] = {}
        for k, v in headers.items():
            if k.lower() in HOP_BY_HOP_HEADERS:
                continue
            fwd_headers[k] = v
        fwd_headers["X-Forwarded-For"] = (
            f"{fwd_headers['X-Forwarded-For']}, {client_ip}"
            if "X-Forwarded-For" in fwd_headers
            else client_ip
        )
        if orig_host:
            fwd_headers.setdefault("X-Forwarded-Host", orig_host)
        fwd_headers.setdefault("X-Forwarded-Proto", "https")

        try:
            with httpx.Client(timeout=timeout, follow_redirects=False) as client:
                resp = client.request(
                    method=method.upper(),
                    url=target_url,
                    headers=fwd_headers,
                    content=body if body else None,
                )
            out_headers: list[tuple[str, str]] = []
            for k, v in resp.headers.items():
                if k.lower() in HOP_BY_HOP_HEADERS:
                    continue
                out_headers.append((k, v))
            return resp.status_code, out_headers, resp.content
        except Exception as exc:
            err_body = json.dumps(
                {
                    "ok": False,
                    "error": f"Reverse Proxy upstream unreachable ({target_url}): {exc}",
                },
                ensure_ascii=False,
            ).encode("utf-8")
            return 502, [("Content-Type", "application/json; charset=utf-8")], err_body

    @staticmethod
    def _detect_external_cloudflared() -> bool:
        try:
            pgrep = shutil.which("pgrep")
            if not pgrep:
                return False
            r = subprocess.run([pgrep, "-x", "cloudflared"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=1.5)
            return r.returncode == 0
        except Exception:
            return False

    def is_tunnel_running(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    def active_public_url(self) -> str:
        if self._live_url:
            return self._live_url.rstrip("/")
        if self.public_base_url:
            return self.public_base_url.rstrip("/")
        if self.provider == "ngrok" and self.ngrok_domain:
            dom = self.ngrok_domain.strip()
            return dom if dom.startswith("https://") else f"https://{dom}"
        return ""

    @staticmethod
    def inspect_ngrok_tunnels() -> list[dict[str, str]]:
        """Query local ngrok agent API (127.0.0.1:4040) to inspect live public URLs and target ports."""
        tunnels: list[dict[str, str]] = []
        try:
            with httpx.Client(timeout=0.6) as c:
                r = c.get("http://127.0.0.1:4040/api/tunnels")
                if r.is_success:
                    for t in r.json().get("tunnels") or []:
                        pu = str(t.get("public_url") or "").strip().rstrip("/")
                        addr = str((t.get("config") or {}).get("addr") or "").strip()
                        if pu:
                            tunnels.append({"public_url": pu, "addr": addr})
        except Exception:
            pass
        return tunnels

    @staticmethod
    def _terminate_existing_ngrok() -> None:
        """Stop any stray ngrok agent process when user explicitly requests replace_existing=True."""
        try:
            if os.name == "nt":
                subprocess.run(["taskkill", "/F", "/IM", "ngrok.exe"], capture_output=True, timeout=5)
            else:
                subprocess.run(["pkill", "-x", "ngrok"], capture_output=True, timeout=5)
            time.sleep(1.0)
        except Exception:
            pass

