#!/usr/bin/env python3
"""Bundled helper CLI for the telegram_bot_profile_manager Prisma Skill.

Supports inspecting and updating a Telegram Bot's Display Name (setMyName),
Description (setMyDescription), and Short Bio (setMyShortDescription) using
either a channel name in config.yaml or a direct --token.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

import httpx
import yaml


def _resolve_token(channel: str, token: str, config_path: str) -> str:
    if token.strip():
        return token.strip()
    cfg_p = Path(config_path)
    if not cfg_p.exists():
        raise SystemExit(f"ERROR: config file not found: {cfg_p}")
    data = yaml.safe_load(cfg_p.read_text(encoding="utf-8")) or {}
    channels = data.get("channels") or {}
    ch = channels.get(channel)
    if not isinstance(ch, dict):
        raise SystemExit(f"ERROR: channel '{channel}' not found in {cfg_p}. Available: {list(channels.keys())}")
    raw_tok = str(ch.get("bot_token") or "").strip()
    if raw_tok and raw_tok != "YOUR_TELEGRAM_BOT_TOKEN":
        return raw_tok
    env_k = str(ch.get("bot_token_env") or "").strip()
    if env_k and os.environ.get(env_k):
        return os.environ[env_k].strip()
    raise SystemExit(f"ERROR: no valid Telegram token configured for channel '{channel}'.")


def _call_tg(token: str, method: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    url = f"https://api.telegram.org/bot{token}/{method}"
    with httpx.Client(timeout=15.0) as client:
        r = client.post(url, json=payload) if payload is not None else client.get(url)
        try:
            body = r.json()
        except Exception:
            body = {"ok": False, "status_code": r.status_code, "text": r.text[:240]}
        return body


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Prisma Telegram Bot Profile CLI")
    parser.add_argument("action", choices=["inspect", "set-name", "set-desc", "set-bio"])
    parser.add_argument("--channel", default="tg_prisma", help="Channel name in config.yaml")
    parser.add_argument("--token", default="", help="Optional direct Telegram bot token")
    parser.add_argument("--config", default="config.yaml", help="Path to config.yaml")
    parser.add_argument("--name", default="", help="New bot display name (max 64 chars)")
    parser.add_argument("--text", default="", help="New description or short bio")
    parser.add_argument("--lang", default="", help="Optional 2-letter ISO language code")
    args = parser.parse_args(argv)

    token = _resolve_token(args.channel, args.token, args.config)
    if args.action == "inspect":
        out = {
            "me": _call_tg(token, "getMe"),
            "name": _call_tg(token, "getMyName"),
            "description": _call_tg(token, "getMyDescription"),
            "short_description": _call_tg(token, "getMyShortDescription"),
        }
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0

    if args.action == "set-name":
        if not args.name.strip():
            raise SystemExit("ERROR: --name is required for set-name")
        payload: dict[str, Any] = {"name": args.name.strip()[:64]}
        if args.lang:
            payload["language_code"] = args.lang.strip()
        print(json.dumps(_call_tg(token, "setMyName", payload), ensure_ascii=False, indent=2))
        return 0

    if args.action == "set-desc":
        payload = {"description": args.text.strip()[:512]}
        if args.lang:
            payload["language_code"] = args.lang.strip()
        print(json.dumps(_call_tg(token, "setMyDescription", payload), ensure_ascii=False, indent=2))
        return 0

    if args.action == "set-bio":
        payload = {"short_description": args.text.strip()[:120]}
        if args.lang:
            payload["language_code"] = args.lang.strip()
        print(json.dumps(_call_tg(token, "setMyShortDescription", payload), ensure_ascii=False, indent=2))
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
