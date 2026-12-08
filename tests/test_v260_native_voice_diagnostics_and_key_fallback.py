"""Prisma v260 regression tests:
1. Gemini Live voice_session_credentials auto-detects AIza... key from config, env (GEMINI_API_KEY), or saved_models
2. Native Voice fallback emits 'warn' toast (never suppressed by Quiet Toast filter) and preserves diagnostic reason in #voiceStatusLbl/#voiceEnginePill
"""
import os
from pathlib import Path
import tempfile
import unittest

from src.web.context import WebAppContext


ROOT = Path(__file__).resolve().parent.parent


class TestV260NativeVoiceDiagnosticsAndKeyFallback(unittest.TestCase):
    def test_voice_session_finds_gemini_key_from_env_even_when_chat_uses_proxy(self):
        old_env = os.environ.get("GEMINI_API_KEY")
        os.environ["GEMINI_API_KEY"] = "AIzaSyTestLiveVoiceFallbackKey123456"
        try:
            with tempfile.TemporaryDirectory() as td:
                p = Path(td)
                cfg = p / "config.yaml"
                cfg.write_text(
                    "provider: openai_compatible\nbase_url: http://127.0.0.1:8080/v1\nmodel: gemini-3-flash\napi_key: proxy-key\n",
                    encoding="utf-8",
                )
                ctx = WebAppContext(p, cfg)
                res = ctx.orchestrator.get_profile_voice_session_credentials("prisma")
                self.assertTrue(res.get("has_key"))
                self.assertEqual(res.get("api_key"), "AIzaSyTestLiveVoiceFallbackKey123456")
        finally:
            if old_env is None:
                os.environ.pop("GEMINI_API_KEY", None)
            else:
                os.environ["GEMINI_API_KEY"] = old_env

    def test_native_voice_fallback_preserves_reason_and_warns(self):
        rav = (ROOT / "src/web/static/js/views/rooms-avatars-view.js").read_text(encoding="utf-8")
        self.assertIn("window._lastNativeVoiceFailReason", rav)
        self.assertIn("toast(reason, 'warn');", rav)
        vst = (ROOT / "src/web/static/js/views/voice-settings-and-topbar-view.js").read_text(encoding="utf-8")
        self.assertIn("if (!window._lastNativeVoiceFailReason)", vst)


if __name__ == "__main__":
    unittest.main()
