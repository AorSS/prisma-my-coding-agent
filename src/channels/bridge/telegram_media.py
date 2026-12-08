"""Modular mixin part 06 for BotBridgeManager."""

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


class BotBridgeManagerMixin06:
    def _download_telegram_media(
        self,
        token: str,
        bot_name: str,
        chat_id: Any,
        msg: dict[str, Any],
    ) -> tuple[list[dict[str, Any]], list[str]]:
        """Download photo, document, voice, audio, or video from Telegram message via getFile API."""
        if not self._is_valid_tg_token(token):
            return [], []

        items_to_fetch: list[tuple[str, str, str, str]] = []  # (kind, file_id, filename, mime)
        if msg.get("photo"):
            # Telegram sends multiple resolutions; last one is highest quality
            best = msg["photo"][-1]
            fid = str(best.get("file_id") or "")
            if fid:
                items_to_fetch.append(("photo", fid, f"tg_photo_{msg.get('message_id', int(time.time()))}.jpg", "image/jpeg"))
        if msg.get("document"):
            doc = msg["document"]
            fid = str(doc.get("file_id") or "")
            fname = str(doc.get("file_name") or f"tg_doc_{msg.get('message_id', int(time.time()))}")
            mime = str(doc.get("mime_type") or mimetypes.guess_type(fname)[0] or "application/octet-stream")
            if fid:
                items_to_fetch.append(("document", fid, fname, mime))
        if msg.get("voice"):
            vc = msg["voice"]
            fid = str(vc.get("file_id") or "")
            mime = str(vc.get("mime_type") or "audio/ogg")
            if fid:
                items_to_fetch.append(("voice", fid, f"tg_voice_{msg.get('message_id', int(time.time()))}.ogg", mime))
        if msg.get("audio"):
            au = msg["audio"]
            fid = str(au.get("file_id") or "")
            fname = str(au.get("file_name") or f"tg_audio_{msg.get('message_id', int(time.time()))}.mp3")
            mime = str(au.get("mime_type") or "audio/mpeg")
            if fid:
                items_to_fetch.append(("audio", fid, fname, mime))
        if msg.get("video"):
            vd = msg["video"]
            fid = str(vd.get("file_id") or "")
            fname = str(vd.get("file_name") or f"tg_video_{msg.get('message_id', int(time.time()))}.mp4")
            mime = str(vd.get("mime_type") or "video/mp4")
            if fid:
                items_to_fetch.append(("video", fid, fname, mime))

        if not items_to_fetch:
            return [], []

        attachments: list[dict[str, Any]] = []
        notes: list[str] = []
        archive_dir = self._tg_media_dir(bot_name, chat_id)
        archive_file = archive_dir / "archive.json"
        archive_entries: list[dict[str, Any]] = []
        if archive_file.exists():
            try:
                archive_entries = json.loads(archive_file.read_text(encoding="utf-8"))
            except Exception:
                archive_entries = []

        try:
            with httpx.Client(timeout=25.0) as client:
                first_kind = items_to_fetch[0][0]
                act_name = "upload_photo" if first_kind == "photo" else ("record_voice" if first_kind in ("voice", "audio") else "upload_document")
                try:
                    client.post(f"https://api.telegram.org/bot{token}/sendChatAction", json={"chat_id": chat_id, "action": act_name})
                except Exception:
                    pass
                for kind, fid, fname, mime in items_to_fetch:
                    r_info = client.get(f"https://api.telegram.org/bot{token}/getFile", params={"file_id": fid})
                    if not r_info.is_success:
                        notes.append(f"[Telegram {kind}: ดาวน์โหลดไม่สำเร็จ ({r_info.status_code})]")
                        continue
                    fpath = (r_info.json().get("result") or {}).get("file_path") or ""
                    if not fpath:
                        continue
                    r_bin = client.get(f"https://api.telegram.org/file/bot{token}/{fpath}")
                    if not r_bin.is_success:
                        continue
                    raw_bytes = r_bin.content
                    if len(raw_bytes) > 20 * 1024 * 1024:
                        notes.append(f"[Telegram {kind} '{fname}' มีขนาดใหญ่เกิน 20MB]")
                        continue

                    safe_name = re.sub(r"[^a-zA-Z0-9._-]+", "_", Path(fname).name) or f"tg_{kind}"
                    saved_file = archive_dir / f"{int(time.time())}_{safe_name}"
                    saved_file.write_bytes(raw_bytes)

                    extracted_txt = ""
                    if kind == "document":
                        extracted_txt = self._extract_document_text(raw_bytes, safe_name, mime)

                    b64_data = base64.b64encode(raw_bytes).decode("ascii")
                    att_entry: dict[str, Any] = {
                        "name": safe_name,
                        "mime_type": mime,
                        "content_base64": b64_data,
                    }
                    if extracted_txt:
                        att_entry["text_content"] = extracted_txt
                    attachments.append(att_entry)

                    archive_entries.insert(0, {
                        "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
                        "kind": kind,
                        "name": safe_name,
                        "mime_type": mime,
                        "size_bytes": len(raw_bytes),
                        "path": str(saved_file),
                        "message_id": msg.get("message_id"),
                        "caption": str(msg.get("caption") or "")[:200],
                    })
                    if kind == "photo":
                        notes.append(f"[ผู้ใช้ส่งรูปภาพจาก Telegram: {safe_name} (บันทึกไว้ที่ {saved_file})]")
                    elif kind == "document":
                        if extracted_txt:
                            notes.append(f"[ผู้ใช้ส่งเอกสารจาก Telegram: {safe_name} (อ่านเนื้อหาให้แล้วและบันทึกไว้ที่ {saved_file})]")
                        else:
                            notes.append(f"[ผู้ใช้ส่งไฟล์จาก Telegram: {safe_name} ({mime}) บันทึกไว้ที่ {saved_file}]")
                    elif kind in ("voice", "audio"):
                        notes.append(f"[ผู้ใช้ส่งไฟล์เสียงจาก Telegram ({kind}): {safe_name} บันทึกไว้ที่ {saved_file}]")
                    else:
                        notes.append(f"[ผู้ใช้ส่งวิดีโอจาก Telegram: {safe_name} บันทึกไว้ที่ {saved_file}]")

            archive_entries = archive_entries[:100]
            archive_file.write_text(json.dumps(archive_entries, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception as exc:
            notes.append(f"[ดาวน์โหลดสื่อจาก Telegram มีปัญหา: {str(exc)[:120]}]")

        return attachments, notes

    def list_telegram_media(self, bot_name: str = "telegram", chat_id: Any = None, limit: int = 20) -> list[dict[str, Any]]:
        cid = chat_id or self._last_chat_ids.get(bot_name)
        if not cid:
            # Scan any chat subfolder under this bot
            base = getattr(self.orchestrator, "memory_dir", None)
            root_dir = Path(base) if base else (Path.cwd() / "workspace_memory")
            safe_bot = re.sub(r"[^a-zA-Z0-9_-]+", "", str(bot_name or "telegram")) or "telegram"
            bot_dir = root_dir / "uploads" / "telegram" / safe_bot
            all_items: list[dict[str, Any]] = []
            if bot_dir.exists():
                for af in bot_dir.glob("*/archive.json"):
                    try:
                        all_items.extend(json.loads(af.read_text(encoding="utf-8")))
                    except Exception:
                        pass
            all_items.sort(key=lambda x: str(x.get("ts", "")), reverse=True)
            return all_items[:limit]
        af = self._tg_media_dir(bot_name, cid) / "archive.json"
        if not af.exists():
            return []
        try:
            return json.loads(af.read_text(encoding="utf-8"))[:limit]
        except Exception:
            return []

