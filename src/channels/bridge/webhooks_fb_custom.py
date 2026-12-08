"""Modular mixin part 10 for BotBridgeManager."""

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


class BotBridgeManagerMixin10:
    def handle_facebook_webhook(
        self, payload: dict[str, Any], bot_name: str = "facebook", send_reply: bool = True
    ) -> dict[str, Any]:
        cfg = self.channels.get(bot_name)
        if not cfg or not cfg.enabled:
            return {"ok": False, "error": f"Facebook bot '{bot_name}' is disabled or not found."}

        replies: list[dict[str, Any]] = []
        token = cfg.resolved_token()
        for entry in payload.get("entry") or []:
            for ev in entry.get("messaging") or []:
                sender_id = (ev.get("sender") or {}).get("id")
                text = str((ev.get("message") or {}).get("text") or "").strip()
                if not sender_id or not text:
                    continue
                if send_reply and token and token != "YOUR_FACEBOOK_PAGE_ACCESS_TOKEN":
                    try:
                        with httpx.Client(timeout=5.0) as client:
                            client.post(
                                "https://graph.facebook.com/v20.0/me/messages",
                                params={"access_token": token},
                                json={"recipient": {"id": sender_id}, "sender_action": "typing_on"},
                            )
                    except Exception:
                        pass

                slash_reply = self.handle_slash_command(text, bot_name, cfg)
                if slash_reply is not None:
                    role_used, reply_text = cfg.default_role, slash_reply
                else:
                    role_used, reply_text = self._run_agent(text, cfg.default_role, channel=bot_name)

                sent = False
                if send_reply and token and token != "YOUR_FACEBOOK_PAGE_ACCESS_TOKEN":
                    with httpx.Client(timeout=20.0) as client:
                        r = client.post(
                            "https://graph.facebook.com/v20.0/me/messages",
                            params={"access_token": token},
                            json={"recipient": {"id": sender_id}, "message": {"text": reply_text[:1900]}},
                        )
                        sent = r.is_success
                replies.append({"role": role_used, "sender_id": sender_id, "reply": reply_text, "sent": sent})
        return {"ok": True, "channel": bot_name, "handled": len(replies), "replies": replies}

    def handle_custom_webhook(
        self,
        channel_name: str,
        payload: dict[str, Any],
        auth_header: str = "",
    ) -> dict[str, Any]:
        cfg = self.channels.get(channel_name)
        if not cfg or not cfg.enabled:
            return {"ok": False, "error": f"Custom channel '{channel_name}' is disabled or not configured."}
        expected = cfg.resolved_token()
        if expected and auth_header not in (expected, f"Bearer {expected}"):
            return {"ok": False, "error": "Unauthorized custom webhook token."}
        text = str(payload.get("message") or payload.get("text") or "").strip()
        if not text:
            return {"ok": False, "error": "Missing 'message' or 'text' field."}
        slash_reply = self.handle_slash_command(text, channel_name, cfg)
        if slash_reply is not None:
            return {"ok": True, "channel": channel_name, "role": cfg.default_role, "slash_command": True, "reply": slash_reply}
        role_used, reply_text = self._run_agent(text, str(payload.get("role") or cfg.default_role), channel=channel_name)
        return {"ok": True, "channel": channel_name, "role": role_used, "reply": reply_text}

