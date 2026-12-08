"""Web UI Session Authentication (HMAC-SHA256 Signed Cookies) & CSRF Protection."""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import time
from http.cookies import SimpleCookie
from typing import Any

COOKIE_NAME = "prisma_session"
CSRF_HEADER = "X-CSRF-Token"


class WebSessionAuth:
    """Optional session-cookie authentication + CSRF token guard for Prisma Web UI.

    Enabled automatically when `PRISMA_WEB_PASSWORD` env var (or explicit `password`) is set.
    Localhost-only setups without a configured password remain open for zero-friction dev UX.
    """

    def __init__(self, password: str | None = None, secret_key: str | None = None, ttl_seconds: int = 86400 * 7) -> None:
        self._password = (password if password is not None else os.environ.get("PRISMA_WEB_PASSWORD", "")).strip()
        self._secret = (secret_key or os.environ.get("PRISMA_SESSION_SECRET") or secrets.token_hex(32)).encode("utf-8")
        self.ttl_seconds = max(300, int(ttl_seconds))

    @property
    def enabled(self) -> bool:
        return bool(self._password)

    def verify_password(self, candidate: str) -> bool:
        if not self.enabled:
            return True
        return hmac.compare_digest(self._password.encode("utf-8"), (candidate or "").encode("utf-8"))

    def _sign(self, payload: str) -> str:
        return hmac.new(self._secret, payload.encode("utf-8"), hashlib.sha256).hexdigest()

    def create_session(self, user: str = "admin") -> tuple[str, str]:
        """Create a signed session token and paired CSRF token."""
        exp = int(time.time()) + self.ttl_seconds
        nonce = secrets.token_hex(12)
        csrf = secrets.token_hex(16)
        payload = f"{user}|{exp}|{nonce}|{csrf}"
        sig = self._sign(payload)
        return f"{payload}|{sig}", csrf

    def verify_session_token(self, token: str) -> dict[str, Any] | None:
        """Verify HMAC signature and expiry. Returns session dict or None."""
        if not token:
            return None
        parts = token.split("|")
        if len(parts) != 5:
            return None
        user, exp_s, nonce, csrf, sig = parts
        payload = f"{user}|{exp_s}|{nonce}|{csrf}"
        expected = self._sign(payload)
        if not hmac.compare_digest(sig, expected):
            return None
        try:
            exp = int(exp_s)
        except ValueError:
            return None
        if exp < int(time.time()):
            return None
        return {"user": user, "exp": exp, "csrf": csrf}

    def verify_csrf(self, session_token: str, csrf_header_value: str) -> bool:
        """Validate CSRF header against the signed session token."""
        if not self.enabled:
            return True
        sess = self.verify_session_token(session_token)
        if not sess:
            return False
        return hmac.compare_digest(str(sess["csrf"]), str(csrf_header_value or ""))

    def extract_cookie_token(self, cookie_header: str) -> str:
        if not cookie_header:
            return ""
        c = SimpleCookie()
        try:
            c.load(cookie_header)
        except Exception:
            return ""
        morsel = c.get(COOKIE_NAME)
        return morsel.value if morsel else ""

    def build_set_cookie_header(self, token: str, *, secure: bool = False) -> str:
        parts = [f"{COOKIE_NAME}={token}", "Path=/", "HttpOnly", "SameSite=Lax", f"Max-Age={self.ttl_seconds}"]
        if secure:
            parts.append("Secure")
        return "; ".join(parts)

    def build_clear_cookie_header(self) -> str:
        return f"{COOKIE_NAME}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0"
