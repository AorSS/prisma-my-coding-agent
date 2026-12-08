"""Versioned SQLite Schema Migration Runner for Prisma databases."""

from __future__ import annotations

import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable


@dataclass(frozen=True)
class Migration:
    version: int
    name: str
    sql: str | None = None
    fn: Callable[[sqlite3.Connection], None] | None = None


class MigrationRunner:
    """Applies idempotent, forward-only numbered schema migrations tracked in `schema_migrations`."""

    def __init__(self, db_path: Path | str) -> None:
        self.db_path = Path(db_path)

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path), timeout=5.0)
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA busy_timeout=5000;")
        conn.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations ("
            "version INTEGER PRIMARY KEY, "
            "name TEXT NOT NULL, "
            "applied_at REAL NOT NULL)"
        )
        return conn

    def get_applied_versions(self) -> list[int]:
        with self._connect() as conn:
            rows = conn.execute("SELECT version FROM schema_migrations ORDER BY version ASC").fetchall()
            return [int(r[0]) for r in rows]

    def apply(self, migrations: list[Migration]) -> list[int]:
        applied_now: list[int] = []
        with self._connect() as conn:
            existing = {
                int(r[0]) for r in conn.execute("SELECT version FROM schema_migrations").fetchall()
            }
            for m in sorted(migrations, key=lambda x: x.version):
                if m.version in existing:
                    continue
                if m.sql:
                    conn.executescript(m.sql)
                if callable(m.fn):
                    m.fn(conn)
                conn.execute(
                    "INSERT INTO schema_migrations(version, name, applied_at) VALUES (?, ?, ?)",
                    (m.version, m.name, time.time()),
                )
                conn.commit()
                applied_now.append(m.version)
        return applied_now


BUILTIN_SQLITE_MIGRATIONS: list[Migration] = [
    Migration(
        1,
        "init_schema_migrations",
        sql="CREATE TABLE IF NOT EXISTS schema_migrations (version INTEGER PRIMARY KEY, name TEXT NOT NULL, applied_at REAL NOT NULL);",
    ),
    Migration(
        2,
        "create_security_audit_events",
        sql=(
            "CREATE TABLE IF NOT EXISTS security_audit_events ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "ts REAL NOT NULL, "
            "actor TEXT NOT NULL DEFAULT '', "
            "action TEXT NOT NULL, "
            "detail TEXT NOT NULL DEFAULT '');"
        ),
    ),
]


def apply_sqlite_migrations(conn: sqlite3.Connection) -> list[int]:
    """Idempotently apply built-in Prisma SQLite schema migrations on an open connection."""
    conn.execute(
        "CREATE TABLE IF NOT EXISTS schema_migrations ("
        "version INTEGER PRIMARY KEY, "
        "name TEXT NOT NULL, "
        "applied_at REAL NOT NULL)"
    )
    existing = {int(r[0]) for r in conn.execute("SELECT version FROM schema_migrations").fetchall()}
    applied: list[int] = []
    for m in BUILTIN_SQLITE_MIGRATIONS:
        if m.version in existing:
            continue
        if m.sql:
            conn.executescript(m.sql)
        conn.execute(
            "INSERT OR IGNORE INTO schema_migrations(version, name, applied_at) VALUES (?, ?, ?)",
            (m.version, m.name, time.time()),
        )
        applied.append(m.version)
    conn.commit()
    return applied
