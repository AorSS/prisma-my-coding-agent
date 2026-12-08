"""Local SQLite Database Storage Engine for Prisma Sessions, Raw/LLM Messages, Metadata & 3D Stage Scenes."""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.memory.migrations import apply_sqlite_migrations


class SQLiteSessionStore:
    """Thread-safe local SQLite store (WAL mode) separating raw UI chat history from compressed LLM context."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path).resolve()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._init_db()

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")

    def _ensure_db_ready(self, conn: sqlite3.Connection) -> None:
        row = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='sessions'").fetchone()
        if row is None:
            self._init_db_on_conn(conn)

    def _connect(self) -> sqlite3.Connection:
        need_init = not self.db_path.exists()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path), timeout=15.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("PRAGMA busy_timeout=10000;")
        if need_init:
            self._init_db_on_conn(conn)
        else:
            try:
                self._ensure_db_ready(conn)
            except Exception:
                self._init_db_on_conn(conn)
        return conn

    def _init_db(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path), timeout=15.0, check_same_thread=False)
        try:
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA synchronous=NORMAL;")
            self._init_db_on_conn(conn)
            conn.commit()
        finally:
            conn.close()

    def _init_db_on_conn(self, conn: sqlite3.Connection) -> None:
        with self._lock:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS kv_meta (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL DEFAULT 'Session',
                    profile_id TEXT NOT NULL DEFAULT 'prisma',
                    channel TEXT NOT NULL DEFAULT 'web',
                    pinned INTEGER NOT NULL DEFAULT 0,
                    summary TEXT NOT NULL DEFAULT '',
                    auto_titled INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    message_count INTEGER NOT NULL DEFAULT 0,
                    loaded_skills_json TEXT NOT NULL DEFAULT '[]',
                    metadata_json TEXT NOT NULL DEFAULT '{}'
                );
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    stream TEXT NOT NULL DEFAULT 'raw',
                    seq INTEGER NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL DEFAULT '',
                    ts TEXT NOT NULL DEFAULT '',
                    extra_json TEXT NOT NULL DEFAULT '{}',
                    FOREIGN KEY(session_id) REFERENCES sessions(id) ON DELETE CASCADE
                );
                CREATE INDEX IF NOT EXISTS idx_messages_sess_stream
                    ON messages(session_id, stream, seq);
                CREATE TABLE IF NOT EXISTS stage_scenes (
                    session_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL DEFAULT '',
                    scene_json TEXT NOT NULL DEFAULT '{}',
                    updated_at TEXT NOT NULL
                );
                """
            )
            apply_sqlite_migrations(conn)

    def get_meta(self, key: str, default: str = "") -> str:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT value FROM kv_meta WHERE key = ?", (key,)).fetchone()
            return str(row["value"]) if row else default

    def set_meta(self, key: str, value: str) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "INSERT INTO kv_meta(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, str(value)),
            )

    def upsert_session(
        self,
        payload: dict[str, Any],
        raw_messages: list[dict[str, Any]] | None = None,
        llm_messages: list[dict[str, Any]] | None = None,
    ) -> None:
        sid = str(payload["id"])
        now = str(payload.get("updated_at") or self._now_iso())
        created = str(payload.get("created_at") or now)
        skills_json = json.dumps(list(payload.get("loaded_skills") or []), ensure_ascii=False)
        extra_meta = {
            k: v
            for k, v in payload.items()
            if k
            not in (
                "id",
                "title",
                "profile_id",
                "channel",
                "pinned",
                "summary",
                "auto_titled",
                "created_at",
                "updated_at",
                "message_count",
                "loaded_skills",
                "l1_messages",
                "raw_messages",
            )
        }
        meta_json = json.dumps(extra_meta, ensure_ascii=False)
        raw_list = raw_messages if raw_messages is not None else list(payload.get("raw_messages") or payload.get("l1_messages") or [])
        llm_list = llm_messages if llm_messages is not None else list(payload.get("l1_messages") or [])
        msg_count = max(len(raw_list), len(llm_list), int(payload.get("message_count") or 0))

        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO sessions(
                    id, title, profile_id, channel, pinned, summary, auto_titled,
                    created_at, updated_at, message_count, loaded_skills_json, metadata_json
                ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    title=excluded.title,
                    profile_id=excluded.profile_id,
                    channel=excluded.channel,
                    pinned=excluded.pinned,
                    summary=excluded.summary,
                    auto_titled=excluded.auto_titled,
                    updated_at=excluded.updated_at,
                    message_count=excluded.message_count,
                    loaded_skills_json=excluded.loaded_skills_json,
                    metadata_json=excluded.metadata_json
                """,
                (
                    sid,
                    str(payload.get("title") or "Session"),
                    str(payload.get("profile_id") or "prisma").lower(),
                    str(payload.get("channel") or "web").lower(),
                    1 if payload.get("pinned") else 0,
                    str(payload.get("summary") or ""),
                    1 if payload.get("auto_titled") else 0,
                    created,
                    now,
                    msg_count,
                    skills_json,
                    meta_json,
                ),
            )
            for stream_name, mlist in (("raw", raw_list), ("llm", llm_list)):
                conn.execute("DELETE FROM messages WHERE session_id = ? AND stream = ?", (sid, stream_name))
                rows = []
                for idx, m in enumerate(mlist):
                    role = str(m.get("role") or "user")
                    content = str(m.get("content") or "")
                    ts = str(m.get("ts") or "")
                    extra = {k: v for k, v in m.items() if k not in ("role", "content", "ts", "images")}
                    rows.append((sid, stream_name, idx, role, content, ts, json.dumps(extra, ensure_ascii=False)))
                if rows:
                    conn.executemany(
                        "INSERT INTO messages(session_id, stream, seq, role, content, ts, extra_json) VALUES(?, ?, ?, ?, ?, ?, ?)",
                        rows,
                    )

    def load_session(self, session_id: str) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
            if not row:
                row = conn.execute("SELECT * FROM sessions WHERE id LIKE ? ORDER BY updated_at DESC LIMIT 1", (f"{session_id}%",)).fetchone()
            if not row:
                return None
            sid = str(row["id"])
            raw_msgs = self._fetch_stream(conn, sid, "raw")
            llm_msgs = self._fetch_stream(conn, sid, "llm")
            if not raw_msgs and llm_msgs:
                raw_msgs = list(llm_msgs)
            try:
                loaded_skills = json.loads(row["loaded_skills_json"] or "[]")
            except Exception:
                loaded_skills = []
            try:
                extra_meta = json.loads(row["metadata_json"] or "{}")
            except Exception:
                extra_meta = {}
            out: dict[str, Any] = dict(extra_meta) if isinstance(extra_meta, dict) else {}
            out.update(
                {
                    "id": sid,
                    "title": str(row["title"]),
                    "profile_id": str(row["profile_id"]),
                    "channel": str(row["channel"]),
                    "pinned": bool(row["pinned"]),
                    "summary": str(row["summary"]),
                    "auto_titled": bool(row["auto_titled"]),
                    "created_at": str(row["created_at"]),
                    "updated_at": str(row["updated_at"]),
                    "message_count": int(row["message_count"]),
                    "loaded_skills": loaded_skills,
                    "l1_messages": llm_msgs,
                    "raw_messages": raw_msgs,
                }
            )
            return out

    @staticmethod
    def _fetch_stream(conn: sqlite3.Connection, sid: str, stream: str) -> list[dict[str, Any]]:
        rows = conn.execute(
            "SELECT role, content, ts, extra_json FROM messages WHERE session_id = ? AND stream = ? ORDER BY seq ASC",
            (sid, stream),
        ).fetchall()
        out: list[dict[str, Any]] = []
        for r in rows:
            item: dict[str, Any] = {"role": str(r["role"]), "content": str(r["content"])}
            if r["ts"]:
                item["ts"] = str(r["ts"])
            try:
                ex = json.loads(r["extra_json"] or "{}")
                if isinstance(ex, dict):
                    item.update(ex)
            except Exception:
                pass
            out.append(item)
        return out

    def list_sessions(self, profile_id: str | None = None, channel: str | None = None) -> list[dict[str, Any]]:
        sql = "SELECT id, title, profile_id, channel, pinned, summary, created_at, updated_at, message_count FROM sessions WHERE 1=1"
        params: list[Any] = []
        if profile_id:
            sql += " AND lower(profile_id) = ?"
            params.append(profile_id.strip().lower())
        if channel:
            sql += " AND lower(channel) = ?"
            params.append(channel.strip().lower())
        sql += " ORDER BY pinned DESC, updated_at DESC"
        with self._lock, self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [
                {
                    "id": str(r["id"]),
                    "title": str(r["title"]),
                    "profile_id": str(r["profile_id"]),
                    "channel": str(r["channel"]),
                    "pinned": bool(r["pinned"]),
                    "summary": str(r["summary"]),
                    "created_at": str(r["created_at"]),
                    "updated_at": str(r["updated_at"]),
                    "message_count": int(r["message_count"]),
                }
                for r in rows
            ]

    def delete_session(self, session_id: str) -> bool:
        with self._lock, self._connect() as conn:
            conn.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
            conn.execute("DELETE FROM stage_scenes WHERE session_id = ?", (session_id,))
            cur = conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
            return cur.rowcount > 0

    def search_messages(self, query: str, profile_id: str | None = None, limit: int = 12) -> list[dict[str, Any]]:
        q = (query or "").strip()
        if not q:
            return []
        like = f"%{q}%"
        sql = """
            SELECT m.session_id, s.title, s.profile_id, m.role, m.content, m.ts
            FROM messages m
            JOIN sessions s ON s.id = m.session_id
            WHERE m.stream = 'raw' AND (m.content LIKE ? OR s.title LIKE ? OR s.summary LIKE ?)
        """
        params: list[Any] = [like, like, like]
        if profile_id:
            sql += " AND lower(s.profile_id) = ?"
            params.append(profile_id.strip().lower())
        sql += " ORDER BY s.updated_at DESC, m.seq DESC LIMIT ?"
        params.append(int(limit))
        with self._lock, self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [
                {
                    "session_id": str(r["session_id"]),
                    "title": str(r["title"]),
                    "profile_id": str(r["profile_id"]),
                    "role": str(r["role"]),
                    "content": str(r["content"])[:400],
                    "ts": str(r["ts"]),
                }
                for r in rows
            ]

    def save_stage_scene(self, session_id: str, scene: dict[str, Any]) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO stage_scenes(session_id, title, scene_json, updated_at)
                VALUES(?, ?, ?, ?)
                ON CONFLICT(session_id) DO UPDATE SET
                    title=excluded.title,
                    scene_json=excluded.scene_json,
                    updated_at=excluded.updated_at
                """,
                (
                    str(session_id),
                    str(scene.get("title") or ""),
                    json.dumps(scene, ensure_ascii=False),
                    self._now_iso(),
                ),
            )

    def load_stage_scene(self, session_id: str) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT scene_json FROM stage_scenes WHERE session_id = ?", (str(session_id),)).fetchone()
            if not row:
                return None
            try:
                data = json.loads(row["scene_json"] or "{}")
                return data if isinstance(data, dict) else None
            except Exception:
                return None
