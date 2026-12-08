"""v232 Production Flow Integration, Centralized Validation, RBAC, Idempotency, ASGI Parity & Concurrency Tests."""

from __future__ import annotations

import concurrent.futures
import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import yaml

from src.config_loader import APIConfig, ProviderConfig, load_config
from src.llm_client import LLMClient
from src.ops.ai_governance import BudgetGuardrail
from src.ops.trace_context import get_request_id, request_trace_scope
from src.security.secret_vault import SecretVault
from src.translators.base import LLMResponse
from src.web.server import create_server


class _FakeAdapter:
    def __init__(self, fail_times: int = 0) -> None:
        self.fail_times = fail_times
        self.calls = 0
        self.last_messages: list[dict] = []

    def chat(self, model_cfg, messages, tools=None, temperature=0.1):
        self.calls += 1
        self.last_messages = messages
        if self.calls <= self.fail_times:
            raise RuntimeError("upstream 503 timeout")
        return LLMResponse(content="OK", tool_calls=[])

    def close(self) -> None:
        return


class TestV227ProductionFlowAndParity(unittest.TestCase):
    def test_trace_context_isolation(self) -> None:
        self.assertEqual(get_request_id(), "")
        with request_trace_scope("req-abc-123") as rid:
            self.assertEqual(rid, "req-abc-123")
            self.assertEqual(get_request_id(), "req-abc-123")
        self.assertEqual(get_request_id(), "")

    def test_llm_client_live_circuit_breaker_budget_pii_and_dlq(self) -> None:
        client = LLMClient(APIConfig(base_url="http://127.0.0.1:9999/v1", api_key="test"))
        fake = _FakeAdapter(fail_times=0)
        client._adapters["local_proxy"] = fake  # type: ignore[assignment]

        # 1. PII Scrubber redacts secrets before adapter receives prompt
        client.scrub_pii = True
        client.chat("demo-model", [{"role": "user", "content": "My key is AIzaSyABCDEF1234567890XYZ999 and card 4111-1111-1111-1111"}])
        sent = fake.last_messages[0]["content"]
        self.assertIn("[REDACTED_API_KEY]", sent)
        self.assertIn("[REDACTED_CARD]", sent)

        # 2. BudgetGuardrail blocks call once limit is exceeded
        guard = BudgetGuardrail(daily_token_limit=1000, daily_usd_limit=0.05)
        guard.record_usage("local_proxy", tokens=1500, usd_cost=0.10)
        client.budget_guardrail = guard
        with self.assertRaises(RuntimeError) as ctx_b:
            client.chat("demo-model", [{"role": "user", "content": "hi"}])
        self.assertIn("budget limit exceeded", str(ctx_b.exception).lower())
        client.budget_guardrail = None

        # 3. CircuitBreaker trips after 5 consecutive failures & DLQ records failures
        failing = _FakeAdapter(fail_times=10)
        client._adapters["local_proxy"] = failing  # type: ignore[assignment]
        for _ in range(5):
            with self.assertRaises(RuntimeError):
                client.chat("demo-model", [{"role": "user", "content": "ping"}])
        self.assertEqual(client.get_breaker("local_proxy").state, "open")
        self.assertGreaterEqual(len(client.dlq.list_items()), 5)
        # 6th call fails fast via OPEN breaker without hitting adapter
        calls_before = failing.calls
        with self.assertRaises(RuntimeError) as ctx_open:
            client.chat("demo-model", [{"role": "user", "content": "ping"}])
        self.assertIn("OPEN", str(ctx_open.exception))
        self.assertEqual(failing.calls, calls_before)

    def test_provider_config_transparent_vault_decrypt(self) -> None:
        vault = SecretVault()
        enc = vault.encrypt_secret("AIzaSySuperSecretLiveKey12345")
        pcfg = ProviderConfig(name="gemini_native", api_key=enc)
        self.assertEqual(pcfg.resolved_api_key(), "AIzaSySuperSecretLiveKey12345")

    def test_live_server_validation_rbac_idempotency_vault_and_concurrency(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cfg_file = root / "config.yaml"
            cfg_file.write_text(
                yaml.safe_dump(
                    {
                        "default_provider": "gemini_native",
                        "providers": {
                            "gemini_native": {
                                "type": "gemini",
                                "base_url": "https://generativelanguage.googleapis.com/v1beta",
                                "api_key": "AIzaSyPlaintextKeyForVaultTest999",
                            }
                        },
                    }
                ),
                encoding="utf-8",
            )
            server, _ctx = create_server(workspace_root=root, config_path=cfg_file, host="127.0.0.1", port=0)
            port = server.server_address[1]
            t = threading.Thread(target=server.serve_forever, daemon=True)
            t.start()
            base = f"http://127.0.0.1:{port}"
            try:
                # 1. Centralized validation on /api/chat returns 422 + standardized envelope + echoed X-Request-Id
                req_bad_chat = Request(
                    f"{base}/api/chat",
                    data=json.dumps({"message": 12345}).encode("utf-8"),
                    headers={"Content-Type": "application/json", "X-Request-Id": "trace-e2e-777"},
                    method="POST",
                )
                with self.assertRaises(HTTPError) as he:
                    urlopen(req_bad_chat, timeout=5)
                self.assertEqual(he.exception.code, 422)
                err_json = json.loads(he.exception.read().decode("utf-8"))
                self.assertEqual(err_json["code"], "validation_error")
                self.assertEqual(err_json["request_id"], "trace-e2e-777")

                # 2. RBAC blocks viewer role on /api/config/flow with 403 forbidden
                req_rbac = Request(
                    f"{base}/api/config/flow",
                    data=json.dumps({"mode": "chat"}).encode("utf-8"),
                    headers={"Content-Type": "application/json", "X-Prisma-Role": "viewer"},
                    method="POST",
                )
                with self.assertRaises(HTTPError) as he_rbac:
                    urlopen(req_rbac, timeout=5)
                self.assertEqual(he_rbac.exception.code, 403)
                rbac_json = json.loads(he_rbac.exception.read().decode("utf-8"))
                self.assertEqual(rbac_json["code"], "forbidden")

                # 3. Idempotency-Key replays cached response on duplicate POST
                idem_hdrs = {
                    "Content-Type": "application/json",
                    "Idempotency-Key": "idem-flow-key-001",
                }
                r1 = urlopen(
                    Request(f"{base}/api/config/flow", data=json.dumps({"mode": "chat", "depth": "medium"}).encode("utf-8"), headers=idem_hdrs, method="POST"),
                    timeout=5,
                )
                self.assertEqual(r1.status, 200)
                self.assertIsNone(r1.headers.get("X-Idempotent-Replayed"))
                r2 = urlopen(
                    Request(f"{base}/api/config/flow", data=json.dumps({"mode": "chat", "depth": "medium"}).encode("utf-8"), headers=idem_hdrs, method="POST"),
                    timeout=5,
                )
                self.assertEqual(r2.status, 200)
                self.assertEqual(r2.headers.get("X-Idempotent-Replayed"), "true")

                # 4. POST /api/security/vault/encrypt-config encrypts config.yaml and load_config decrypts transparently
                r_vault = urlopen(
                    Request(f"{base}/api/security/vault/encrypt-config", data=b"{}", headers={"Content-Type": "application/json"}, method="POST"),
                    timeout=5,
                )
                self.assertEqual(r_vault.status, 200)
                raw_yaml = cfg_file.read_text(encoding="utf-8")
                self.assertIn("enc:v1:", raw_yaml)
                self.assertNotIn("AIzaSyPlaintextKeyForVaultTest999", raw_yaml)
                loaded = load_config(cfg_file)
                self.assertEqual(loaded.providers["gemini_native"].resolved_api_key(), "AIzaSyPlaintextKeyForVaultTest999")

                # 5. Concurrency stress: 12 parallel GET requests with zero errors
                urls = [f"{base}/api/health", f"{base}/api/framework/status", f"{base}/metrics"] * 4
                with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
                    statuses = list(pool.map(lambda u: urlopen(u, timeout=5).status, urls))
                self.assertEqual(statuses, [200] * 12)
            finally:
                server.shutdown()
                server.server_close()

    def test_asgi_full_parity_bridge(self) -> None:
        try:
            from fastapi.testclient import TestClient
        except ImportError:
            self.skipTest("fastapi/httpx not installed")
        from src.web.asgi_app import create_asgi_app

        with tempfile.TemporaryDirectory() as td:
            app = create_asgi_app(workspace_root=td)
            client = TestClient(app)
            # Route not explicitly declared in asgi_app.py -> served via full parity bridge!
            r_cat = client.get("/api/models/catalog")
            self.assertEqual(r_cat.status_code, 200)
            self.assertTrue(r_cat.headers.get("X-Request-Id"))
            # Validation via ASGI bridge returns 422
            r_422 = client.post("/api/config/tokens", json={"max_request_tokens": 50})
            self.assertEqual(r_422.status_code, 422)
            self.assertEqual(r_422.json()["code"], "validation_error")

    def test_frontend_xss_sanitizer_module_loaded(self) -> None:
        root = Path(__file__).resolve().parent.parent
        san = root / "src/web/static/js/core/prisma-sanitize.js"
        self.assertTrue(san.exists())
        scripts = (root / "src/web/static/partials/scripts.html").read_text(encoding="utf-8")
        self.assertIn("/static/js/core/prisma-sanitize.js", scripts)


if __name__ == "__main__":
    unittest.main()
