"""Modular mixin part 03 for SessionManager."""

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


class SessionManagerMixin03:
    def update_session_metadata(
        self,
        session_id: str,
        title: str | None = None,
        summary: str | None = None,
        only_if_generic_title: bool = True,
    ) -> dict[str, Any]:
        """Background-safe update for auto-generated session title and hover summary."""
        generic_titles = {"new session", "default session", "แชทใหม่", "session", "tui session"}
        with self._lock:
            matched_id = self._resolve_session_id(session_id)
            path = self._session_file(matched_id)
            payload = json.loads(path.read_text(encoding="utf-8"))
            changed = False
            if title and title.strip():
                cur_raw = str(payload.get("title") or "").strip()
                cur_t = cur_raw.lower()
                is_garbage = bool(_ASR_GARBAGE_RE.search(cur_raw)) or len(cur_raw) <= 2 or cur_t in _GREETING_TITLES
                is_generic = (
                    cur_t in generic_titles
                    or cur_t.endswith(" chat")
                    or payload.get("auto_titled", False)
                    or is_garbage
                ) and not payload.get("manual_title", False)
                clean_new = _ASR_GARBAGE_RE.sub("", title).strip()
                if clean_new and (not only_if_generic_title or is_generic):
                    title = clean_new
                    payload["title"] = title.strip()[:60]
                    payload["auto_titled"] = True
                    changed = True
            if summary is not None and summary.strip():
                payload["summary"] = summary.strip()[:260]
                changed = True
            if changed:
                self._write_json_atomic(path, payload)
                self.db.upsert_session(payload)
                index = self._load_index()
                for item in index.get("sessions", []):
                    if item["id"] == matched_id:
                        item["title"] = payload["title"]
                        item["summary"] = payload.get("summary", "")
                        break
                self._save_index(index)
            return payload

    def list_session_artifacts(self, session_id: str) -> list[dict[str, Any]]:
        try:
            with self._lock:
                matched_id = self._resolve_session_id(session_id)
                path = self._session_file(matched_id)
                payload = json.loads(path.read_text(encoding="utf-8"))
                arts = payload.get("artifacts")
                return list(arts) if isinstance(arts, list) else []
        except Exception:
            return []

    def add_session_artifact(
        self,
        session_id: str,
        *,
        title: str,
        content: str,
        kind: str = "html",
        sender: str = "prisma",
    ) -> dict[str, Any]:
        with self._lock:
            matched_id = self._resolve_session_id(session_id)
            path = self._session_file(matched_id)
            payload = json.loads(path.read_text(encoding="utf-8"))
            arts = list(payload.get("artifacts") or [])
            clean_title = (title or "พรีเซนต์").strip()[:80]
            clean_kind = (kind or "html").strip().lower()
            now_iso = datetime.now().isoformat(timespec="seconds")
            if arts and arts[0].get("title") == clean_title and arts[0].get("kind") == clean_kind:
                arts[0]["content"] = str(content or "")
                arts[0]["updated_at"] = now_iso
                item = arts[0]
            else:
                item = {
                    "id": f"art_{int(time.time() * 1000)}_{len(arts)}",
                    "title": clean_title,
                    "content": str(content or ""),
                    "kind": clean_kind,
                    "sender": str(sender or "prisma"),
                    "created_at": now_iso,
                }
                arts.insert(0, item)
                arts = arts[:20]
            payload["artifacts"] = arts
            self._write_json_atomic(path, payload)
            self.db.upsert_session(payload)
            return item

    def remove_session_artifact(self, session_id: str, artifact_id: str) -> list[dict[str, Any]]:
        with self._lock:
            matched_id = self._resolve_session_id(session_id)
            path = self._session_file(matched_id)
            payload = json.loads(path.read_text(encoding="utf-8"))
            arts = [a for a in (payload.get("artifacts") or []) if str(a.get("id")) != str(artifact_id)]
            payload["artifacts"] = arts
            self._write_json_atomic(path, payload)
            self.db.upsert_session(payload)
            return arts

    @staticmethod
    def build_fallback_title_and_summary(l1_messages: list[dict[str, Any]], locale: str = "th") -> tuple[str, str]:
        """Fast deterministic title + 1-2 sentence summary from recent user/assistant messages."""
        raw_user_msgs = [
            _ASR_GARBAGE_RE.sub("", str(m.get("content") or "")).strip()
            for m in l1_messages
            if m.get("role") == "user" and str(m.get("content") or "").strip()
        ]
        user_msgs = [
            u for u in raw_user_msgs
            if u and len(u) >= 3 and u.lower() not in _GREETING_TITLES
        ] or [u for u in raw_user_msgs if u]
        asst_msgs = [
            str(m.get("content") or "").strip()
            for m in l1_messages
            if m.get("role") == "assistant" and str(m.get("content") or "").strip()
        ]
        if not user_msgs:
            return "", ""
        first_line = user_msgs[0].splitlines()[0].strip()
        clean_title = first_line[:44] + ("..." if len(first_line) > 44 else "")
        latest_q = user_msgs[-1].splitlines()[0].strip()[:95]
        latest_a = asst_msgs[-1].splitlines()[0].strip()[:110] if asst_msgs else ""
        loc = str(locale or "en").strip().lower().split("-")[0]
        _SUM_LABELS = {
            "th": ("หัวข้อล่าสุด", "สรุปผล", "หัวข้อสนทนา"),
            "en": ("Latest topic", "Summary", "Topic"),
            "ja": ("最新の話題", "要約", "話題"),
            "zh": ("最新话题", "摘要", "话题"),
            "ko": ("최근 주제", "요약", "주제"),
            "es": ("Último tema", "Resumen", "Tema"),
            "fr": ("Dernier sujet", "Résumé", "Sujet"),
            "de": ("Letztes Thema", "Zusammenfassung", "Thema"),
            "vi": ("Chủ đề mới nhất", "Tóm tắt", "Chủ đề"),
            "ar": ("آخر موضوع", "الملخص", "الموضوع"),
        }
        lbl_latest, lbl_res, lbl_topic = _SUM_LABELS.get(loc, _SUM_LABELS["en"])
        if latest_a:
            summary = f"{lbl_latest}: {latest_q} — {lbl_res}: {latest_a}"
        else:
            summary = f"{lbl_topic}: {latest_q}"
        return clean_title, summary[:240]

    def toggle_pin(self, session_id: str) -> dict[str, Any]:
        matched_id = self._resolve_session_id(session_id)
        path = self._session_file(matched_id)
        payload = json.loads(path.read_text(encoding="utf-8"))
        payload["pinned"] = not bool(payload.get("pinned", False))
        self._write_json_atomic(path, payload)
        self.db.upsert_session(payload)

        index = self._load_index()
        for item in index.get("sessions", []):
            if item["id"] == matched_id:
                item["pinned"] = payload["pinned"]
                break
        self._save_index(index)
        return payload

    def delete_session(self, session_id: str) -> bool:
        matched_id = self._resolve_session_id(session_id)
        path = self._session_file(matched_id)
        if path.exists():
            path.unlink()
        index = self._load_index()
        index["sessions"] = [s for s in index.get("sessions", []) if s["id"] != matched_id]
        if index.get("active_session_id") == matched_id:
            index["active_session_id"] = index["sessions"][0]["id"] if index["sessions"] else None
            self.active_session_id = index["active_session_id"]
        self._save_index(index)
        return True

    def find_or_create_channel_session(self, channel: str, profile_id: str = "orchestrator") -> dict[str, Any]:
        """Get or create a persistent session strictly isolated per (channel, profile_id)."""
        ch = channel.strip().lower()
        pf = (profile_id or "orchestrator").strip().lower()
        existing = self.list_sessions(profile_id=pf, channel=ch)
        if existing:
            return self.load_session(existing[0]["id"], activate=False)
        return self.create_session(
            title=f"Channel: {ch} (@{pf})",
            profile_id=pf,
            channel=ch,
            activate=False,
        )

    def search_sessions(
        self,
        query: str,
        profile_id: str | None = None,
        channel: str | None = None,
        limit: int = 15,
    ) -> list[dict[str, Any]]:
        """Full-text search across ALL saved sessions and bot channels."""
        q = (query or "").strip().lower()
        if not q:
            return []
        candidates = self.list_sessions(profile_id=profile_id, channel=channel)
        docs: list[dict[str, Any]] = []
        for meta in candidates:
            path = self._session_file(meta["id"])
            if not path.exists():
                continue
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                continue
            msgs = [m for m in data.get("l1_messages", []) if m.get("role") in ("user", "assistant")]
            full_text = meta.get("title", "") + "\n" + "\n".join(str(m.get("content") or "") for m in msgs)
            docs.append({"meta": meta, "msgs": msgs, "full_text": full_text})

        ranked = rank_bm25(query, docs, text_fn=lambda d: d["full_text"], limit=limit)
        matches: list[dict[str, Any]] = []
        for score, doc in ranked:
            meta = doc["meta"]
            snippets: list[str] = []
            for m in doc["msgs"]:
                content = str(m.get("content") or "")
                idx = content.lower().find(q)
                if idx != -1:
                    start = max(0, idx - 60)
                    end = min(len(content), idx + len(q) + 120)
                    snippets.append(f"[{m['role']}] ...{content[start:end].replace(chr(10), ' ')}...")
                    if len(snippets) >= 3:
                        break
            if not snippets and doc["msgs"]:
                snippets.append(f"[{doc['msgs'][-1]['role']}] {str(doc['msgs'][-1].get('content') or '')[:140]}")
            matches.append(
                {
                    "session_id": meta["id"],
                    "title": meta.get("title", ""),
                    "profile_id": meta.get("profile_id", "orchestrator"),
                    "channel": meta.get("channel", "web"),
                    "updated_at": meta.get("updated_at", ""),
                    "message_count": meta.get("message_count", 0),
                    "score": round(score, 2),
                    "snippets": snippets,
                }
            )
        return matches

