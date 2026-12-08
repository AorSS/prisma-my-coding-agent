"""Security utilities: Rate Limiter, Path Traversal Guard, Secret Masking & Input Validation."""

from __future__ import annotations

import re
import threading
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Any

MAX_JSON_BODY_BYTES = 10 * 1024 * 1024  # 10 MB hard ceiling


class RateLimiter:
    """Thread-safe sliding-window rate limiter keyed by client IP."""

    def __init__(self, max_requests: int = 240, window_seconds: float = 60.0) -> None:
        self.max_requests = max(1, int(max_requests))
        self.window_seconds = max(1.0, float(window_seconds))
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str) -> tuple[bool, int]:
        """Check whether `key` is within rate limit. Returns (allowed, retry_after_sec)."""
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            q = self._hits[key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= self.max_requests:
                retry_after = max(1, int(self.window_seconds - (now - q[0])))
                return False, retry_after
            q.append(now)
            return True, 0


def safe_resolve_path(base_dir: Path, relative_path: str) -> Path:
    """Resolve `relative_path` inside `base_dir`, blocking traversal (`..`) and null bytes."""
    if "\x00" in relative_path:
        raise ValueError("Null byte detected in path")
    clean_rel = relative_path.lstrip("/\\")
    base_resolved = base_dir.resolve()
    target = (base_resolved / clean_rel).resolve()
    try:
        target.relative_to(base_resolved)
    except ValueError as exc:
        raise ValueError(f"Path traversal blocked: {relative_path}") from exc
    return target


def sanitize_filename(name: str, fallback: str = "file") -> str:
    """Sanitize an uploaded or user-supplied filename."""
    cleaned = re.sub(r"[^a-zA-Z0-9._-]+", "_", (name or "").strip())
    cleaned = cleaned.strip("._")
    return cleaned[:120] or fallback


def mask_secret(value: str, visible_tail: int = 4) -> str:
    """Mask sensitive credentials (API keys, tokens) for safe logging/UI display."""
    if not value or len(value) <= visible_tail + 2:
        return "***" if value else ""
    return f"{value[:2]}***{value[-visible_tail:]}"


def validate_json_size(content_length: int, limit: int = MAX_JSON_BODY_BYTES) -> None:
    """Reject oversized payloads before reading into memory."""
    if content_length < 0:
        raise ValueError("Invalid Content-Length")
    if content_length > limit:
        raise ValueError(f"Payload too large ({content_length} > {limit} bytes)")


def redact_dict_secrets(data: dict[str, Any]) -> dict[str, Any]:
    """Return a shallow-redacted copy of a config/payload dict for safe diagnostics."""
    secret_keys = ("api_key", "token", "secret", "password", "authtoken", "bot_token")
    out: dict[str, Any] = {}
    for k, v in data.items():
        if isinstance(v, dict):
            out[k] = redact_dict_secrets(v)
        elif isinstance(v, str) and any(sk in k.lower() for sk in secret_keys):
            out[k] = mask_secret(v)
        else:
            out[k] = v
    return out
