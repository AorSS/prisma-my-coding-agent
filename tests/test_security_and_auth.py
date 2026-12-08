"""Modular tests for WebSessionAuth, HMAC cookies, CSRF, CSP, and SecretsManager."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from src.secrets_manager import load_dotenv, resolve_env_placeholders
from src.web.auth import WebSessionAuth
from src.web.middleware import DEFAULT_CSP, SECURITY_HEADERS, STRICT_CSP


class TestSecurityAndAuth(unittest.TestCase):
    """Verify session cookie auth, CSRF validation, CSP headers, and .env secrets resolution."""

    def test_web_session_auth_hmac_and_csrf(self) -> None:
        auth = WebSessionAuth(password="super-secret-123", secret_key="unit-test-hmac-key")
        self.assertTrue(auth.enabled)
        self.assertTrue(auth.verify_password("super-secret-123"))
        self.assertFalse(auth.verify_password("wrong"))

        tok, csrf = auth.create_session(user="admin")
        sess = auth.verify_session_token(tok)
        self.assertIsNotNone(sess)
        self.assertEqual(sess["user"], "admin")
        self.assertEqual(sess["csrf"], csrf)

        # Tampered token must fail
        self.assertIsNone(auth.verify_session_token(tok + "x"))
        # CSRF check
        self.assertTrue(auth.verify_csrf(tok, csrf))
        self.assertFalse(auth.verify_csrf(tok, "bad-csrf"))

        # Cookie parsing
        cookie_hdr = f"foo=bar; prisma_session={tok}; theme=dark"
        self.assertEqual(auth.extract_cookie_token(cookie_hdr), tok)
        self.assertIn("HttpOnly", auth.build_set_cookie_header(tok))
        self.assertIn("SameSite=Lax", auth.build_set_cookie_header(tok))

    def test_csp_headers_present(self) -> None:
        self.assertIn("Content-Security-Policy", SECURITY_HEADERS)
        self.assertIn("default-src", DEFAULT_CSP)
        self.assertIn("script-src 'self'", STRICT_CSP)
        self.assertNotIn("unsafe-eval", STRICT_CSP)

    def test_secrets_manager_dotenv_and_env_interpolation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env_file = Path(tmp) / ".env"
            env_file.write_text('PRISMA_TEST_SECRET="my-secret-value"\n# comment\n', encoding="utf-8")
            try:
                loaded = load_dotenv(env_file)
                self.assertEqual(loaded.get("PRISMA_TEST_SECRET"), "my-secret-value")
                expanded = resolve_env_placeholders({
                    "api_key": "${PRISMA_TEST_SECRET}",
                    "fallback": "${PRISMA_NON_EXISTENT_VAR:-default_ok}",
                })
                self.assertEqual(expanded["api_key"], "my-secret-value")
                self.assertEqual(expanded["fallback"], "default_ok")
            finally:
                os.environ.pop("PRISMA_TEST_SECRET", None)
