"""Modular mixin part 05 for BotBridgeManager."""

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


class BotBridgeManagerMixin05:
    def _run_agent(
        self,
        text: str,
        default_role: str,
        channel: str = "custom",
        on_progress_event: Callable[[str, str], None] | None = None,
        attachments: list[dict[str, Any]] | None = None,
        session_id: str | None = None,
        chat_id: Any = None,
    ) -> tuple[str, str]:
        role, clean_text = extract_role_override(text, default_role)
        atts = list(attachments or [])
        if self.chat_callback is None:
            return role, f"[Dry-Run @{role}] Received: {clean_text}"
        try:
            res = self.chat_callback(
                clean_text,
                role,
                atts,
                channel=channel,
                mode="chat",
                session_id=session_id,
                chat_id=chat_id,
                on_progress_event=on_progress_event,
            )
        except TypeError:
            try:
                res = self.chat_callback(clean_text, role, atts, channel=channel, on_progress_event=on_progress_event)
            except TypeError:
                try:
                    res = self.chat_callback(clean_text, role, atts, channel=channel)
                except TypeError:
                    res = self.chat_callback(clean_text, role, atts)
        return role, str(res.get("reply") or "")

    @staticmethod
    def _is_valid_tg_token(token: str) -> bool:
        return bool(token and token != "YOUR_TELEGRAM_BOT_TOKEN")

    @classmethod
    def _send_telegram_text(
        cls,
        token: str,
        chat_id: Any,
        text: str,
        reply_to_message_id: int | None = None,
        parse_mode: str | None = None,
        reply_markup: dict[str, Any] | None = None,
    ) -> tuple[bool, int | None]:
        """Send Telegram message with optional HTML code-block formatting, reply_markup buttons, and safe plain-text fallback."""
        if not cls._is_valid_tg_token(token):
            return False, None
        url = f"https://api.telegram.org/bot{token}/sendMessage"
        chunks = [text[i : i + 3900] for i in range(0, max(1, len(text)), 3900)]
        sent_any = False
        first_msg_id: int | None = None
        try:
            with httpx.Client(timeout=20.0) as client:
                for idx, chunk in enumerate(chunks):
                    formatted = markdown_to_telegram_html(chunk) if parse_mode == "HTML" else chunk
                    body: dict[str, Any] = {"chat_id": chat_id, "text": formatted}
                    if parse_mode:
                        body["parse_mode"] = parse_mode
                    if idx == 0 and reply_to_message_id is not None:
                        body["reply_to_message_id"] = reply_to_message_id
                        body["allow_sending_without_reply"] = True
                    if idx == len(chunks) - 1 and reply_markup is not None:
                        body["reply_markup"] = reply_markup
                    r = client.post(url, json=body)
                    # Fallback to plain text if Telegram HTML parser rejects a tag
                    if not r.is_success and parse_mode == "HTML":
                        body.pop("parse_mode", None)
                        body["text"] = chunk
                        r = client.post(url, json=body)
                    if r.is_success:
                        sent_any = True
                        if first_msg_id is None:
                            try:
                                first_msg_id = (r.json().get("result") or {}).get("message_id")
                            except Exception:
                                pass
        except Exception:
            return sent_any, first_msg_id
        return sent_any, first_msg_id

    @classmethod
    def _edit_telegram_text(
        cls,
        token: str,
        chat_id: Any,
        message_id: int,
        text: str,
        parse_mode: str | None = None,
        reply_markup: dict[str, Any] | None = None,
    ) -> bool:
        if not cls._is_valid_tg_token(token) or not message_id:
            return False
        url = f"https://api.telegram.org/bot{token}/editMessageText"
        formatted = markdown_to_telegram_html(text[:3900]) if parse_mode == "HTML" else text[:3900]
        body: dict[str, Any] = {
            "chat_id": chat_id,
            "message_id": message_id,
            "text": formatted,
        }
        if parse_mode:
            body["parse_mode"] = parse_mode
        if reply_markup is not None:
            body["reply_markup"] = reply_markup
        try:
            with httpx.Client(timeout=12.0) as client:
                r = client.post(url, json=body)
                if not r.is_success and parse_mode == "HTML":
                    body.pop("parse_mode", None)
                    body["text"] = text[:3900]
                    r = client.post(url, json=body)
                return r.is_success
        except Exception:
            return False

    @classmethod
    def _delete_telegram_message(cls, token: str, chat_id: Any, message_id: int) -> bool:
        if not cls._is_valid_tg_token(token) or not message_id:
            return False
        try:
            with httpx.Client(timeout=8.0) as client:
                r = client.post(
                    f"https://api.telegram.org/bot{token}/deleteMessage",
                    json={"chat_id": chat_id, "message_id": message_id},
                )
                return r.is_success
        except Exception:
            return False

    @classmethod
    def _answer_callback_query(cls, token: str, callback_query_id: str, text: str = "") -> None:
        if not cls._is_valid_tg_token(token) or not callback_query_id:
            return
        try:
            with httpx.Client(timeout=8.0) as client:
                client.post(
                    f"https://api.telegram.org/bot{token}/answerCallbackQuery",
                    json={"callback_query_id": callback_query_id, "text": text[:180]},
                )
        except Exception:
            pass

    def _tg_media_dir(self, bot_name: str, chat_id: Any) -> Path:
        base = getattr(self.orchestrator, "memory_dir", None)
        root_dir = Path(base) if base else (Path.cwd() / "workspace_memory")
        safe_bot = re.sub(r"[^a-zA-Z0-9_-]+", "", str(bot_name or "telegram")) or "telegram"
        safe_chat = re.sub(r"[^a-zA-Z0-9_-]+", "", str(chat_id or "default")) or "default"
        d = root_dir / "uploads" / "telegram" / safe_bot / safe_chat
        d.mkdir(parents=True, exist_ok=True)
        return d

    @staticmethod
    def _extract_document_text(raw_bytes: bytes, filename: str, mime_type: str) -> str:
        """Best-effort text extraction for PDF, DOCX, XLSX, and plain-text/code documents."""
        ext = Path(filename).suffix.lower()
        # 1. PDF
        if ext == ".pdf" or mime_type == "application/pdf":
            try:
                from pypdf import PdfReader  # type: ignore
                reader = PdfReader(io.BytesIO(raw_bytes))
                parts = []
                for idx, page in enumerate(reader.pages[:30], 1):
                    txt = (page.extract_text() or "").strip()
                    if txt:
                        parts.append(f"--- Page {idx} ---\n{txt}")
                return "\n\n".join(parts)[:18000]
            except Exception:
                return ""
        # 2. DOCX
        if ext == ".docx" or "wordprocessingml" in mime_type:
            try:
                with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
                    xml_txt = zf.read("word/document.xml").decode("utf-8", errors="replace")
                clean = re.sub(r"<w:p[^>]*>", "\n", xml_txt)
                clean = re.sub(r"<[^>]+>", "", clean)
                clean = re.sub(r"\n{3,}", "\n\n", clean).strip()
                return clean[:18000]
            except Exception:
                return ""
        # 3. XLSX
        if ext in (".xlsx", ".xlsm") or "spreadsheetml" in mime_type:
            try:
                import openpyxl  # type: ignore
                wb = openpyxl.load_workbook(io.BytesIO(raw_bytes), data_only=True, read_only=True)
                lines: list[str] = []
                for sname in wb.sheetnames[:6]:
                    ws = wb[sname]
                    lines.append(f"[Sheet: {sname}]")
                    for r_idx, row in enumerate(ws.iter_rows(values_only=True)):
                        if r_idx >= 80:
                            lines.append("... (truncated)")
                            break
                        vals = [str(c) if c is not None else "" for c in row[:15]]
                        if any(vals):
                            lines.append(" | ".join(vals))
                return "\n".join(lines)[:18000]
            except Exception:
                return ""
        # 4. Plain text / code / JSON / CSV / Markdown
        text_exts = {".txt", ".md", ".py", ".js", ".ts", ".jsx", ".tsx", ".json", ".yaml", ".yml", ".csv", ".tsv", ".html", ".css", ".sql", ".sh", ".xml", ".log", ".ini", ".toml", ".env"}
        if ext in text_exts or mime_type.startswith("text/") or mime_type in ("application/json", "application/xml"):
            return raw_bytes.decode("utf-8", errors="replace")[:18000]
        return ""

