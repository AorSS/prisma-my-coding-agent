"""Modular mixin part 02 for BotBridgeManager."""

from __future__ import annotations

"""Hermes-Grade Multi-Bot External Channel Bridge: Live Tool Progress (Auto-Hide on Final Answer), Inline Keyboards (1/2/3/4, Yes/No, Approve/Deny), Slash Command Picker (/ + ForceReply), Markdown Code Blocks, Reply-To Quoting & Mid-Run Steering."""
import io
import json
import mimetypes
import zipfile
from pathlib import Path
import base64
import hashlib
import hmac
import html as html_lib
import os
import re
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable
import httpx
TELEGRAM_SLASH_COMMANDS: list[dict[str, str]] = [
    {"command": "help", "description": "แสดงรายการคำสั่งทั้งหมด"},
    {"command": "status", "description": "เช็กสถานะระบบ โมเดล Token และ RAM"},
    {"command": "model", "description": "เปลี่ยนโมเดล AI เช่น /model gemini:gemini-3.5-flash-lite"},
    {"command": "models", "description": "ดูโมเดลที่ใช้อยู่ปัจจุบัน"},
    {"command": "profile", "description": "สลับโปรไฟล์ AI (เลือกจากปุ่มหรือพิมพ์ชื่อ)"},
    {"command": "profiles", "description": "ดูรายชื่อโปรไฟล์ AI ทั้งหมด"},
    {"command": "skills", "description": "ดูรายการสกิลทั้งหมด"},
    {"command": "sessions", "description": "ดูประวัติห้องแชทล่าสุด"},
    {"command": "new", "description": "สร้างห้องแชทใหม่"},
    {"command": "reset", "description": "รีเซ็ตบทสนทนาในห้องนี้ใหม่"},
    {"command": "rename", "description": "เปลี่ยนชื่อห้องแชท เช่น /rename โปรเจกต์ใหม่"},
    {"command": "compact", "description": "บีบอัดบริบท Token + ล้าง RAM"},
    {"command": "cron", "description": "ดูหรือสั่งรัน AI Cron Job ประจำโปรไฟล์นี้"},
    {"command": "logs", "description": "ดู Log ล่าสุดของโปรแกรม"},
    {"command": "stop", "description": "หยุดการทำงานที่กำลังรันอยู่ทันที"},
]

from src.channels.bridge.models import markdown_to_telegram_html, extract_telegram_reply_markup, build_telegram_approval_markup, ChannelConfig, extract_role_override


