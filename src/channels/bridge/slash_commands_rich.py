"""Modular mixin part 03 for BotBridgeManager."""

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


class BotBridgeManagerMixin03:
    def handle_slash_command_rich(
        self,
        text: str,
        channel_name: str,
        cfg: ChannelConfig,
        chat_id: Any = None,
        token: str = "",
    ) -> tuple[str | None, dict[str, Any] | None]:
        """Handle `/` commands with optional Telegram reply_markup (Inline Keyboard or ForceReply)."""
        stripped = text.strip()
        if not stripped.startswith("/"):
            return None, None
        parts = stripped.split(None, 1)
        cmd = parts[0].lower().split("@", 1)[0]
        arg = parts[1].strip() if len(parts) > 1 else ""
        run_key = f"{channel_name}:{chat_id}" if chat_id is not None else channel_name

        # Interactive picker / ForceReply for argument-taking commands on Telegram
        if cfg.type == "telegram" and not arg:
            if cmd == "/profile" and self.orchestrator is not None:
                profs = self.orchestrator.list_profiles()
                rows: list[list[dict[str, str]]] = []
                row: list[dict[str, str]] = []
                for p in profs[:12]:
                    pname = p["name"]
                    mark = "✓ " if pname == cfg.default_role else ""
                    row.append({"text": f"{mark}@{pname}", "callback_data": f"cmd:/profile {pname}"})
                    if len(row) == 2:
                        rows.append(row)
                        row = []
                if row:
                    rows.append(row)
                return (
                    f"โปรไฟล์ปัจจุบันของช่องนี้: @{cfg.default_role}\nแตะเลือกโปรไฟล์ด้านล่าง หรือพิมพ์ `/profile <ชื่อ>` ได้เลยครับ",
                    {"inline_keyboard": rows} if rows else None,
                )
            if cmd == "/rename":
                self._pending_force_cmd[run_key] = "/rename"
                return (
                    "พิมพ์ชื่อห้องใหม่ที่ต้องการได้เลยครับ (ตอบกลับข้อความนี้):",
                    {"force_reply": True, "selective": True, "input_field_placeholder": "พิมพ์ชื่อห้องแชทใหม่..."},
                )
            if cmd == "/model":
                self._pending_force_cmd[run_key] = "/model"
                cur_m = (
                    self.orchestrator.config.models.for_role(cfg.default_role).display_name
                    if self.orchestrator is not None
                    else "-"
                )
                return (
                    f"โมเดลปัจจุบัน (@{cfg.default_role}): `{cur_m}`\nพิมพ์ชื่อโมเดลใหม่ที่ต้องการได้เลยครับ (เช่น `gemini:gemini-3.5-flash-lite`):",
                    {"force_reply": True, "selective": True, "input_field_placeholder": "เช่น provider:model_name"},
                )
            if cmd == "/sessions" and self.orchestrator is not None:
                items = self.orchestrator.session_manager.list_sessions(channel=channel_name)[:6]
                if not items:
                    items = self.orchestrator.session_manager.list_sessions()[:6]
                lines = ["ประวัติห้องแชทล่าสุด:"]
                kb_rows: list[list[dict[str, str]]] = []
                for s in items:
                    lines.append(f"• {s['title']} (@{s.get('profile_id', 'orchestrator')}, {s.get('message_count', 0)} ข้อความ)")
                kb_rows.append([
                    {"text": "➕ สร้างห้องใหม่ (/new)", "callback_data": "cmd:/new"},
                    {"text": "🗜️ บีบอัดบริบท (/compact)", "callback_data": "cmd:/compact"},
                ])
                return "\n".join(lines), {"inline_keyboard": kb_rows}

        plain = self.handle_slash_command(text, channel_name, cfg, chat_id=chat_id, token=token)
        return plain, None

