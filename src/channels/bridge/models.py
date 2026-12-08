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


def markdown_to_telegram_html(text: str) -> str:
    """Convert Markdown (including fenced code blocks & inline code) into safe Telegram HTML."""
    if not text:
        return ""
    # 1. Extract fenced code blocks ```lang\n...\n``` first so their contents stay untouched
    code_blocks: list[str] = []

    def _stash_block(m: re.Match[str]) -> str:
        lang = re.sub(r"[^a-zA-Z0-9_+#.-]+", "", (m.group(1) or "").strip())
        body = html_lib.escape(m.group(2).strip("\n"))
        if lang:
            rendered = f'<pre><code class="language-{lang}">{body}</code></pre>'
        else:
            rendered = f"<pre><code>{body}</code></pre>"
        code_blocks.append(rendered)
        return f"\x00CODEBLOCK{len(code_blocks) - 1}\x00"

    working = re.sub(r"```([a-zA-Z0-9_+#.-]*)\n?([\s\S]*?)```", _stash_block, text)

    # 2. Extract inline `code` spans
    inline_codes: list[str] = []

    def _stash_inline(m: re.Match[str]) -> str:
        inline_codes.append(f"<code>{html_lib.escape(m.group(1))}</code>")
        return f"\x00INLINECODE{len(inline_codes) - 1}\x00"

    working = re.sub(r"`([^`\n]+)`", _stash_inline, working)

    # 3. Escape remaining HTML characters
    working = html_lib.escape(working)

    # 4. Basic Markdown formatting: links, bold, italic, headings
    working = re.sub(
        r"\[([^\]]+)\]\((https?://[^\s)]+)\)",
        lambda m: f'<a href="{m.group(2)}">{m.group(1)}</a>',
        working,
    )
    working = re.sub(r"\*\*([^\n*]+?)\*\*", r"<b>\1</b>", working)
    working = re.sub(r"(?<!\*)\*([^\n*]+?)\*(?!\*)", r"<i>\1</i>", working)
    working = re.sub(r"(?m)^#{1,4}\s+(.+)$", r"<b>\1</b>", working)

    # 5. Restore inline code & fenced code blocks
    for i, ic in enumerate(inline_codes):
        working = working.replace(f"\x00INLINECODE{i}\x00", ic)
    for i, cb in enumerate(code_blocks):
        working = working.replace(f"\x00CODEBLOCK{i}\x00", cb)
    return working


