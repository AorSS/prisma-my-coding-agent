"""Persistent Multi-Profile & Multi-Channel JSON Session Manager (workspace_memory/sessions/)."""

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

from src.memory.session_parts.storage_and_migration import SessionManagerMixin01
from src.memory.session_parts.session_io import SessionManagerMixin02
from src.memory.session_parts.metadata_and_artifacts import SessionManagerMixin03
from src.memory.session_parts.transcript_export import SessionManagerMixin04


class SessionManager(SessionManagerMixin01, SessionManagerMixin02, SessionManagerMixin03, SessionManagerMixin04):
    """Manages persistent sessions across Web, TUI, and Bot Channels with profile isolation, search, and export."""

    def __init__(self, workspace_memory_dir: str | Path) -> None:
        self.sessions_dir = Path(workspace_memory_dir).resolve() / "sessions"
        self.sessions_dir.mkdir(parents=True, exist_ok=True)
        self.index_path = self.sessions_dir / "index.json"
        self.active_session_id: str | None = None
        self._lock = threading.RLock()
        self.db = SQLiteSessionStore(Path(workspace_memory_dir).resolve() / "prisma_sessions.db")
        self._migrate_legacy_json_to_sqlite()

