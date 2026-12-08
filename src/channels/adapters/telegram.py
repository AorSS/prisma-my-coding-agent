"""Telegram channel adapter helpers (command parsing & safe HTML formatting)."""

from __future__ import annotations

import html


def parse_telegram_command(text: str) -> tuple[str, str]:
    """Parse a Telegram slash command into (command, args). Returns ('', text) if not a command."""
    raw = (text or "").strip()
    if not raw.startswith("/"):
        return "", raw
    parts = raw.split(None, 1)
    cmd = parts[0].split("@", 1)[0].lower()
    args = parts[1].strip() if len(parts) > 1 else ""
    return cmd, args


def format_telegram_html(text: str, *, max_len: int = 4000) -> str:
    """Escape plain text for safe Telegram HTML delivery with length truncation."""
    escaped = html.escape(text or "")
    if len(escaped) > max_len:
        return escaped[: max_len - 3] + "..."
    return escaped
