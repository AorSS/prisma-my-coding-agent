"""Modular tests for FastAPI ASGI app, Pydantic v2 validation, and SQLite schema migrations."""

from __future__ import annotations

import os
import sqlite3
import tempfile
import unittest
from pathlib import Path

from src.memory.sqlite_store import SQLiteSessionStore

ROOT = Path(__file__).resolve().parent.parent


class TestASGIAndMigrations(unittest.TestCase):
    """Verify real FastAPI ASGI endpoints, Pydantic 422 validation, and SQLite schema_migrations."""

    def test_sqlite_schema_migrations_applied_and_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "prisma.db"
            store = SQLiteSessionStore(db_path)
            self.assertIsNotNone(store)
            with sqlite3.connect(str(db_path)) as conn:
                rows = conn.execute("SELECT version, name FROM schema_migrations ORDER BY version").fetchall()
                versions = [r[0] for r in rows]
                self.assertIn(1, versions)
                self.assertIn(2, versions)
                tbl = conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name='security_audit_events'"
                ).fetchone()
                self.assertIsNotNone(tbl)

            # Re-opening store must be idempotent (no duplicate migration errors)
            SQLiteSessionStore(db_path)

    def test_fastapi_asgi_endpoints_security_headers_and_pydantic_validation(self) -> None:
        try:
            from fastapi.testclient import TestClient
        except ImportError:
            self.skipTest("fastapi/httpx TestClient not installed")

        from src.web.asgi_app import create_fastapi_app

        os.environ.pop("PRISMA_WEB_PASSWORD", None)
        app = create_fastapi_app(workspace=ROOT, config_path=ROOT / "config.yaml")
        client = TestClient(app)

        r_health = client.get("/api/health")
        self.assertEqual(r_health.status_code, 200)
        self.assertIn("Content-Security-Policy", r_health.headers)
        self.assertIn("X-Content-Type-Options", r_health.headers)

        r_feat = client.get("/api/system/features")
        self.assertEqual(r_feat.status_code, 200)
        self.assertTrue(r_feat.json()["ok"])

        r_auth = client.get("/api/auth/status")
        self.assertEqual(r_auth.status_code, 200)
        self.assertFalse(r_auth.json()["auth_enabled"])

        # Pydantic v2 validation should reject invalid auto-update source with HTTP 422
        r_bad = client.post("/api/system/auto-update/config", json={"source": "invalid_provider"})
        self.assertEqual(r_bad.status_code, 422)

        # Pure 100% headless API: root returns JSON discovery metadata (zero HTML templates)
        r_home = client.get("/")
        self.assertEqual(r_home.status_code, 200)
        self.assertIn("application/json", r_home.headers.get("content-type", ""))
        home_data = r_home.json()
        self.assertTrue(home_data["ok"])
        self.assertTrue(home_data["headless"])
        self.assertEqual(home_data["runtime"], "asgi")
        self.assertEqual(home_data["service"], "prisma-core-api")
        # Static UI files are not served via ASGI
        r_static = client.get("/static/index.html")
        self.assertEqual(r_static.status_code, 404)