class BotBridgeManagerMixin02:
    def sync_channels_from_config(self, fresh_channels: dict[str, ChannelConfig]) -> dict[str, Any]:
        """Hot-sync channels from reloaded config.yaml and automatically start/restart/stop Telegram pollers."""
        old_tokens = {k: v.resolved_token() for k, v in self.channels.items()}
        old_modes = {k: (v.mode or "polling").lower() for k, v in self.channels.items()}
        old_enabled = {k: bool(v.enabled) for k, v in self.channels.items()}

        removed = [k for k in list(self.channels.keys()) if k not in fresh_channels]
        for k in removed:
            self.stop_telegram_polling(k)
            self._channel_status.pop(k, None)

        self.channels = dict(fresh_channels)
        started: list[str] = []
        stopped: list[str] = []
        for name, cfg in list(self.channels.items()):
            if cfg.type != "telegram":
                continue
            mode_low = (cfg.mode or "polling").lower()
            tok = cfg.resolved_token()
            is_alive = bool(name in self._poller_threads and self._poller_threads[name].is_alive())
            if cfg.enabled and mode_low == "polling" and self._is_valid_tg_token(tok):
                needs_restart = (
                    (not is_alive)
                    or old_tokens.get(name) != tok
                    or old_modes.get(name) != mode_low
                    or (not old_enabled.get(name, False))
                )
                if needs_restart:
                    ok, _ = self.start_telegram_polling(name)
                    if ok:
                        started.append(name)
            else:
                if is_alive:
                    self.stop_telegram_polling(name)
                    stopped.append(name)
        return {"started": started, "stopped": stopped, "removed": removed}

    def start_telegram_polling(self, bot_name: str = "telegram") -> tuple[bool, str]:
        """Start native Telegram Long Polling (getUpdates) — works 100% locally with ZERO ngrok/tunnel/port-forwarding!"""
        cfg = self.channels.get(bot_name)
        if not cfg or cfg.type != "telegram" or not cfg.enabled:
            return False, f"Telegram bot '{bot_name}' is disabled or not found."
        token = cfg.resolved_token()
        if not self._is_valid_tg_token(token):
            self._set_channel_status(bot_name, last_error="Telegram bot token is not configured.")
            return False, "Telegram bot token is not configured."

        conflicts = self.find_token_conflicts(bot_name, token)
        if conflicts:
            c_txt = ", ".join(f"{c['channel']} (@{c['default_role']})" for c in conflicts)
            err = f"Token ซ้ำกับช่องทางอื่นที่เปิดอยู่ ({c_txt}) — ใน Telegram 1 บอท (1 Token) ใช้ได้ 1 โปรไฟล์เท่านั้น กรุณาสร้างบอทแยกใน @BotFather หรือปิดช่องทางเดิมก่อน"
            self._set_channel_status(bot_name, last_error=err, last_http_status=409)
            return False, f"ERROR: {err}"

        self.stop_telegram_polling(bot_name)
        self._set_channel_status(bot_name, last_error="", last_http_status=None)
        stop_ev = threading.Event()
        self._poller_stops[bot_name] = stop_ev

        def _poll_loop() -> None:
            offset = 0
            # Verify bot identity, remove any stale webhook so getUpdates succeeds cleanly, and register `/` command picker
            try:
                with httpx.Client(timeout=12.0) as c:
                    me_r = c.get(f"https://api.telegram.org/bot{token}/getMe")
                    if me_r.is_success:
                        uname = (me_r.json().get("result") or {}).get("username", "")
                        if uname:
                            self._set_channel_status(bot_name, bot_username=f"@{uname}")
                    elif me_r.status_code == 401:
                        self._set_channel_status(
                            bot_name,
                            last_error="HTTP 401 Unauthorized: Bot Token ไม่ถูกต้องหรือถูก Revoke จาก @BotFather",
                            last_http_status=401,
                        )
                        return
                    c.post(
                        f"https://api.telegram.org/bot{token}/deleteWebhook",
                        json={"drop_pending_updates": False},
                    )
                self.register_telegram_commands(bot_name)
            except Exception as exc:
                self._set_channel_status(bot_name, last_error=f"เริ่มต้น Polling มีปัญหา: {str(exc)[:180]}")

            while not stop_ev.is_set():
                try:
                    with httpx.Client(timeout=32.0) as c:
                        r = c.get(
                            f"https://api.telegram.org/bot{token}/getUpdates",
                            params={
                                "offset": offset,
                                "timeout": 25,
                                "allowed_updates": '["message","edited_message","callback_query"]',
                            },
                        )
                    if r.is_success:
                        self._set_channel_status(
                            bot_name,
                            last_error="",
                            last_http_status=200,
                            last_poll_ok_at=time.strftime("%H:%M:%S"),
                        )
                        data = r.json()
                        for upd in data.get("result") or []:
                            uid = int(upd.get("update_id", 0))
                            if uid >= offset:
                                offset = uid + 1
                            threading.Thread(
                                target=self.handle_telegram_webhook,
                                kwargs={"payload": upd, "bot_name": bot_name, "send_reply": True},
                                name=f"TG-Upd-{bot_name}-{uid}",
                                daemon=True,
                            ).start()
                    else:
                        code = r.status_code
                        if code == 409:
                            err_msg = "HTTP 409 Conflict: Another bot or process is polling with the same Bot Token (getUpdates), or a Webhook is still active."
                        elif code == 401:
                            err_msg = "HTTP 401 Unauthorized: Invalid or revoked Bot Token from @BotFather."
                        else:
                            err_msg = f"HTTP {code}: {r.text[:180]}"
                        self._set_channel_status(bot_name, last_error=err_msg, last_http_status=code)
                        stop_ev.wait(5.0 if code in (401, 409) else 3.0)
                except Exception as exc:
                    self._set_channel_status(bot_name, last_error=f"Polling error: {str(exc)[:180]}")
                    stop_ev.wait(3.0)

        th = threading.Thread(target=_poll_loop, name=f"TG-Poller-{bot_name}", daemon=True)
        self._poller_threads[bot_name] = th
        th.start()
        return True, f"OK: Started native Telegram Long Polling for '{bot_name}' (@{cfg.default_role} — ไม่ต้องใช้ ngrok/Tunnel)."

    def stop_telegram_polling(self, bot_name: str = "telegram") -> None:
        ev = self._poller_stops.pop(bot_name, None)
        if ev is not None:
            ev.set()
        self._poller_threads.pop(bot_name, None)

    def start_all_telegram_pollers(self) -> list[str]:
        started: list[str] = []
        for name, cfg in list(self.channels.items()):
            if cfg.type == "telegram" and cfg.enabled and (cfg.mode or "polling").lower() == "polling":
                ok, _ = self.start_telegram_polling(name)
                if ok:
                    started.append(name)
        return started

    def stop_all_telegram_pollers(self) -> None:
        for name in list(self._poller_stops.keys()):
            self.stop_telegram_polling(name)

    def set_telegram_webhook(self, bot_name: str, public_base_url: str) -> tuple[bool, str, str]:
        """Register Telegram webhook onto an existing tunnel/proxy sub-endpoint (/api/webhooks/telegram/<bot_name>) without disturbing existing tunnels."""
        cfg = self.channels.get(bot_name)
        if not cfg or cfg.type != "telegram":
            return False, f"Telegram bot '{bot_name}' not found.", ""
        token = cfg.resolved_token()
        if not self._is_valid_tg_token(token):
            return False, "Telegram bot token is not configured.", ""
        base = (public_base_url or "").strip().rstrip("/")
        if not base.startswith("https://"):
            return False, "Webhook URL ต้องขึ้นต้นด้วย https:// (เช่น https://xxx.ngrok-free.app)", ""
        self.stop_telegram_polling(bot_name)
        webhook_url = f"{base}/api/webhooks/telegram/{bot_name}"
        cfg.mode = "webhook"
        cfg.public_base_url = base
        try:
            with httpx.Client(timeout=15.0) as client:
                r = client.post(
                    f"https://api.telegram.org/bot{token}/setWebhook",
                    json={
                        "url": webhook_url,
                        "allowed_updates": ["message", "edited_message", "callback_query"],
                    },
                )
                if r.is_success:
                    self.register_telegram_commands(bot_name)
                    return True, f"OK: ผูก Webhook สำเร็จที่ {webhook_url}", webhook_url
                return False, f"Telegram API error: {r.text[:200]}", webhook_url
        except Exception as exc:
            return False, f"ERROR: {exc}", webhook_url

    def _get_channel_controller(self, channel_key: str) -> Any | None:
        if self.controller_getter is not None:
            try:
                return self.controller_getter(channel_key)
            except Exception:
                return None
        return None

