"""Modular mixin part 09 for BotBridgeManager."""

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


class BotBridgeManagerMixin09:
    def handle_telegram_webhook(
        self,
        payload: dict[str, Any],
        bot_name: str = "telegram",
        send_reply: bool = True,
    ) -> dict[str, Any]:
        cfg = self.channels.get(bot_name)
        if not cfg or not cfg.enabled:
            return {"ok": False, "error": f"Telegram bot '{bot_name}' is disabled or not found."}

        token = cfg.resolved_token()

        # 0. Handle Telegram Inline Keyboard callback_query taps (Approve/Deny, 1/2/3/4, Yes/No, /profile picker)
        if payload.get("callback_query"):
            return self._handle_telegram_callback_query(payload["callback_query"], bot_name, cfg, token, send_reply=send_reply)

        msg = payload.get("message") or payload.get("edited_message") or {}
        chat_id = (msg.get("chat") or {}).get("id")
        msg_id = msg.get("message_id")
        if chat_id:
            self._last_chat_ids[bot_name] = chat_id
        text = str(msg.get("text") or msg.get("caption") or "").strip()
        has_media = any(msg.get(k) for k in ("photo", "document", "voice", "audio", "video"))
        if not chat_id or (not text and not has_media):
            return {"ok": True, "ignored": True}

        tg_attachments: list[dict[str, Any]] = []
        if has_media:
            tg_attachments, media_notes = self._download_telegram_media(token, bot_name, chat_id, msg)
            if media_notes:
                note_block = "\n".join(media_notes)
                text = f"{text}\n\n{note_block}".strip() if text else f"ช่วยดูและวิเคราะห์ไฟล์/สื่อที่ส่งมานี้หน่อยครับ\n\n{note_block}"

        run_key = f"{bot_name}:{chat_id}"

        # 0.5. If user replied to a ForceReply command (e.g. /rename or /model), complete that command seamlessly!
        if not text.startswith("/") and run_key in self._pending_force_cmd:
            pending_cmd = self._pending_force_cmd.pop(run_key)
            text = f"{pending_cmd} {text}"

        # 0.6. If an approval is currently waiting on this Telegram channel, accept text yes/no/approve/deny!
        ctrl_check = self._get_channel_controller(self._chat_sessions.get(f"{bot_name}:{chat_id}") or bot_name)
        if ctrl_check is not None and getattr(ctrl_check, "pending_approval", None) is not None and not text.startswith("/"):
            low = text.lower().strip()
            if low in ("y", "yes", "approve", "allow", "ok", "1", "ใช่", "อนุมัติ"):
                ctrl_check.resolve_approval(approved=True, allow_always=False)
                ack = "✅ อนุมัติแล้วครับ กำลังทำงานต่อ..."
                if send_reply:
                    self._send_telegram_text(token, chat_id, ack, reply_to_message_id=msg_id)
                return {"ok": True, "channel": bot_name, "approval_resolved": True, "approved": True, "reply": ack}
            if low in ("always", "allow always", "2", "อนุมัติตลอด"):
                ctrl_check.resolve_approval(approved=True, allow_always=True)
                ack = "🔓 อนุมัติตลอดแล้วครับ กำลังทำงานต่อ..."
                if send_reply:
                    self._send_telegram_text(token, chat_id, ack, reply_to_message_id=msg_id)
                return {"ok": True, "channel": bot_name, "approval_resolved": True, "approved": True, "allow_always": True, "reply": ack}
            if low in ("n", "no", "deny", "reject", "3", "ไม่", "ปฏิเสธ"):
                ctrl_check.resolve_approval(approved=False, allow_always=False)
                ack = "❌ ปฏิเสธการดำเนินการแล้วครับ"
                if send_reply:
                    self._send_telegram_text(token, chat_id, ack, reply_to_message_id=msg_id)
                return {"ok": True, "channel": bot_name, "approval_resolved": True, "approved": False, "reply": ack}

        # 1. Handle `/` slash commands immediately (even while another run is active, e.g. /stop or /status!)
        slash_reply, slash_markup = self.handle_slash_command_rich(text, bot_name, cfg, chat_id=chat_id, token=token)
        if slash_reply is not None:
            sent = False
            if send_reply:
                sent, _ = self._send_telegram_text(
                    token,
                    chat_id,
                    slash_reply,
                    reply_to_message_id=msg_id,
                    parse_mode="HTML",
                    reply_markup=slash_markup,
                )
            return {
                "ok": True,
                "channel": bot_name,
                "role": cfg.default_role,
                "chat_id": chat_id,
                "reply_to_message_id": msg_id,
                "slash_command": True,
                "reply": slash_reply,
                "reply_markup": slash_markup,
                "sent": sent,
            }

        # 2. Mid-Run Steering: if this channel is already running a task, inject message seamlessly!
        with self._run_lock:
            already_busy = self._active_runs.get(run_key, False)
        if already_busy:
            ctrl = self._get_channel_controller(bot_name)
            if ctrl is not None:
                ctrl.inject_steer(text)
                # Silent natural coalescing: no noisy 'รับข้อความแทรก' popup — bot finishes current safe step and replies once!
                return {
                    "ok": True,
                    "channel": bot_name,
                    "chat_id": chat_id,
                    "reply_to_message_id": msg_id,
                    "steered": True,
                    "silent_coalesced": True,
                    "reply": "",
                    "sent": False,
                }

        # 3. Execute prompt with live tool progress (auto-hidden on final answer) + HTML code blocks + interactive buttons
        return self._execute_telegram_prompt(text, bot_name, cfg, chat_id, msg_id, token, send_reply=send_reply, attachments=tg_attachments)

    @staticmethod
    def verify_line_signature(raw_body: bytes, signature: str, channel_secret: str) -> bool:
        if not channel_secret:
            return True
        digest = hmac.new(channel_secret.encode("utf-8"), raw_body, hashlib.sha256).digest()
        expected = base64.b64encode(digest).decode("utf-8")
        return hmac.compare_digest(expected, signature or "")

    def handle_line_webhook(
        self,
        payload: dict[str, Any],
        bot_name: str = "line",
        raw_body: bytes = b"",
        signature: str = "",
        send_reply: bool = True,
    ) -> dict[str, Any]:
        cfg = self.channels.get(bot_name)
        if not cfg or not cfg.enabled:
            return {"ok": False, "error": f"LINE bot '{bot_name}' is disabled or not found."}
        if cfg.channel_secret and not self.verify_line_signature(raw_body, signature, cfg.channel_secret):
            return {"ok": False, "error": "Invalid LINE signature."}

        replies: list[dict[str, Any]] = []
        token = cfg.resolved_token()
        for ev in payload.get("events") or []:
            if ev.get("type") != "message":
                continue
            msg = ev.get("message") or {}
            if msg.get("type") != "text":
                continue
            text = str(msg.get("text") or "").strip()
            reply_token = ev.get("replyToken")
            quote_token = msg.get("quoteToken")
            user_id = (ev.get("source") or {}).get("userId")
            if not text:
                continue

            if send_reply and token and user_id and token != "YOUR_LINE_CHANNEL_ACCESS_TOKEN":
                try:
                    with httpx.Client(timeout=5.0) as client:
                        client.post(
                            "https://api.line.me/v2/bot/chat/loading/start",
                            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                            json={"chatId": user_id, "loadingSeconds": 60},
                        )
                except Exception:
                    pass

            slash_reply = self.handle_slash_command(text, bot_name, cfg)
            if slash_reply is not None:
                role_used, reply_text = cfg.default_role, slash_reply
            else:
                role_used, reply_text = self._run_agent(text, cfg.default_role, channel=bot_name)

            sent = False
            if send_reply and token and reply_token and token != "YOUR_LINE_CHANNEL_ACCESS_TOKEN":
                msg_obj: dict[str, Any] = {"type": "text", "text": reply_text[:4900]}
                if quote_token:
                    msg_obj["quoteToken"] = quote_token
                with httpx.Client(timeout=20.0) as client:
                    r = client.post(
                        "https://api.line.me/v2/bot/message/reply",
                        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                        json={"replyToken": reply_token, "messages": [msg_obj]},
                    )
                    sent = r.is_success
            replies.append({"role": role_used, "reply_token": reply_token, "reply": reply_text, "sent": sent})
        return {"ok": True, "channel": bot_name, "handled": len(replies), "replies": replies}

    def verify_facebook_webhook(
        self, mode: str, verify_token: str, challenge: str, bot_name: str = "facebook"
    ) -> tuple[bool, str]:
        cfg = self.channels.get(bot_name)
        if cfg and mode == "subscribe" and verify_token == cfg.verify_token:
            return True, challenge
        return False, "Forbidden"

