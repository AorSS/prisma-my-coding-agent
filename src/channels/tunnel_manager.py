"""Universal Tunnel & Reverse Proxy Hub Manager for Prisma (Built-in + Standalone Companion)."""
from __future__ import annotations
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
from src.channels.tunnel_parts.route_store import TunnelProxyManagerMixin01
from src.channels.tunnel_parts.proxy_and_detection import TunnelProxyManagerMixin02
from src.channels.tunnel_parts.tunnel_watchdog import TunnelProxyManagerMixin03
from src.channels.tunnel_parts.tunnel_status import TunnelProxyManagerMixin04


class TunnelProxyManager(TunnelProxyManagerMixin01, TunnelProxyManagerMixin02, TunnelProxyManagerMixin03, TunnelProxyManagerMixin04):
    """Manages reverse proxy routes (for Prisma + any unrelated local apps) and optional cloudflared/ngrok tunnels."""

    def __init__(self, state_path: str | Path, prisma_port: int = 8765) -> None:
        self.state_path = Path(state_path)
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._mtime: float = 0.0
        self._proc: subprocess.Popen[str] | None = None
        self._live_url: str = ""
        self._cf_connected: bool = False
        self._last_error: str = ""
        self._fatal_error: bool = False
        self._logs: list[str] = []
        self._watchdog_stop = threading.Event()
        self._watchdog_thread: threading.Thread | None = None
        self._target_port_active: int | None = None
        self._restart_count: int = 0
        self._last_restart_at: str = ""
        self.on_url_change: Any = None

        self.mode: str = "none"                  # none | builtin | standalone | external
        self.provider: str = "cloudflared_quick" # cloudflared_quick | cloudflared_token | ngrok | external
        self.public_base_url: str = ""
        self.cloudflared_token: str = ""
        self.ngrok_domain: str = ""
        self.ngrok_authtoken: str = ""
        self.standalone_port: int = 8000
        self.prisma_port: int = int(prisma_port or 8765)
        self.hide_prisma_web_on_hub: bool = False
        self.routes: list[ProxyRoute] = []
        self.load()

