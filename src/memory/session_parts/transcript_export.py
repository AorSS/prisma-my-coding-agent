"""Modular mixin part 04 for SessionManager."""

from __future__ import annotations

import json
import re
import time
import os
import secrets
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from src.memory.bm25 import rank_bm25
from src.memory.sqlite_store import SQLiteSessionStore
_ASR_GARBAGE_RE = re.compile(r"[\u0600-\u06FF\u0900-\u097F\u0980-\u0D7F]+")
_GREETING_TITLES = {"สวัสดี", "สวัสดีครับ", "สวัสดีค่ะ", "ฮัลโหล", "ฮัลโหล สวัสดีครับ", "hello", "hi", "hey", "test", "เทส", "ครับ", "ค่ะ", "ok", "โอเค"}


class SessionManagerMixin04:
    def read_session_transcript(self, session_id: str, last_n: int = 20) -> str:
        """Return a clean human/AI-readable transcript of any saved session without switching active session."""
        data = self.load_session(session_id, activate=False)
        msgs = [m for m in data.get("l1_messages", []) if m.get("role") in ("user", "assistant")]
        recent = msgs[-max(1, min(last_n, 50)):]
        lines = [
            f"# Session: {data.get('title', session_id)} (`{data['id']}`)",
            f"- Profile: `{data.get('profile_id', 'orchestrator')}` | Channel: `{data.get('channel', 'web')}` | Updated: {data.get('updated_at', '')}",
            "",
        ]
        for m in recent:
            role_label = "User" if m["role"] == "user" else "Assistant"
            content = str(m.get("content") or "").strip()
            if content:
                lines.append(f"**{role_label}:** {content[:1200]}")
        return "\n".join(lines)

    def export_session_markdown(self, session_id: str) -> str:
        """Export full session history including tool call summaries as clean Markdown."""
        data = self.load_session(session_id, activate=False)
        lines = [
            f"# {data.get('title', session_id)}",
            f"- Session ID: `{data['id']}`",
            f"- Profile: `{data.get('profile_id', 'orchestrator')}` | Channel: `{data.get('channel', 'web')}`",
            f"- Updated: {data.get('updated_at', '')}",
            "",
        ]
        for m in data.get("l1_messages", []):
            role = m.get("role", "")
            if role == "user":
                lines.append(f"## User\n{m.get('content', '')}\n")
            elif role == "assistant":
                traces = m.get("_tool_traces") or []
                if traces:
                    lines.append("### Tools Used")
                    for t in traces:
                        lines.append(f"- `{t.get('name')}` ({t.get('status')}, {t.get('elapsed_ms', 0)}ms)")
                    lines.append("")
                if m.get("content"):
                    lines.append(f"## Assistant\n{m.get('content', '')}\n")
        return "\n".join(lines)

