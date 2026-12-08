"""Modular tests for Enterprise SRE: Online Hot Backup/Restore, Resilience, AI Governance, RBAC & a11y."""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from src.ops import (
    BackupManager,
    BudgetGuardrail,
    CircuitBreaker,
    DeadLetterQueue,
    GracefulShutdownManager,
    PrivacyComplianceManager,
    RBACManager,
    scrub_pii_and_secrets,
)

ROOT = Path(__file__).resolve().parent.parent


class TestEnterpriseSRE(unittest.TestCase):
    """Verify Backup/Restore, Circuit Breaker, DLQ, Graceful Shutdown, Budget/PII, PDPA, RBAC & a11y."""

    def test_online_hot_backup_checksum_retention_and_restore(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            wm = ws / "workspace_memory"
            wm.mkdir(parents=True)
            (ws / "config.yaml").write_text("model: test-model\n", encoding="utf-8")
            (ws / "profiles").mkdir()
            (ws / "profiles" / "prisma.md").write_text("# Prisma\n", encoding="utf-8")

            # Create a live WAL SQLite DB
            db_path = wm / "sessions.db"
            with sqlite3.connect(str(db_path)) as conn:
                conn.execute("PRAGMA journal_mode=WAL;")
                conn.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY, body TEXT);")
                conn.execute("INSERT INTO notes (body) VALUES ('hello-hot-backup');")

            bm = BackupManager(ws, max_backups=2)
            res = bm.create_backup(label="smoke")
            self.assertTrue(res["ok"])
            self.assertGreaterEqual(res["file_count"], 3)
            self.assertTrue(bm.verify_backup(res["filename"])["ok"])

            # Restore into clean directory and verify SQLite rows survived intact
            restored_dir = Path(tmp) / "restored"
            r_out = bm.restore_backup(res["filename"], target_root=restored_dir)
            self.assertTrue(r_out["ok"])
            with sqlite3.connect(str(restored_dir / "workspace_memory" / "sessions.db")) as conn:
                row = conn.execute("SELECT body FROM notes").fetchone()
                self.assertEqual(row[0], "hello-hot-backup")

    def test_circuit_breaker_dlq_and_graceful_shutdown(self) -> None:
        cb = CircuitBreaker(name="llm", failure_threshold=2, recovery_seconds=60.0)
        self.assertEqual(cb.state, "closed")
        cb.record_failure()
        cb.record_failure()
        self.assertEqual(cb.state, "open")
        val = cb.call(lambda: 1 / 0, fallback=lambda: "fallback-model-ok")
        self.assertEqual(val, "fallback-model-ok")

        dlq = DeadLetterQueue()
        item = dlq.push("cron", {"job": "daily"}, "TimeoutError")
        self.assertEqual(len(dlq.list_items()), 1)
        popped = dlq.pop_for_retry(item.id)
        self.assertIsNotNone(popped)
        self.assertEqual(popped.retries, 1)

        gs = GracefulShutdownManager()
        cleaned = []
        gs.register_cleanup(lambda: cleaned.append("closed"))
        self.assertTrue(gs.enter_task())
        gs.exit_task()
        out = gs.trigger_shutdown(timeout_seconds=1.0)
        self.assertTrue(out["drained"])
        self.assertEqual(cleaned, ["closed"])
        self.assertFalse(gs.enter_task())

    def test_budget_guardrail_pii_scrubber_pdpa_and_rbac(self) -> None:
        bg = BudgetGuardrail(daily_token_limit=1000, daily_usd_limit=1.0)
        s1 = bg.record_usage("prisma", tokens=850, usd_cost=0.2)
        self.assertEqual(s1["status"], "warning")
        self.assertTrue(s1["allowed"])
        s2 = bg.record_usage("prisma", tokens=200, usd_cost=0.1)
        self.assertEqual(s2["status"], "exceeded")
        self.assertFalse(s2["allowed"])

        scrubbed, counts = scrub_pii_and_secrets(
            "My key is sk-abcdef1234567890abcdef and Thai ID 1-1002-00345-67-8"
        )
        self.assertNotIn("sk-abcdef", scrubbed)
        self.assertNotIn("1-1002-00345-67-8", scrubbed)
        self.assertEqual(counts.get("openai_key"), 1)
        self.assertEqual(counts.get("thai_national_id"), 1)

        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            pdir = ws / "workspace_memory" / "agents" / "demo"
            pdir.mkdir(parents=True)
            (pdir / "memory.json").write_text('{"k":"v"}', encoding="utf-8")
            pcm = PrivacyComplianceManager(ws)
            exp = pcm.export_profile_data("demo", ws / "export_demo.zip")
            self.assertTrue(exp["ok"])
            self.assertEqual(exp["file_count"], 1)
            purged = pcm.purge_profile_data("demo")
            self.assertTrue(purged["ok"])
            self.assertFalse(pdir.exists())

        rbac = RBACManager()
        self.assertTrue(rbac.check_permission("owner", "privacy:purge"))
        self.assertTrue(rbac.check_permission("admin", "shell:execute"))
        self.assertFalse(rbac.check_permission("member", "shell:execute"))
        self.assertFalse(rbac.check_permission("viewer", "chat:send"))

    def test_precommit_load_test_and_a11y_attributes(self) -> None:
        self.assertTrue((ROOT / ".pre-commit-config.yaml").exists())
        self.assertTrue((ROOT / "scripts" / "load_test.py").exists())
        chat_partial = (ROOT / "src" / "web" / "static" / "partials" / "tab-chat-stage.html").read_text(encoding="utf-8")
        self.assertIn('aria-live="polite"', chat_partial)
        from src.web.template_engine import render_html_template
        modal_partial = render_html_template(ROOT / "src/web/static/index.html")
        self.assertIn('aria-modal="true"', modal_partial)
