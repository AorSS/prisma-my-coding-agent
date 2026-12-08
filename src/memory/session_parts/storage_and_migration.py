"""Modular mixin part 01 for SessionManager."""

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


class SessionManagerMixin01:
    @staticmethod
    def _now_iso() -> str:
        return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")

    def _migrate_legacy_json_to_sqlite(self) -> None:
        """One-time seamless migration of any legacy sessions/sess_*.json files into SQLite."""
        try:
            existing = {s["id"] for s in self.db.list_sessions()}
            for f in sorted(self.sessions_dir.glob("sess_*.json")):
                if f.stem in existing:
                    continue
                try:
                    data = json.loads(f.read_text(encoding="utf-8"))
                    if isinstance(data, dict) and data.get("id"):
                        self.db.upsert_session(data)
                except Exception:
                    continue
        except Exception:
            pass

    def search_sqlite(self, query: str, profile_id: str | None = None, limit: int = 12) -> list[dict[str, Any]]:
        """Fast SQLite cross-session full-text search across raw chat messages."""
        return self.db.search_messages(query, profile_id=profile_id, limit=limit)

    def _load_index(self) -> dict[str, Any]:
        if not self.index_path.exists():
            return {"active_session_id": None, "sessions": []}
        try:
            return json.loads(self.index_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {"active_session_id": None, "sessions": []}

    def _write_json_atomic(self, path: Path, data: dict[str, Any]) -> None:
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, path)

    def _save_index(self, data: dict[str, Any]) -> None:
        self._write_json_atomic(self.index_path, data)

    def _session_file(self, session_id: str) -> Path:
        safe_id = Path(session_id).name
        return self.sessions_dir / f"{safe_id}.json"

    def create_session(
        self,
        title: str = "New Session",
        profile_id: str = "orchestrator",
        channel: str = "web",
        activate: bool = True,
    ) -> dict[str, Any]:
        """Create a new persistent session tagged with profile_id and channel."""
        stamp = datetime.now(timezone.utc).astimezone().strftime("%Y%m%d_%H%M%S")
        session_id = f"sess_{stamp}_{secrets.token_hex(2)}"
        now = self._now_iso()
        prof = (profile_id or "orchestrator").strip().lower()
        ch = (channel or "web").strip().lower()

        payload: dict[str, Any] = {
            "id": session_id,
            "title": title.strip() or "New Session",
            "profile_id": prof,
            "channel": ch,
            "pinned": False,
            "summary": "",
            "auto_titled": False,
            "created_at": now,
            "updated_at": now,
            "message_count": 0,
            "loaded_skills": [],
            "l1_messages": [],
            "raw_messages": [],
        }
        self._write_json_atomic(self._session_file(session_id), payload)
        self.db.upsert_session(payload, raw_messages=[], llm_messages=[])
        if activate:
            self.db.set_meta("active_session_id", session_id)

        index = self._load_index()
        if activate:
            index["active_session_id"] = session_id
            self.active_session_id = session_id
        index.setdefault("sessions", []).append(
            {
                "id": session_id,
                "title": payload["title"],
                "profile_id": prof,
                "channel": ch,
                "pinned": False,
                "summary": "",
                "created_at": now,
                "updated_at": now,
                "message_count": 0,
            }
        )
        self._save_index(index)
        return payload

    def ensure_active_session(self) -> dict[str, Any]:
        """Resume the last active session if present; otherwise recover newest existing session before creating a new one."""
        with self._lock:
            index = self._load_index()
            active_id = self.active_session_id or index.get("active_session_id")
            if active_id and self._session_file(active_id).exists():
                return self.load_session(active_id)
            # Recover newest existing session in index (prevents resetting to a blank session on restart)
            for item in self.list_sessions():
                sid = item.get("id")
                if sid and self._session_file(sid).exists():
                    return self.load_session(sid)
            # Recover directly from sessions/*.json if index.json was missing/reset
            disk_files = sorted(
                self.sessions_dir.glob("sess_*.json"),
                key=lambda p: p.stat().st_mtime,
                reverse=True,
            )
            for f in disk_files:
                try:
                    return self.load_session(f.stem)
                except Exception:
                    continue
            return self.create_session(title="Default Session", profile_id="prisma", channel="web")

    def save_session(
        self,
        l1_messages: list[dict[str, Any]],
        loaded_skills: list[str] | None = None,
        title: str | None = None,
        profile_id: str | None = None,
        channel: str | None = None,
        session_id: str | None = None,
        allow_empty: bool = False,
        raw_messages: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Persist L1 messages (including _tool_traces & ts) and metadata atomically to session JSON."""
        with self._lock:
            return self._save_session_locked(
                l1_messages=l1_messages,
                loaded_skills=loaded_skills,
                title=title,
                profile_id=profile_id,
                channel=channel,
                session_id=session_id,
                allow_empty=allow_empty,
                raw_messages=raw_messages,
            )

