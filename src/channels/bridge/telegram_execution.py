"""Modular mixin part 08 for BotBridgeManager."""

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


class BotBridgeManagerMixin08:
    def _execute_telegram_prompt(
        self,
        text: str,
        bot_name: str,
        cfg: ChannelConfig,
        chat_id: Any,
        msg_id: int | None,
        token: str,
        send_reply: bool = True,
        attachments: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Run agent for Telegram with live tool progress bubble (auto-hidden on final answer), HTML code blocks, approval buttons, and smart choice buttons."""
        run_key = f"{bot_name}:{chat_id}"
        stop_typing = threading.Event()
        progress_msg_id: int | None = None
        tool_log: list[str] = []
        last_edit_ts: list[float] = [0.0]

        if send_reply and self._is_valid_tg_token(token):
            def _typing_heartbeat() -> None:
                action_url = f"https://api.telegram.org/bot{token}/sendChatAction"
                while not stop_typing.is_set():
                    try:
                        with httpx.Client(timeout=6.0) as c:
                            c.post(action_url, json={"chat_id": chat_id, "action": "typing"})
                    except Exception:
                        pass
                    stop_typing.wait(4.0)

            threading.Thread(target=_typing_heartbeat, name=f"TG-Typing-{chat_id}", daemon=True).start()
            _, progress_msg_id = self._send_telegram_text(
                token,
                chat_id,
                "⏳ กำลังคิดและวิเคราะห์...",
                reply_to_message_id=msg_id,
            )

        def _on_progress_event(et: str, emsg: str) -> None:
            if et not in ("tool_call", "tool_result"):
                return
            if et == "tool_call":
                short = re.sub(r"^\[[^\]]+\]\s*->\s*", "", emsg).strip()[:90]
                tool_log.append(f"⏳ {short}")
            elif et == "tool_result":
                short = re.sub(r"^\[[^\]]+\]\s*<-\s*", "", emsg).strip()[:90]
                if tool_log and tool_log[-1].startswith("⏳"):
                    tool_log[-1] = f"✓ {short}"
                else:
                    tool_log.append(f"✓ {short}")
            if not (send_reply and progress_msg_id and self._is_valid_tg_token(token)):
                return
            now_t = time.time()
            if now_t - last_edit_ts[0] < 1.1:
                return
            last_edit_ts[0] = now_t
            preview_lines = ["⚙️ กำลังใช้เครื่องมือ..."] + tool_log[-6:]
            self._edit_telegram_text(token, chat_id, progress_msg_id, "\n".join(preview_lines))

        # Bind Telegram Approval Inline Keyboard hook on BOTH bound_sid controller (used by execute_chat) and bot_name controller
        bound_sid = self._chat_sessions.get(f"{bot_name}:{chat_id}")
        ctrl_keys = [k for k in (bound_sid, bot_name) if k]
        ctrl_list = []
        seen_cids = set()
        for ck in ctrl_keys:
            cobj = self._get_channel_controller(ck)
            if cobj is not None and id(cobj) not in seen_cids:
                seen_cids.add(id(cobj))
                ctrl_list.append(cobj)
        ctrl = ctrl_list[0] if ctrl_list else None
        prev_appr_cbs = [(cobj, getattr(cobj, "on_approval_requested", None)) for cobj in ctrl_list]
        if ctrl_list and send_reply and self._is_valid_tg_token(token):
            def _tg_appr_cb(appr: dict[str, Any]) -> None:
                kind_lbl = appr.get("kind_label") or appr.get("kind") or "การดำเนินการ"
                target = str(appr.get("target") or appr.get("command") or "")[:350]
                appr_text = f"🔐 **ขออนุญาตดำเนินการ ({kind_lbl})**\n```\n{target}\n```\nแตะเลือกด้านล่างได้เลยครับ:"
                self._send_telegram_text(
                    token,
                    chat_id,
                    appr_text,
                    reply_to_message_id=msg_id,
                    parse_mode="HTML",
                    reply_markup=build_telegram_approval_markup(str(appr.get("id") or "appr")),
                )

            for cobj in ctrl_list:
                cobj.on_approval_requested = _tg_appr_cb

        with self._run_lock:
            self._active_runs[run_key] = True
        try:
            role_used, reply_text = self._run_agent(
                text,
                cfg.default_role,
                channel=bot_name,
                on_progress_event=_on_progress_event,
                attachments=attachments,
                session_id=bound_sid,
                chat_id=chat_id,
            )
        finally:
            stop_typing.set()
            for cobj, pcb in prev_appr_cbs:
                cobj.on_approval_requested = pcb
            with self._run_lock:
                self._active_runs[run_key] = False

        reply_markup = extract_telegram_reply_markup(reply_text)
        sent = False
        if send_reply:
            # Auto-hide tool progress: replace progress bubble cleanly with final formatted answer (preserving code blocks!)
            if progress_msg_id and len(reply_text) <= 3800:
                edited = self._edit_telegram_text(
                    token,
                    chat_id,
                    progress_msg_id,
                    reply_text,
                    parse_mode="HTML",
                    reply_markup=reply_markup,
                )
                if edited:
                    sent = True
                else:
                    self._delete_telegram_message(token, chat_id, progress_msg_id)
                    sent, _ = self._send_telegram_text(
                        token,
                        chat_id,
                        reply_text,
                        reply_to_message_id=msg_id,
                        parse_mode="HTML",
                        reply_markup=reply_markup,
                    )
            else:
                if progress_msg_id:
                    self._delete_telegram_message(token, chat_id, progress_msg_id)
                sent, _ = self._send_telegram_text(
                    token,
                    chat_id,
                    reply_text,
                    reply_to_message_id=msg_id,
                    parse_mode="HTML",
                    reply_markup=reply_markup,
                )
        return {
            "ok": True,
            "channel": bot_name,
            "role": role_used,
            "chat_id": chat_id,
            "reply_to_message_id": msg_id,
            "reply": reply_text,
            "tool_progress_shown": len(tool_log),
            "tool_progress_hidden": True,
            "reply_markup": reply_markup,
            "sent": sent,
        }

    def _handle_telegram_callback_query(
        self,
        cb: dict[str, Any],
        bot_name: str,
        cfg: ChannelConfig,
        token: str,
        send_reply: bool = True,
    ) -> dict[str, Any]:
        """Handle Telegram Inline Keyboard button taps (Approve/Always/Deny, 1/2/3/4, Yes/No, Slash Commands)."""
        cb_id = str(cb.get("id") or "")
        data = str(cb.get("data") or "").strip()
        cb_msg = cb.get("message") or {}
        chat_id = (cb_msg.get("chat") or {}).get("id")
        msg_id = cb_msg.get("message_id")
        orig_text = str(cb_msg.get("text") or "")

        if send_reply:
            self._answer_callback_query(token, cb_id, text="รับคำสั่งแล้วครับ")

        # 1. Approval button: appr:<id>:allow|always|deny
        if data.startswith("appr:"):
            parts = data.split(":")
            decision = parts[-1].lower() if len(parts) >= 3 else "deny"
            approved = decision in ("allow", "always")
            allow_always = decision == "always"
            bsid = self._chat_sessions.get(f"{bot_name}:{chat_id}")
            for ck in dict.fromkeys(k for k in (bsid, bot_name) if k):
                ctrl = self._get_channel_controller(ck)
                if ctrl is not None:
                    ctrl.resolve_approval(approved=approved, allow_always=allow_always)
            status_lbl = "✅ อนุมัติแล้ว" if decision == "allow" else ("🔓 อนุมัติตลอดแล้ว" if allow_always else "❌ ปฏิเสธแล้ว")
            if send_reply and chat_id and msg_id:
                self._edit_telegram_text(token, chat_id, msg_id, f"{orig_text}\n\n{status_lbl}", reply_markup={"inline_keyboard": []})
            return {
                "ok": True,
                "channel": bot_name,
                "callback_query": True,
                "approval_resolved": True,
                "approved": approved,
                "allow_always": allow_always,
                "status": status_lbl,
            }

        # 2. Slash command button: cmd:/profile coder
        if data.startswith("cmd:"):
            slash_cmd = data[4:].strip()
            reply_text, markup = self.handle_slash_command_rich(slash_cmd, bot_name, cfg, chat_id=chat_id, token=token)
            reply_text = reply_text or f"ดำเนินการ {slash_cmd} เรียบร้อยครับ"
            sent = False
            if send_reply and chat_id:
                sent, _ = self._send_telegram_text(token, chat_id, reply_text, reply_to_message_id=msg_id, parse_mode="HTML", reply_markup=markup)
            return {
                "ok": True,
                "channel": bot_name,
                "callback_query": True,
                "slash_command": True,
                "reply": reply_text,
                "sent": sent,
            }

        # 3. Choice button: choice:1 / choice:2 / choice:yes / choice:no
        if data.startswith("choice:"):
            chosen = data[7:].strip()
            if send_reply and chat_id and msg_id:
                self._edit_telegram_text(token, chat_id, msg_id, f"{orig_text}\n\n✓ เลือกแล้ว: {chosen}", reply_markup={"inline_keyboard": []})
            return self._execute_telegram_prompt(chosen, bot_name, cfg, chat_id, msg_id, token, send_reply=send_reply)

        return {"ok": True, "callback_query": True, "ignored": True, "data": data}

