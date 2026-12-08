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


def _is_fatal_tunnel_error(text: str) -> bool:
    low = (text or "").lower()
    return any(p in low for p in FATAL_TUNNEL_ERROR_PATTERNS)


def _port_matches_addr(addr: str, port: int) -> bool:
    s = (addr or "").strip().lower()
    if not s:
        return False
    p = str(int(port))
    return s.endswith(f":{p}") or s == p or f":{p}/" in s


@dataclass
class ProxyRoute:
    name: str
    path_prefix: str                    # e.g. "/proxy/n8n" or "/hermes"
    target_url: str                     # e.g. "http://127.0.0.1:5678"
    strip_prefix: bool = True           # strip path_prefix before forwarding to target
    enabled: bool = True
    description: str = ""

    def normalized_prefix(self) -> str:
        p = (self.path_prefix or "").strip()
        if not p.startswith("/"):
            p = "/" + p
        if len(p) > 1:
            p = p.rstrip("/")
        return p

