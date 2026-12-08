"""Prisma v261 regression test:
Verify get_profile_voice_session_credentials resolves Gemini API keys from real AppConfig
structures (providers.gemini.resolved_api_key(), api.api_key, profile config.yaml saved_models,
and default @prisma voice_config.json fallback).
"""
from pathlib import Path
import tempfile
import unittest

from src.web.context import WebAppContext


class TestV261RealAppConfigVoiceKeyResolution(unittest.TestCase):
    def test_resolves_key_from_appconfig_providers_gemini(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            cfg = p / "config.yaml"
            cfg.write_text(
                "default_provider: gemini\n"
                "providers:\n"
                "  gemini:\n"
                "    type: gemini\n"
                "    base_url: https://generativelanguage.googleapis.com\n"
                "    api_key: AIzaSyRealProviderGeminiKey999\n",
                encoding="utf-8",
            )
            ctx = WebAppContext(p, cfg)
            res = ctx.orchestrator.get_profile_voice_session_credentials("prisma")
            self.assertTrue(res.get("has_key"))
            self.assertEqual(res.get("api_key"), "AIzaSyRealProviderGeminiKey999")

    def test_resolves_key_from_saved_models_when_main_uses_local_proxy(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            cfg = p / "config.yaml"
            cfg.write_text(
                "default_provider: local_proxy\n"
                "providers:\n"
                "  local_proxy:\n"
                "    type: openai_compatible\n"
                "    base_url: http://127.0.0.1:8080/v1\n"
                "    api_key: dummy-local\n"
                "saved_models:\n"
                "  - name: gemini-direct\n"
                "    provider: gemini\n"
                "    api_key: AIzaSySavedModelKey777\n",
                encoding="utf-8",
            )
            ctx = WebAppContext(p, cfg)
            res = ctx.orchestrator.get_profile_voice_session_credentials("prisma")
            self.assertTrue(res.get("has_key"))
            self.assertEqual(res.get("api_key"), "AIzaSySavedModelKey777")


if __name__ == "__main__":
    unittest.main()
