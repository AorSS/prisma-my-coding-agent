from __future__ import annotations

import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from src.memory.migrations import Migration, MigrationRunner
from src.security.secret_vault import SecretVault, mask_secret
from src.web.server import SERVER_VERSION, create_server
from tests._test_helpers import FakeLLMClient


class TestProductionStandardsAndHttpContractE2E(unittest.TestCase):
    def test_secret_vault_roundtrip_tamper_detection_and_masking(self):
        with tempfile.TemporaryDirectory() as td:
            vault = SecretVault(key_file=Path(td) / ".vault.key")
            raw = "AIzaSy-Secret-Production-Key-9999"
            enc = vault.encrypt_secret(raw)
            self.assertTrue(vault.is_encrypted(enc))
            self.assertNotIn(raw, enc)
            self.assertEqual(vault.decrypt_secret(enc), raw)
            self.assertEqual(mask_secret(enc), "enc:v1:••••••••")
            # Tampering must fail HMAC integrity check
            tampered = enc[:-2] + ("AA" if not enc.endswith("AA") else "BB")
            with self.assertRaises(ValueError):
                vault.decrypt_secret(tampered)

    def test_versioned_sqlite_migration_runner_idempotent(self):
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "test_mig.db"
            runner = MigrationRunner(db)
            migs = [
                Migration(1, "init_items", sql="CREATE TABLE items (id INTEGER PRIMARY KEY, name TEXT);"),
                Migration(2, "add_idx", sql="CREATE INDEX idx_items_name ON items(name);"),
            ]
            first = runner.apply(migs)
            second = runner.apply(migs)
            self.assertEqual(first, [1, 2])
            self.assertEqual(second, [])
            self.assertEqual(runner.get_applied_versions(), [1, 2])

    def test_live_http_server_e2e_contracts_metrics_422_and_security_headers(self):
        root = Path(__file__).resolve().parent.parent
        with tempfile.TemporaryDirectory() as td:
            server, ctx = create_server(
                workspace_root=Path(td),
                config_path=root / "config.yaml",
                host="127.0.0.1",
                port=0,
                llm_client=FakeLLMClient([]),
            )
            port = server.server_address[1]
            t = threading.Thread(target=server.serve_forever, daemon=True)
            t.start()
            base = f"http://127.0.0.1:{port}"
            try:
                # 1) /healthz & /readyz + OWASP security headers
                with urllib.request.urlopen(f"{base}/healthz", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertEqual(resp.headers.get("X-Content-Type-Options"), "nosniff")
                    self.assertEqual(resp.headers.get("X-Frame-Options"), "SAMEORIGIN")
                    self.assertEqual(resp.headers.get("X-XSS-Protection"), "0")
                    self.assertTrue(resp.headers.get("X-Request-Id"))
                    data = json.loads(resp.read().decode("utf-8"))
                    self.assertTrue(data["ok"])
                    self.assertEqual(data["version"], SERVER_VERSION)

                # 2) GET /api/config works live (verifies list_translators & full payload)
                with urllib.request.urlopen(f"{base}/api/config", timeout=5) as resp:
                    cfg_data = json.loads(resp.read().decode("utf-8"))
                    self.assertIn("translators", cfg_data)
                    self.assertIn("providers", cfg_data)

                # 3) GET /api/framework/status returns Control Plane snapshot
                with urllib.request.urlopen(f"{base}/api/framework/status", timeout=5) as resp:
                    fw_data = json.loads(resp.read().decode("utf-8"))
                    self.assertTrue(fw_data["ok"])
                    self.assertIn("orchestrator", fw_data["services"])

                # 4) GET /api/i18n/locales returns all 10 languages
                with urllib.request.urlopen(f"{base}/api/i18n/locales", timeout=5) as resp:
                    loc_data = json.loads(resp.read().decode("utf-8"))
                    self.assertEqual(len(loc_data["locales"]), 10)

                # 5) GET /sw.js serves PWA Service Worker
                with urllib.request.urlopen(f"{base}/sw.js", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertEqual(resp.headers.get("Service-Worker-Allowed"), "/")

                # 6) POST /api/config/tokens with invalid payload returns HTTP 422 validation_error
                bad_req = urllib.request.Request(
                    f"{base}/api/config/tokens",
                    data=json.dumps({"max_request_tokens": "not_a_number"}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with self.assertRaises(urllib.error.HTTPError) as cm:
                    urllib.request.urlopen(bad_req, timeout=5)
                self.assertEqual(cm.exception.code, 422)
                err_body = json.loads(cm.exception.read().decode("utf-8"))
                self.assertEqual(err_body["code"], "validation_error")

                # 7) GET /metrics serves Prometheus text exposition format
                with urllib.request.urlopen(f"{base}/metrics", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    prom_txt = resp.read().decode("utf-8")
                    self.assertIn("prisma_http_requests_total", prom_txt)
                    self.assertIn("prisma_uptime_seconds", prom_txt)
            finally:
                server.shutdown()
                server.server_close()
                ctx.shutdown()
