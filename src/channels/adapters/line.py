"""LINE Messaging API channel adapter helpers (HMAC-SHA256 signature & reply builder)."""

from __future__ import annotations

import base64
import hashlib
import hmac


def verify_line_signature(body: bytes, signature: str, channel_secret: str) -> bool:
    """Verify X-Line-Signature header using constant-time HMAC-SHA256 comparison."""
    if not channel_secret or not signature:
        return False
    digest = hmac.new(channel_secret.encode("utf-8"), body, hashlib.sha256).digest()
    expected = base64.b64encode(digest).decode("ascii")
    return hmac.compare_digest(expected, signature.strip())


def build_line_reply_payload(reply_token: str, text: str, *, max_len: int = 4900) -> dict:
    """Build a LINE Messaging API reply payload safely truncated to platform limits."""
    safe_text = (text or "").strip()
    if len(safe_text) > max_len:
        safe_text = safe_text[: max_len - 3] + "..."
    return {
        "replyToken": reply_token,
        "messages": [{"type": "text", "text": safe_text or "OK"}],
    }
