"""Facebook Messenger channel adapter helpers (webhook verification & send payload)."""

from __future__ import annotations


def verify_facebook_webhook(
    mode: str,
    verify_token: str,
    challenge: str,
    expected_token: str,
) -> tuple[bool, str]:
    """Validate Facebook Messenger webhook subscription handshake."""
    if mode == "subscribe" and expected_token and verify_token == expected_token:
        return True, challenge
    return False, "Forbidden"


def build_facebook_reply_payload(recipient_id: str, text: str, *, max_len: int = 1900) -> dict:
    """Build a Facebook Messenger Send API text message payload."""
    safe_text = (text or "").strip()
    if len(safe_text) > max_len:
        safe_text = safe_text[: max_len - 3] + "..."
    return {
        "recipient": {"id": recipient_id},
        "message": {"text": safe_text or "OK"},
    }
