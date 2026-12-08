"""Hermes-Grade Multi-Bot External Channel Bridge: Live Tool Progress (Auto-Hide on Final Answer), Inline Keyboards (1/2/3/4, Yes/No, Approve/Deny), Slash Command Picker (/ + ForceReply), Markdown Code Blocks, Reply-To Quoting & Mid-Run Steering."""
from __future__ import annotations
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
from src.channels.bridge.channel_registry import BotBridgeManagerMixin01
from src.channels.bridge.telegram_polling import BotBridgeManagerMixin02
from src.channels.bridge.slash_commands_rich import BotBridgeManagerMixin03
from src.channels.bridge.slash_commands import BotBridgeManagerMixin04
from src.channels.bridge.telegram_messaging import BotBridgeManagerMixin05
from src.channels.bridge.telegram_media import BotBridgeManagerMixin06
from src.channels.bridge.telegram_actions import BotBridgeManagerMixin07
from src.channels.bridge.telegram_execution import BotBridgeManagerMixin08
from src.channels.bridge.webhooks_tg_line import BotBridgeManagerMixin09
from src.channels.bridge.webhooks_fb_custom import BotBridgeManagerMixin10


class BotBridgeManager(BotBridgeManagerMixin01, BotBridgeManagerMixin02, BotBridgeManagerMixin03, BotBridgeManagerMixin04, BotBridgeManagerMixin05, BotBridgeManagerMixin06, BotBridgeManagerMixin07, BotBridgeManagerMixin08, BotBridgeManagerMixin09, BotBridgeManagerMixin10):
    """Hermes-grade multi-channel bot bridge with live tool progress (auto-hidden on final answer), inline keyboards, `/` picker + ForceReply, reply-to quoting, and mid-run steering."""

    def __init__(
        self,
        channels: dict[str, ChannelConfig] | None = None,
        chat_callback: Callable[..., dict[str, Any]] | None = None,
        orchestrator: Any | None = None,
        controller_getter: Callable[[str], Any] | None = None,
    ) -> None:
        self.channels: dict[str, ChannelConfig] = dict(channels or {})
        self.chat_callback = chat_callback
        self.orchestrator = orchestrator
        self.controller_getter = controller_getter
        self._active_runs: dict[str, bool] = {}
        self._pending_force_cmd: dict[str, str] = {}
        self._run_lock = threading.Lock()
        self._poller_stops: dict[str, threading.Event] = {}
        self._poller_threads: dict[str, threading.Thread] = {}
        self._channel_status: dict[str, dict[str, Any]] = {}
        self._last_chat_ids: dict[str, Any] = {}
        self._chat_sessions: dict[str, str] = {}

