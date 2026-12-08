"""Modular mixin part 02 for SessionManager."""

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


class SessionManagerMixin02:
    def _save_session_locked(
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
        target_id = session_id or self.active_session_id
        if not target_id:
            self.ensure_active_session()
            target_id = self.active_session_id
        assert target_id is not None

        path = self._session_file(target_id)
        if path.exists():
            payload = json.loads(path.read_text(encoding="utf-8"))
        else:
            payload = {
                "id": target_id,
                "title": title or "Session",
                "profile_id": (profile_id or "orchestrator").strip().lower(),
                "channel": (channel or "web").strip().lower(),
                "pinned": False,
                "created_at": self._now_iso(),
            }

        now = self._now_iso()
        if title:
            payload["title"] = title.strip()
        if profile_id:
            payload["profile_id"] = profile_id.strip().lower()
        if channel:
            payload["channel"] = channel.strip().lower()
        payload.setdefault("profile_id", "orchestrator")
        payload.setdefault("channel", "web")
        payload.setdefault("pinned", False)
        payload.setdefault("summary", "")
        payload.setdefault("auto_titled", False)
        # Guard: never silently wipe an existing non-empty session on disk with an empty list unless explicitly requested
        existing_msgs = payload.get("l1_messages") or []
        effective_msgs = existing_msgs if (not l1_messages and existing_msgs and not allow_empty) else l1_messages
        if loaded_skills is not None:
            payload["loaded_skills"] = list(dict.fromkeys(loaded_skills))
        payload["l1_messages"] = [{k: v for k, v in m.items() if k != "images"} for m in effective_msgs]
        existing_raw = payload.get("raw_messages") or []
        if raw_messages is not None:
            if not allow_empty and existing_raw and len(raw_messages) < len(existing_raw):
                # v129 DATA-LOSS GUARD: never let a stale/desynced RAM buffer overwrite longer UI history!
                existing_keys = {(str(m.get("role") or ""), str(m.get("content") or "")) for m in existing_raw}
                merged_raw = list(existing_raw)
                for m in raw_messages:
                    k_m = (str(m.get("role") or ""), str(m.get("content") or ""))
                    if k_m not in existing_keys:
                        merged_raw.append(m)
                        existing_keys.add(k_m)
                eff_raw = merged_raw
            else:
                eff_raw = existing_raw if (not raw_messages and existing_raw and not allow_empty) else raw_messages
        else:
            eff_raw = existing_raw if len(existing_raw) > len(effective_msgs) else effective_msgs
        new_raw_clean = [{k: v for k, v in m.items() if k != "images"} for m in eff_raw]
        old_cnt = int(payload.get("message_count") or len(existing_raw) or 0)
        new_cnt = max(len(new_raw_clean), len(payload["l1_messages"]))
        # Only bump updated_at when messages actually changed or session has no timestamp yet (stops sidebar jumping!)
        if new_cnt != old_cnt or not payload.get("updated_at"):
            payload["updated_at"] = now
        payload["raw_messages"] = new_raw_clean
        payload["message_count"] = new_cnt

        self._write_json_atomic(path, payload)
        self.db.upsert_session(payload, raw_messages=payload["raw_messages"], llm_messages=payload["l1_messages"])

        index = self._load_index()
        if session_id is None:
            index["active_session_id"] = target_id
        found = False
        for item in index.get("sessions", []):
            if item["id"] == target_id:
                item["title"] = payload["title"]
                item["profile_id"] = payload["profile_id"]
                item["channel"] = payload["channel"]
                item["pinned"] = bool(payload.get("pinned", False))
                item["summary"] = str(payload.get("summary") or item.get("summary") or "")
                item["updated_at"] = payload["updated_at"]
                item["message_count"] = payload["message_count"]
                found = True
                break
        if not found:
            index.setdefault("sessions", []).append(
                {
                    "id": target_id,
                    "title": payload["title"],
                    "profile_id": payload["profile_id"],
                    "channel": payload["channel"],
                    "pinned": bool(payload.get("pinned", False)),
                    "summary": str(payload.get("summary") or ""),
                    "created_at": payload.get("created_at", now),
                    "updated_at": now,
                    "message_count": payload["message_count"],
                }
            )
        self._save_index(index)
        return payload

    def _resolve_session_id(self, session_id: str) -> str:
        index = self._load_index()
        for item in index.get("sessions", []):
            if item["id"] == session_id or item["id"].startswith(session_id):
                return item["id"]
        candidate = self._session_file(session_id)
        if candidate.exists():
            return session_id
        raise FileNotFoundError(f"Session '{session_id}' not found.")

    def load_session(self, session_id: str, activate: bool = True) -> dict[str, Any]:
        """Load an existing session by full or prefix ID (SQLite primary, JSON fallback)."""
        db_row = self.db.load_session(session_id)
        if db_row is not None:
            matched_id = db_row["id"]
            payload = db_row
        else:
            matched_id = self._resolve_session_id(session_id)
            path = self._session_file(matched_id)
            payload = json.loads(path.read_text(encoding="utf-8"))
            payload.setdefault("raw_messages", list(payload.get("l1_messages") or []))
            self.db.upsert_session(payload)
        payload.setdefault("profile_id", "orchestrator")
        payload.setdefault("channel", "web")
        payload.setdefault("pinned", False)
        payload.setdefault("summary", "")
        payload.setdefault("auto_titled", False)
        if activate:
            self.active_session_id = matched_id
            index = self._load_index()
            index["active_session_id"] = matched_id
            self._save_index(index)
            self.db.set_meta("active_session_id", matched_id)
        return payload

    def list_sessions(
        self,
        profile_id: str | None = None,
        channel: str | None = None,
        query: str | None = None,
    ) -> list[dict[str, Any]]:
        """Return saved sessions filtered optionally by profile_id, channel, or title query (pinned first, newest first)."""
        index = self._load_index()
        sessions = list(index.get("sessions", []))
        for s in sessions:
            s.setdefault("profile_id", "orchestrator")
            s.setdefault("channel", "web")
            s.setdefault("pinned", False)
            s.setdefault("summary", "")
        if profile_id:
            pf = profile_id.strip().lower()
            sessions = [s for s in sessions if s.get("profile_id", "orchestrator").lower() == pf]
        if channel:
            ch = channel.strip().lower()
            sessions = [s for s in sessions if s.get("channel", "web").lower() == ch]
        if query:
            q = query.strip().lower()
            sessions = [s for s in sessions if q in s.get("title", "").lower() or q in s.get("id", "").lower()]
        sessions.sort(key=lambda s: (1 if s.get("pinned") else 0, s.get("updated_at", "")), reverse=True)
        return sessions

    def rename_session(self, session_id: str, new_title: str) -> dict[str, Any]:
        matched_id = self._resolve_session_id(session_id)
        clean_title = new_title.strip()
        if not clean_title:
            raise ValueError("New session title must not be empty.")
        path = self._session_file(matched_id)
        payload = json.loads(path.read_text(encoding="utf-8"))
        payload["title"] = clean_title
        payload["manual_title"] = True
        payload["updated_at"] = self._now_iso()
        self._write_json_atomic(path, payload)
        self.db.upsert_session(payload)

        index = self._load_index()
        for item in index.get("sessions", []):
            if item["id"] == matched_id:
                item["title"] = clean_title
                item["updated_at"] = payload["updated_at"]
                break
        self._save_index(index)
        return payload