def extract_telegram_reply_markup(reply_text: str) -> dict[str, Any] | None:
    """Detect explicit choice prompts (1/2/3/4...), [btn:Label|Prompt], or explicit Yes/No confirmations.

    v87: Strictly avoids attaching noisy 'ตัวเลือก 1 / ตัวเลือก 2' buttons to normal
    numbered explanations, summaries, or step lists that are not asking the user to pick an option.
    """
    if not reply_text:
        return None
    # Ignore anything inside fenced code blocks
    stripped = re.sub(r"```[\s\S]*?```", "", reply_text).strip()
    if not stripped:
        return None

    # 0. Explicit [btn:Label|Prompt] or [action:Label|Prompt] tags
    explicit_btns = re.findall(r"\[(?:btn|action):([^|\]]+)\|([^\]]+)\]", stripped, flags=re.IGNORECASE)
    if explicit_btns:
        rows: list[list[dict[str, str]]] = []
        row: list[dict[str, str]] = []
        for idx, (lbl, prompt) in enumerate(explicit_btns[:6], 1):
            clean_l = lbl.strip()[:30]
            cb = f"choice:{prompt.strip()[:48]}"
            row.append({"text": clean_l, "callback_data": cb})
            if len(row) == 2:
                rows.append(row)
                row = []
        if row:
            rows.append(row)
        return {"inline_keyboard": rows}

    # 1. Detect sequential numbered choices (e.g., 1. ..., 2. ..., 3. ...)
    match_objs = list(re.finditer(r"(?m)^\s*(?:\*\*)?([1-6])[\.\)](?:\*\*)?\s+(.+)$", stripped))
    nums: list[tuple[str, str]] = []
    first_match_start = -1
    last_match_end = -1
    expected = 1
    for m in match_objs:
        num_str, label = m.group(1), m.group(2)
        if int(num_str) == expected:
            if first_match_start == -1:
                first_match_start = m.start()
            last_match_end = m.end()
            clean_lbl = re.sub(r"[*`_]", "", label).strip()
            nums.append((num_str, clean_lbl[:28]))
            expected += 1
        elif nums:
            break

    # Only attach numbered choice buttons when there are 2-6 choices AND the surrounding
    # lead-in or closing text EXPLICITLY asks the user to choose between those numbered options
    # (never trigger on generic '?' / 'ไหม' / 'เลือก' buried inside explanatory text).
    if 2 <= len(nums) <= 6:
        lead_in = stripped[max(0, first_match_start - 200):first_match_start].lower()
        closing = stripped[last_match_end:last_match_end + 260].lower()
        choice_ctx = lead_in + "\n" + closing
        explicit_choice_patterns = (
            r"เลือกตัวเลือก",
            r"เลือกข้อ",
            r"เลือกแบบ",
            r"เลือกทาง",
            r"เลือกอัน",
            r"เลือก\s*1",
            r"เลือกได้เลย",
            r"ข้อไหน",
            r"แบบไหน",
            r"อันไหน",
            r"ทางเลือกไหน",
            r"พิมพ์\s*1",
            r"ตอบ\s*1",
            r"กดเลือก",
            r"1\s*หรือ\s*2",
            r"ต้องการแบบไหน",
            r"อยากได้แบบไหน",
            r"สนใจแบบไหน",
            r"\bchoose\s+(?:an?\s+)?(?:option|one|from|between)\b",
            r"\bselect\s+(?:an?\s+)?(?:option|one|from)\b",
            r"\bpick\s+(?:an?\s+)?(?:option|one)\b",
            r"\bwhich\s+(?:option|one|approach|method)\b",
            r"\breply\s+(?:with\s+)?1\b",
        )
        asks_choice = any(re.search(pat, choice_ctx, flags=re.IGNORECASE) for pat in explicit_choice_patterns)
        if asks_choice:
            rows = []
            row = []
            for n_str, lbl in nums:
                btn_text = f"{n_str}. {lbl}" if len(lbl) <= 22 else f"ตัวเลือก {n_str}"
                row.append({"text": btn_text, "callback_data": f"choice:{n_str}"})
                if len(row) == 2:
                    rows.append(row)
                    row = []
            if row:
                rows.append(row)
            return {"inline_keyboard": rows}

    # 2. Detect explicit Yes / No confirmation questions near the end of the reply
    tail = stripped[-240:].lower()
    yn_patterns = (
        r"\(y/n\)",
        r"\(yes/no\)",
        r"\byes\s*(?:or|/)\s*no\b",
        r"ใช่หรือไม่",
        r"ยืนยันไหม",
        r"ยืนยันหรือไม่",
        r"ต้องการให้ทำต่อไหม",
        r"ดำเนินการต่อ(?:เลย)?ไหม",
        r"อนุมัติไหม",
        r"ตกลงไหม",
    )
    if any(re.search(pat, tail, flags=re.IGNORECASE) for pat in yn_patterns):
        return {
            "inline_keyboard": [
                [
                    {"text": "✅ ใช่ (Yes)", "callback_data": "choice:yes"},
                    {"text": "❌ ไม่ (No)", "callback_data": "choice:no"},
                ]
            ]
        }

    return None


def build_telegram_approval_markup(approval_id: str) -> dict[str, Any]:
    """Build Hermes-style 3-way Approve / Approve Always / Deny inline keyboard for Telegram."""
    aid = (approval_id or "appr")[:24]
    return {
        "inline_keyboard": [
            [
                {"text": "✅ อนุมัติครั้งเดียว", "callback_data": f"appr:{aid}:allow"},
                {"text": "🔓 อนุมัติตลอด", "callback_data": f"appr:{aid}:always"},
            ],
            [
                {"text": "❌ ปฏิเสธ (Deny)", "callback_data": f"appr:{aid}:deny"},
            ],
        ]
    }


@dataclass
class ChannelConfig:
    name: str
    type: str = "custom"                 # telegram | line | facebook | custom
    enabled: bool = False
    bot_token: str = ""
    bot_token_env: str = ""
    channel_secret: str = ""
    verify_token: str = ""
    default_role: str = "prisma"
    mode: str = "polling"               # polling (zero ngrok/tunnel!) | webhook
    public_base_url: str = ""           # optional existing tunnel base URL (e.g. https://xxx.ngrok-free.app)
    extra: dict[str, Any] = field(default_factory=dict)

    def resolved_token(self) -> str:
        raw = (self.bot_token or "").strip()
        if raw and raw != "YOUR_TELEGRAM_BOT_TOKEN":
            return raw
        if self.bot_token_env:
            env_val = (os.environ.get(self.bot_token_env) or "").strip()
            if env_val:
                return env_val
        return raw


def extract_role_override(text: str, default_role: str) -> tuple[str, str]:
    """Allow switching to ANY built-in or custom profile via '@role ...' or '/profile role ...'."""
    stripped = text.strip()
    m = re.match(r"^(?:@|/profile\s+)([a-zA-Z0-9_-]+)\b[\s:]*(.*)$", stripped, flags=re.IGNORECASE | re.DOTALL)
    if m:
        chosen_role = m.group(1).lower()
        clean_text = m.group(2).strip()
        if clean_text:
            return chosen_role, clean_text
    return default_role, stripped

