"""Modular mixin part 01 for BotBridgeManager."""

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


class BotBridgeManagerMixin01:
    def list_channels(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for name, cfg in self.channels.items():
            tok = cfg.resolved_token()
            masked = (tok[:4] + "..." + tok[-4:]) if len(tok) > 10 else ("(set)" if tok else "(empty)")
            wh = (
                f"/api/webhooks/{cfg.type}/{name}"
                if cfg.type in ("telegram", "line", "facebook")
                else f"/api/webhooks/custom/{name}"
            )
            st = self._channel_status.get(name, {})
            conflicts = self.find_token_conflicts(name, tok) if (cfg.type == "telegram" and tok) else []
            out.append(
                {
                    "name": name,
                    "type": cfg.type,
                    "enabled": cfg.enabled,
                    "token_preview": masked,
                    "default_role": cfg.default_role,
                    "mode": cfg.mode,
                    "public_base_url": cfg.public_base_url,
                    "polling_active": bool(name in self._poller_threads and self._poller_threads[name].is_alive()),
                    "bot_username": st.get("bot_username", ""),
                    "last_error": st.get("last_error", ""),
                    "last_http_status": st.get("last_http_status"),
                    "last_poll_ok_at": st.get("last_poll_ok_at", ""),
                    "webhook_url_live": st.get("webhook_url", ""),
                    "webhook_last_error": st.get("webhook_last_error", ""),
                    "token_conflicts": conflicts,
                    "webhook_path": wh,
                    "webhook_full_url": (f"{cfg.public_base_url.rstrip('/')}{wh}" if cfg.public_base_url else wh),
                    "slash_commands": [c["command"] for c in TELEGRAM_SLASH_COMMANDS],
                }
            )
        return out

    def update_channel(self, name: str, updates: dict[str, Any]) -> ChannelConfig:
        if name not in self.channels:
            self.channels[name] = ChannelConfig(name=name, type=str(updates.get("type", "custom")))
        cfg = self.channels[name]
        for key in ("type", "enabled", "bot_token", "bot_token_env", "channel_secret", "verify_token", "default_role", "mode", "public_base_url"):
            if key in updates and updates[key] is not None:
                setattr(cfg, key, updates[key])
        return cfg

    def register_telegram_commands(self, bot_name: str = "telegram") -> tuple[bool, str]:
        """Register native `/` command picker across private & group chats AND enable the Telegram Menu button."""
        cfg = self.channels.get(bot_name)
        if not cfg:
            return False, f"Bot '{bot_name}' not found."
        token = cfg.resolved_token()
        if not token or token == "YOUR_TELEGRAM_BOT_TOKEN":
            return False, "Telegram bot token is not configured."
        try:
            with httpx.Client(timeout=15.0) as client:
                ok_any = False
                last_err = ""
                for scope in (
                    None,
                    {"type": "all_private_chats"},
                    {"type": "all_group_chats"},
                ):
                    payload: dict[str, Any] = {"commands": TELEGRAM_SLASH_COMMANDS}
                    if scope is not None:
                        payload["scope"] = scope
                    r = client.post(
                        f"https://api.telegram.org/bot{token}/setMyCommands",
                        json=payload,
                    )
                    if r.is_success:
                        ok_any = True
                    else:
                        last_err = r.text[:200]
                # Enable the native `/` Menu button right next to the chat input bar
                try:
                    client.post(
                        f"https://api.telegram.org/bot{token}/setChatMenuButton",
                        json={"menu_button": {"type": "commands"}},
                    )
                except Exception:
                    pass
                return ok_any, ("OK: Registered Telegram `/` command menu & Menu button." if ok_any else last_err)
        except Exception as exc:
            return False, f"ERROR: {exc}"

    def _set_channel_status(self, bot_name: str, **fields: Any) -> None:
        st = self._channel_status.setdefault(bot_name, {})
        st.update(fields)

    def find_token_conflicts(self, bot_name: str, token: str) -> list[dict[str, str]]:
        """Detect if another enabled channel in Prisma already uses the exact same Telegram token."""
        tok = (token or "").strip()
        if not tok or not self._is_valid_tg_token(tok):
            return []
        conflicts: list[dict[str, str]] = []
        for other_name, other_cfg in self.channels.items():
            if other_name == bot_name or not other_cfg.enabled:
                continue
            if other_cfg.type == "telegram" and other_cfg.resolved_token() == tok:
                conflicts.append({"channel": other_name, "default_role": other_cfg.default_role})
        return conflicts

    def remove_channel(self, name: str) -> bool:
        self.stop_telegram_polling(name)
        self._channel_status.pop(name, None)
        return self.channels.pop(name, None) is not None

    def diagnose_telegram(self, bot_name: str = "telegram") -> dict[str, Any]:
        """Run live Telegram health check: token validity (getMe), webhook/tunnel status (getWebhookInfo), token conflicts, and poller liveness."""
        cfg = self.channels.get(bot_name)
        if not cfg:
            return {"ok": False, "channel": bot_name, "error": f"ไม่พบช่องทางบอท '{bot_name}'"}
        if cfg.type != "telegram":
            return {"ok": False, "channel": bot_name, "error": f"ช่องทาง '{bot_name}' เป็นประเภท '{cfg.type}' ไม่ใช่ telegram"}
        token = cfg.resolved_token()
        conflicts = self.find_token_conflicts(bot_name, token)
        polling_active = bool(bot_name in self._poller_threads and self._poller_threads[bot_name].is_alive())
        st = dict(self._channel_status.get(bot_name, {}))
        res: dict[str, Any] = {
            "ok": False,
            "channel": bot_name,
            "enabled": cfg.enabled,
            "mode": cfg.mode or "polling",
            "default_role": cfg.default_role,
            "polling_active": polling_active,
            "token_configured": self._is_valid_tg_token(token),
            "token_conflicts": conflicts,
            "bot_username": st.get("bot_username", ""),
            "last_error": st.get("last_error", ""),
            "last_http_status": st.get("last_http_status"),
            "last_poll_ok_at": st.get("last_poll_ok_at", ""),
            "webhook_info": {},
            "recommendations": [],
        }
        if not cfg.enabled:
            res["recommendations"].append("ช่องทางนี้ถูกปิดใช้งาน (enabled=false) — กรุณาเปิดใช้งานก่อน")
        if not self._is_valid_tg_token(token):
            res["error"] = "ยังไม่ได้ตั้งค่า Telegram Bot Token หรือรูปแบบ Token ไม่ถูกต้อง"
            res["recommendations"].append("ขอ Token จาก @BotFather (รูปแบบ 123456:ABC...) แล้วบันทึกใหม่")
            return res
        if conflicts:
            c_txt = ", ".join(f"{c['channel']} (@{c['default_role']})" for c in conflicts)
            res["recommendations"].append(
                f"พบ Token ซ้ำกับช่องทางอื่นใน Prisma: {c_txt} — 1 บอท Telegram ใช้ได้ 1 โปรไฟล์เท่านั้น กรุณาสร้างบอทแยกใน @BotFather หรือปิดช่องทางซ้ำ"
            )
        try:
            with httpx.Client(timeout=10.0) as client:
                me_r = client.get(f"https://api.telegram.org/bot{token}/getMe")
                if me_r.is_success:
                    me_data = me_r.json().get("result") or {}
                    uname = me_data.get("username", "")
                    res["bot_username"] = f"@{uname}" if uname else ""
                    res["bot_id"] = me_data.get("id")
                    self._set_channel_status(bot_name, bot_username=res["bot_username"], bot_id=res["bot_id"])
                else:
                    err_msg = f"HTTP {me_r.status_code}: {me_r.text[:180]}"
                    if me_r.status_code == 401:
                        err_msg = "HTTP 401 Unauthorized: Bot Token ไม่ถูกต้องหรือถูก Revoke จาก @BotFather"
                    res["error"] = err_msg
                    self._set_channel_status(bot_name, last_error=err_msg, last_http_status=me_r.status_code)
                    res["recommendations"].append("ตรวจสอบ Token จาก @BotFather อีกครั้ง")
                    return res

                wh_r = client.get(f"https://api.telegram.org/bot{token}/getWebhookInfo")
                if wh_r.is_success:
                    wh_data = wh_r.json().get("result") or {}
                    wh_url = str(wh_data.get("url") or "")
                    wh_err = str(wh_data.get("last_error_message") or "")
                    res["webhook_info"] = {
                        "url": wh_url,
                        "pending_update_count": wh_data.get("pending_update_count", 0),
                        "last_error_message": wh_err,
                    }
                    self._set_channel_status(bot_name, webhook_url=wh_url, webhook_last_error=wh_err)
                    if (cfg.mode or "polling").lower() == "polling" and wh_url:
                        res["recommendations"].append(f"มี Webhook เก่าค้างอยู่ที่ {wh_url} — กดเริ่ม Polling ใหม่ระบบจะลบ Webhook ค้างให้")
                    if (cfg.mode or "polling").lower() == "webhook":
                        if not wh_url:
                            res["recommendations"].append("โหมด Webhook ยังไม่ได้ผูก URL — กรุณาใส่ HTTPS Tunnel URL (ngrok/Cloudflare) แล้วกดผูก Webhook")
                        elif wh_err:
                            res["recommendations"].append(f"Telegram ส่งเข้า Tunnel ไม่สำเร็จ: {wh_err} — ตรวจสอบว่า Tunnel/ngrok ยังเปิดอยู่และชี้มาที่พอร์ต Prisma")
        except Exception as exc:
            err_msg = f"เชื่อมต่อ api.telegram.org ไม่สำเร็จ: {exc}"
            res["error"] = err_msg
            self._set_channel_status(bot_name, last_error=err_msg)
            res["recommendations"].append("ตรวจสอบอินเทอร์เน็ตหรือ Firewall/Proxy ของเครื่อง")
            return res

        if (cfg.mode or "polling").lower() == "polling" and cfg.enabled and not polling_active:
            res["recommendations"].append("ตัวรับข้อความ Polling ยังไม่ได้รัน — กดเริ่ม Polling หรือเรียก manage_channel(action='start_polling')")
        if res.get("last_http_status") == 409:
            res["recommendations"].append("พบ HTTP 409 Conflict: มีโปรแกรมอื่น (เช่น Hermes หรือ Prisma อีกอินสแตนซ์) ใช้ Token เดียวกันแย่ง getUpdates อยู่")

        mode_low = (cfg.mode or "polling").lower()
        res["ok"] = bool(
            cfg.enabled
            and res["bot_username"]
            and not conflicts
            and ((mode_low == "polling" and polling_active and res.get("last_http_status") != 409) or (mode_low == "webhook" and bool(res["webhook_info"].get("url"))))
        )
        return res

