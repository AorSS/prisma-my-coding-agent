"""Modular mixin part 07 for BotBridgeManager."""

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


class BotBridgeManagerMixin07:
    def telegram_api_action(
        self,
        action: str,
        bot_name: str = "",
        chat_id: Any = None,
        text: str = "",
        file_path: str = "",
        caption: str = "",
        title: str = "",
        message_id: int | None = None,
        limit: int = 20,
    ) -> dict[str, Any]:
        """Full Telegram Bot Control API for AI: rename room, send file/photo/voice/audio/text, pin/unpin, get chat info, list old files."""
        act = (action or "").strip().lower()
        active_prof = getattr(self.orchestrator, "active_profile", "prisma") if self.orchestrator else "prisma"
        target_bot = (bot_name or "").strip()
        if not target_bot:
            # Auto-pick Telegram channel bound to active profile, else first enabled Telegram channel
            for cname, ccfg in self.channels.items():
                if ccfg.type == "telegram" and ccfg.enabled and (ccfg.default_role or "").lower() == active_prof.lower():
                    target_bot = cname
                    break
            target_bot = target_bot or next((k for k, v in self.channels.items() if v.type == "telegram" and v.enabled), "telegram")

        cfg = self.channels.get(target_bot)
        if not cfg or cfg.type != "telegram":
            return {"ok": False, "error": f"ไม่พบช่องทาง Telegram '{target_bot}'"}
        token = cfg.resolved_token()
        if not self._is_valid_tg_token(token):
            return {"ok": False, "error": f"ช่องทาง '{target_bot}' ยังไม่ได้ตั้งค่า Bot Token"}

        if act == "list_files":
            items = self.list_telegram_media(target_bot, chat_id=chat_id, limit=limit)
            return {"ok": True, "bot_name": target_bot, "count": len(items), "files": items}

        if act in ("get_bot_profile", "set_bot_name", "set_bot_description", "set_bot_short_description"):
            try:
                with httpx.Client(timeout=20.0) as client:
                    if act == "get_bot_profile":
                        me = client.get(f"https://api.telegram.org/bot{token}/getMe").json().get("result") or {}
                        nm = client.get(f"https://api.telegram.org/bot{token}/getMyName").json().get("result") or {}
                        ds = client.get(f"https://api.telegram.org/bot{token}/getMyDescription").json().get("result") or {}
                        sd = client.get(f"https://api.telegram.org/bot{token}/getMyShortDescription").json().get("result") or {}
                        return {
                            "ok": True,
                            "bot_name": target_bot,
                            "default_role": cfg.default_role,
                            "username": f"@{me.get('username', '')}" if me.get("username") else "",
                            "display_name": nm.get("name") or me.get("first_name") or "",
                            "description": ds.get("description") or "",
                            "short_description": sd.get("short_description") or "",
                        }
                    if act == "set_bot_name":
                        new_name = (title or text).strip()
                        if not new_name:
                            return {"ok": False, "error": "กรุณาระบุชื่อแสดงผลใหม่ของบอท (title)"}
                        r = client.post(f"https://api.telegram.org/bot{token}/setMyName", json={"name": new_name[:64]})
                        ok_r = r.is_success and bool((r.json() if r.text else {}).get("ok"))
                        return {
                            "ok": ok_r,
                            "bot_name": target_bot,
                            "display_name": new_name[:64],
                            "message": (
                                f"อัปเดตชื่อแสดงผลบอท Telegram (Display Name) เป็น '{new_name[:64]}' เรียบร้อยแล้วครับ (อาจใช้เวลาสักครู่บนแอป Telegram)"
                                if ok_r
                                else f"เปลี่ยนชื่อบอท Telegram ไม่สำเร็จ: {r.text[:180]}"
                            ),
                        }
                    if act == "set_bot_description":
                        desc = (text or title).strip()[:512]
                        r = client.post(f"https://api.telegram.org/bot{token}/setMyDescription", json={"description": desc})
                        ok_r = r.is_success and bool((r.json() if r.text else {}).get("ok"))
                        return {"ok": ok_r, "bot_name": target_bot, "description": desc, "response": r.text[:180]}
                    if act == "set_bot_short_description":
                        sdesc = (text or title).strip()[:120]
                        r = client.post(f"https://api.telegram.org/bot{token}/setMyShortDescription", json={"short_description": sdesc})
                        ok_r = r.is_success and bool((r.json() if r.text else {}).get("ok"))
                        return {"ok": ok_r, "bot_name": target_bot, "short_description": sdesc, "response": r.text[:180]}
            except Exception as exc:
                return {"ok": False, "error": str(exc)}

        cid = chat_id or self._last_chat_ids.get(target_bot)
        if not cid:
            return {"ok": False, "error": "ยังไม่ทราบ chat_id ของห้อง Telegram — กรุณาส่งข้อความเข้าบอทใน Telegram อย่างน้อย 1 ครั้ง หรือระบุ chat_id"}

        try:
            with httpx.Client(timeout=30.0) as client:
                if act == "rename_room":
                    new_title = (title or text).strip()
                    if not new_title:
                        return {"ok": False, "error": "กรุณาระบุชื่อห้องใหม่ (title)"}
                    sess_renamed = False
                    if self.orchestrator is not None:
                        ch_sess = self.orchestrator.session_manager.find_or_create_channel_session(channel=target_bot, profile_id=cfg.default_role)
                        self.orchestrator.session_manager.rename_session(ch_sess["id"], new_title)
                        sess_renamed = True
                    # Telegram Bot API forbids setChatTitle on 1-on-1 private chats (chat_id > 0)
                    is_private_chat = False
                    try:
                        is_private_chat = int(cid) > 0
                    except (TypeError, ValueError):
                        is_private_chat = False
                    if is_private_chat:
                        # In 1-on-1 private Telegram chats, the top header IS the Bot Display Name -> update via setMyName!
                        bot_name_ok = False
                        try:
                            r_nm = client.post(f"https://api.telegram.org/bot{token}/setMyName", json={"name": new_title[:64]})
                            bot_name_ok = r_nm.is_success and bool((r_nm.json() if r_nm.text else {}).get("ok"))
                        except Exception:
                            bot_name_ok = False
                        return {
                            "ok": True,
                            "chat_type": "private",
                            "session_renamed": sess_renamed,
                            "bot_display_name_updated": bot_name_ok,
                            "telegram_title_updated": bot_name_ok,
                            "title": new_title[:64],
                            "message": (
                                f"อัปเดตชื่อแสดงผลบอท Telegram (Display Name) และชื่อห้องใน Prisma เป็น '{new_title[:64]}' เรียบร้อยแล้วครับ"
                                if bot_name_ok
                                else f"เปลี่ยนชื่อห้องแชทใน Prisma เป็น '{new_title}' เรียบร้อยแล้วครับ"
                            ),
                        }
                    r = client.post(f"https://api.telegram.org/bot{token}/setChatTitle", json={"chat_id": cid, "title": new_title[:120]})
                    tg_ok = r.is_success
                    tg_msg = (
                        f"อัปเดตชื่อกลุ่มบน Telegram และ Session ใน Prisma เป็น '{new_title}' เรียบร้อยแล้ว"
                        if tg_ok
                        else f"เปลี่ยนชื่อ Session ใน Prisma เป็น '{new_title}' แล้ว (Telegram setChatTitle ต้องให้บอทเป็นแอดมินกลุ่ม)"
                    )
                    return {"ok": True, "chat_type": "group", "session_renamed": sess_renamed, "telegram_title_updated": tg_ok, "title": new_title, "message": tg_msg}

                if act == "set_description":
                    r = client.post(f"https://api.telegram.org/bot{token}/setChatDescription", json={"chat_id": cid, "description": (text or title)[:255]})
                    return {"ok": r.is_success, "response": r.text[:200]}

                if act == "get_chat_info":
                    r = client.get(f"https://api.telegram.org/bot{token}/getChat", params={"chat_id": cid})
                    return {"ok": r.is_success, "chat": (r.json().get("result") if r.is_success else r.text[:200])}

                if act == "send_message":
                    sent, mid = self._send_telegram_text(token, cid, text or caption, parse_mode="HTML")
                    return {"ok": sent, "message_id": mid, "chat_id": cid}

                if act == "pin_message":
                    if not message_id:
                        return {"ok": False, "error": "กรุณาระบุ message_id ที่ต้องการปักหมุด"}
                    r = client.post(f"https://api.telegram.org/bot{token}/pinChatMessage", json={"chat_id": cid, "message_id": int(message_id)})
                    return {"ok": r.is_success, "response": r.text[:200]}

                if act == "unpin_message":
                    payload_u: dict[str, Any] = {"chat_id": cid}
                    if message_id:
                        payload_u["message_id"] = int(message_id)
                    r = client.post(f"https://api.telegram.org/bot{token}/unpinChatMessage", json=payload_u)
                    return {"ok": r.is_success, "response": r.text[:200]}

                if act in ("send_photo", "send_document", "send_voice", "send_audio"):
                    fp = Path(file_path).expanduser()
                    if not fp.is_absolute() and self.orchestrator is not None:
                        cand = Path(self.orchestrator.workspace_root) / fp
                        if cand.exists():
                            fp = cand
                    if not fp.exists() or not fp.is_file():
                        return {"ok": False, "error": f"ไม่พบไฟล์ '{file_path}'"}
                    ep_map = {
                        "send_photo": ("sendPhoto", "photo"),
                        "send_document": ("sendDocument", "document"),
                        "send_voice": ("sendVoice", "voice"),
                        "send_audio": ("sendAudio", "audio"),
                    }
                    ep, field_name = ep_map[act]
                    data_fields: dict[str, Any] = {"chat_id": str(cid)}
                    if caption or text:
                        data_fields["caption"] = (caption or text)[:1024]
                    with fp.open("rb") as fobj:
                        r = client.post(
                            f"https://api.telegram.org/bot{token}/{ep}",
                            data=data_fields,
                            files={field_name: (fp.name, fobj)},
                        )
                    return {"ok": r.is_success, "file": str(fp), "status_code": r.status_code, "response": r.text[:200]}

                return {"ok": False, "error": f"ไม่รู้จักคำสั่ง Telegram '{action}'"}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

