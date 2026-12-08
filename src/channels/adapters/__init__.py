"""Modular platform channel adapters (Telegram, LINE, Facebook Messenger)."""

from .facebook import build_facebook_reply_payload, verify_facebook_webhook
from .line import build_line_reply_payload, verify_line_signature
from .telegram import format_telegram_html, parse_telegram_command

__all__ = [
    "format_telegram_html",
    "parse_telegram_command",
    "verify_line_signature",
    "build_line_reply_payload",
    "verify_facebook_webhook",
    "build_facebook_reply_payload",
]
