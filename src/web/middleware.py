"""Standardized HTTP security headers (including CSP) and JSON error response helpers."""

from __future__ import annotations

import json
from typing import Any, Callable

# Runtime-compatible CSP (allows CDN icons/fonts/charts and inline styles used by current Web UI)
DEFAULT_CSP = (
    "default-src 'self' https: data: blob:; "
    "script-src 'self' 'unsafe-inline' 'unsafe-eval' https://cdn.tailwindcss.com https://cdn.jsdelivr.net; "
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com https://cdn.jsdelivr.net; "
    "font-src 'self' data: https://fonts.gstatic.com https://cdn.jsdelivr.net; "
    "img-src 'self' data: blob: https: http:; "
    "connect-src 'self' ws: wss: https: http:; "
    "frame-ancestors 'self';"
)

# Strict CSP for compiled React + Vite SPA deployments (zero unsafe-inline scripts)
STRICT_CSP = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob:; "
    "connect-src 'self' ws: wss:; "
    "frame-ancestors 'none';"
)

SECURITY_HEADERS: dict[str, str] = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "SAMEORIGIN",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), geolocation=()",
    "X-XSS-Protection": "0",
    "Content-Security-Policy": DEFAULT_CSP,
}

STANDARD_SECURITY_HEADERS = SECURITY_HEADERS


def apply_standard_security_headers(send_header_fn: Callable[[str, str], None], *, strict_csp: bool = False) -> None:
    """Attach standard HTTP security headers via BaseHTTPRequestHandler.send_header."""
    for key, value in SECURITY_HEADERS.items():
        if key == "Content-Security-Policy" and strict_csp:
            send_header_fn(key, STRICT_CSP)
        else:
            send_header_fn(key, value)


def build_error_payload(message: str, *, code: str = "error", request_id: str = "") -> bytes:
    """Serialize a standardized JSON error payload."""
    payload: dict[str, Any] = {"ok": False, "error": message, "code": code}
    if request_id:
        payload["request_id"] = request_id
    return json.dumps(payload, ensure_ascii=False).encode("utf-8")
