"""Modular mixin part 04 for BotBridgeManager."""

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


class BotBridgeManagerMixin04:
    def handle_slash_command(
        self,
        text: str,
        channel_name: str,
        cfg: ChannelConfig,
        chat_id: Any = None,
        token: str = "",
    ) -> str | None:
        """Handle `/` commands natively like Hermes Agent. Returns reply string or None if normal prompt."""
        stripped = text.strip()
        if not stripped.startswith("/"):
            return None
        parts = stripped.split(None, 1)
        cmd = parts[0].lower().split("@", 1)[0]
        arg = parts[1].strip() if len(parts) > 1 else ""

        if cmd in ("/start", "/help"):
            lines = ["คำสั่งที่ใช้ได้ทันที (Hermes-Style Slash Commands):"]
            for item in TELEGRAM_SLASH_COMMANDS:
                lines.append(f"/{item['command']} — {item['description']}")
            lines.append("\nเคล็ดลับ: พิมพ์ `/` เพื่อเลือกคำสั่งจากเมนู หรือส่งข้อความแทรกขณะบอทกำลังคิดได้ทันที")
            return "\n".join(lines)

        if cmd == "/stop":
            ctrl = self._get_channel_controller(channel_name)
            if ctrl is not None:
                ctrl.stop()
                return "หยุดการทำงานที่กำลังรันอยู่ทันทีแล้วครับ"
            return "ไม่มีงานที่กำลังรันอยู่ในขณะนี้ครับ"

        orch = self.orchestrator
        if orch is None:
            return f"รับคำสั่ง {cmd} แล้ว (โหมด Dry-Run ยังไม่ได้เชื่อมต่อ Orchestrator)"

        if cmd == "/status":
            tu = orch.get_token_usage()
            ram = orch.get_ram_stats()
            rm = orch.get_profile_config(cfg.default_role).models.for_role(cfg.default_role)
            return (
                f"สถานะระบบ ({channel_name})\n"
                f"• โปรไฟล์ประจำช่อง: @{cfg.default_role}\n"
                f"• โมเดล: {rm.display_name}\n"
                f"• Token: {tu['current_tokens']:,} / {tu['max_tokens']:,} ({int(round(tu['ratio']*100))}%)\n"
                f"• RAM: {ram['rss_mb']} / {ram['max_ram_mb']} MB"
            )

        if cmd == "/models":
            lines = ["โมเดลที่ตั้งค่าไว้:"]
            for r in ("orchestrator", "architect", "coder", "qa_reviewer", "compressor"):
                lines.append(f"• {r}: {orch.config.models.for_role(r).display_name}")
            return "\n".join(lines)

        if cmd == "/model":
            if not arg:
                return "วิธีใช้: /model <provider:model> หรือ /model <role> <provider:model>"
            sub = arg.split(None, 1)
            if len(sub) == 2 and sub[0].lower() in ("orchestrator", "architect", "coder", "qa_reviewer", "compressor"):
                return orch.set_role_model(sub[0], sub[1])
            return orch.set_role_model(cfg.default_role, arg)

        if cmd == "/profiles":
            profs = orch.list_profiles()
            return "โปรไฟล์ AI ทั้งหมด:\n" + "\n".join(f"• @{p['name']} — {p['summary'][:70]}" for p in profs)

        if cmd == "/profile":
            if not arg:
                return f"โปรไฟล์ปัจจุบันของช่องนี้: @{cfg.default_role} (พิมพ์ /profile <ชื่อ> เพื่อเปลี่ยน)"
            if " " in arg:
                return None
            safe = re.sub(r"[^a-zA-Z0-9_-]+", "", arg.lower())
            if not (orch.profiles_dir / f"{safe}.md").exists():
                return f"ไม่พบโปรไฟล์ '@{safe}' (พิมพ์ /profiles เพื่อดูรายชื่อทั้งหมด)"
            cfg.default_role = safe
            return f"สลับโปรไฟล์ประจำช่อง {channel_name} เป็น @{safe} เรียบร้อยครับ"

        if cmd == "/skills":
            skills = orch.get_profile_skill_manager(cfg.default_role).discover(include_disabled=True)
            if not skills:
                return "ยังไม่มีสกิลในระบบ"
            return "สกิลทั้งหมด:\n" + "\n".join(
                f"• {s.name} ({'เปิด' if s.enabled else 'ปิด'}) — {s.description[:70]}" for s in skills
            )

        if cmd == "/sessions":
            items = orch.session_manager.list_sessions(channel=channel_name)[:8]
            if not items:
                items = orch.session_manager.list_sessions()[:8]
            return "ประวัติห้องแชทล่าสุด:\n" + "\n".join(
                f"• {s['title']} (@{s.get('profile_id', 'orchestrator')}, {s.get('message_count', 0)} ข้อความ)" for s in items
            )

        if cmd == "/new":
            room_title = arg or f"{channel_name} Chat"
            sess = orch.session_manager.create_session(
                title=room_title,
                profile_id=cfg.default_role,
                channel=channel_name,
                activate=False,
            )
            if chat_id is not None:
                self._chat_sessions[f"{channel_name}:{chat_id}"] = sess["id"]
            prof_cfg = orch.get_profile_config(cfg.default_role) if hasattr(orch, "get_profile_config") else orch.config
            model_name = prof_cfg.models.for_role(cfg.default_role).display_name
            return (
                f"🚀 New Session created successfully!\n"
                f"- Room: {sess['title']} (`{sess['id']}`)\n"
                f"- Profile: @{cfg.default_role}\n"
                f"- Model: {model_name}\n"
                f"- Channel: Telegram ({channel_name})"
            )

        if cmd in ("/reset", "/clear"):
            s_key = f"{channel_name}:{chat_id}" if chat_id is not None else ""
            target_sid = self._chat_sessions.get(s_key) if s_key else None
            if target_sid:
                try:
                    ch_sess = orch.session_manager.load_session(target_sid, activate=False)
                except Exception:
                    ch_sess = orch.session_manager.find_or_create_channel_session(channel=channel_name, profile_id=cfg.default_role)
            else:
                ch_sess = orch.session_manager.find_or_create_channel_session(channel=channel_name, profile_id=cfg.default_role)
            orch.session_manager.save_session(
                l1_messages=[],
                raw_messages=[],
                profile_id=cfg.default_role,
                channel=channel_name,
                session_id=ch_sess["id"],
                allow_empty=True,
            )
            if s_key:
                self._chat_sessions[s_key] = ch_sess["id"]
            return (
                f"🔄 Session reset successfully! Ready for a fresh start.\n"
                f"- Room: {ch_sess.get('title', channel_name)} (`{ch_sess['id']}`)\n"
                f"- Profile: @{cfg.default_role}"
            )

        if cmd == "/rename":
            if not arg:
                return "วิธีใช้: /rename <ชื่อห้องใหม่>"
            ch_sess = orch.session_manager.find_or_create_channel_session(channel=channel_name, profile_id=cfg.default_role)
            orch.session_manager.rename_session(ch_sess["id"], arg)
            tg_note = ""
            is_private_tg = False
            try:
                is_private_tg = int(chat_id) > 0
            except (TypeError, ValueError):
                is_private_tg = False
            if cfg.type == "telegram" and chat_id and token and token != "YOUR_TELEGRAM_BOT_TOKEN":
                if is_private_tg:
                    tg_note = " (แชทส่วนตัว 1-on-1: อัปเดตชื่อ Session ใน Prisma เรียบร้อย)"
                else:
                    try:
                        with httpx.Client(timeout=10.0) as client:
                            r = client.post(
                                f"https://api.telegram.org/bot{token}/setChatTitle",
                                json={"chat_id": chat_id, "title": arg[:120]},
                            )
                            if r.is_success:
                                tg_note = " (อัปเดตชื่อกลุ่ม Telegram แล้ว)"
                    except Exception:
                        pass
            return f"เปลี่ยนชื่อห้องแชทเป็น '{arg}' เรียบร้อยแล้วครับ{tg_note}"

        if cmd == "/compact":
            # v111: Compact THIS Telegram channel's own session (not the Web UI's active session!)
            ch_s = orch.session_manager.find_or_create_channel_session(channel=channel_name, profile_id=cfg.default_role)
            sid_c = ch_s["id"]
            prof_cfg_c = orch.get_profile_config(cfg.default_role)
            from src.memory.memory_manager import MemoryManager as _MM
            tg_mem = _MM(
                role=cfg.default_role,
                config=prof_cfg_c,
                profiles_dir=orch.profiles_dir,
                workspace_memory_dir=orch.memory_dir,
                summarize_fn=orch.get_profile_summarize_fn(cfg.default_role),
                skill_manager=orch.get_profile_skill_manager(cfg.default_role),
            )
            tg_mem.l1_messages = list(ch_s.get("l1_messages") or [])
            tg_mem.active_session_meta = {"id": sid_c, "session_id": sid_c, "title": ch_s.get("title", ""), "channel": channel_name}
            compacted_flag, _ = tg_mem.compact_l1_to_l2(force=True)
            if compacted_flag:
                orch.session_manager.save_session(
                    l1_messages=tg_mem.l1_messages,
                    profile_id=cfg.default_role,
                    channel=channel_name,
                    session_id=sid_c,
                    allow_empty=True,
                )
            res = orch.cleanup_memory(force_compact=False)
            return f"บีบอัดบริบทห้อง Telegram ({channel_name}) เข้าพีระมิดความจำ (L0->L1->L2->L3) และล้าง RAM เรียบร้อย (RAM: {res['rss_before_mb']} -> {res['rss_after_mb']} MB)"

        if cmd == "/context":
            ch_s = orch.session_manager.find_or_create_channel_session(channel=channel_name, profile_id=cfg.default_role)
            sid_c = ch_s["id"]
            raw_c = len(ch_s.get("raw_messages") or ch_s.get("l1_messages") or [])
            l0_c = len(ch_s.get("l1_messages") or [])
            snap = orch.memory.pyramid.get_inspector_snapshot(sid_c, l0_count=l0_c, raw_total=raw_c, token_usage=orch.get_token_usage())
            cnt = snap["counts"]
            tu = snap["token_usage"]
            lines = [
                f"🧠 สถานะความจำ 5 ชั้น ({channel_name})",
                f"• L0 แชทสด: {cnt['l0_recent']} ข้อความ",
                f"• L1 รายตอน (ละเอียด): {cnt['l1_active']}/{snap['limits']['l1_max']} ชุด",
                f"• L2 บทสรุป (กลาง): {cnt['l2_active']}/{snap['limits']['l2_max']} ชุด",
                f"• L3 ภาพรวมห้อง: {cnt['l3_active']}/{snap['limits']['l3_max']} ชุด",
                f"• L4 คลังถาวร SQLite: {cnt['l4_raw_messages']} ข้อความดิบ + {cnt['l4_archived_nodes']} การ์ดเก่า",
                f"• ★ หมุดสำคัญ (Anchors): {cnt['anchors']} หมุด",
                f"• Token: {tu.get('current_tokens', 0):,} / {tu.get('max_request_tokens', 0):,}",
            ]
            if snap["anchors"]:
                lines.append("\n★ หมุดที่ปักไว้:")
                for a in snap["anchors"][:5]:
                    lines.append(f"  - [{a['id']}] {a['content'][:90]}")
            return "\n".join(lines)

        if cmd == "/pin":
            if not arg:
                return "วิธีใช้: /pin <ข้อความสำคัญที่ต้องการปักหมุดถาวร> (เช่น /pin ใช้ Cloudflare Named Tunnel แทน ngrok)"
            ch_s = orch.session_manager.find_or_create_channel_session(channel=channel_name, profile_id=cfg.default_role)
            anc = orch.memory.pyramid.pin_anchor(
                session_id=ch_s["id"],
                profile_id=cfg.default_role,
                title=arg[:48],
                content=arg,
                always_on=True,
            )
            return f"★ ปักหมุดความจำถาวรเรียบร้อย [{anc['id']}]\n{anc['content']}\nคีย์เวิร์ด: {', '.join(anc['keywords']) or '-'}"

        if cmd == "/cron":
            if arg.lower().startswith("run "):
                jid = arg.split(None, 1)[1].strip()
                return orch.cron_manager.manage_cron_tool(action="run", profile_id=cfg.default_role, job_id=jid)
            return orch.cron_manager.manage_cron_tool(action="list", profile_id=cfg.default_role)

        if cmd == "/logs":
            logs = orch.structured_logs.read_recent_audit(8)
            if not logs:
                return "ยังไม่มีรายการ Log ล่าสุด"
            return "Log ล่าสุด:\n" + "\n".join(
                f"• [{str(x.get('ts', ''))[11:19]}] {x.get('type')}: {str(x.get('summary', ''))[:90]}" for x in logs
            )

        return None

