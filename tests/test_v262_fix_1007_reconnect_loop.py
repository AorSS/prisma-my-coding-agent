"""Prisma v262 regression tests:
1. _reconnectAttempts is reset ONLY on msg.setupComplete (never on ws.onopen), eliminating infinite 1007 reconnect loops
2. On 1007 close, stale resumption handle is deleted, retries at most once with safeMinimalSetup, then stops and shows ev.reason
3. Genuine AIza... key always takes precedence over local_proxy dummy keys
"""
from pathlib import Path
import tempfile
import unittest

from src.web.context import WebAppContext


ROOT = Path(__file__).resolve().parent.parent


class TestV262Fix1007ReconnectLoop(unittest.TestCase):
    def test_reconnect_attempts_reset_only_on_setup_complete_and_1007_capped(self):
        rav = (ROOT / "src/web/static/js/views/rooms-avatars-view.js").read_text(encoding="utf-8")
        self.assertIn("if (msg.setupComplete)", rav)
        self.assertIn("safeMinimalSetup: is1007", rav)
        self.assertIn("const maxRetries = is1007 ? 1 : 2;", rav)
        self.assertIn("delete prismaLiveEngine.resumptionHandles[resumeKey];", rav)
        # Ensure ws.onopen does NOT reset _reconnectAttempts before setupComplete
        onopen_slice = rav[rav.index("ws.onopen = async () =>"):rav.index("Start 16kHz PCM mic capture")]
        self.assertNotIn("_reconnectAttempts = 0", onopen_slice)

    def test_aiza_key_wins_over_localhost_gemini_proxy_dummy_key(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            cfg = p / "config.yaml"
            cfg.write_text(
                "default_provider: gemini_proxy\n"
                "providers:\n"
                "  gemini_proxy:\n"
                "    type: openai_compatible\n"
                "    base_url: http://127.0.0.1:8080/v1\n"
                "    api_key: dummy-proxy-token\n"
                "  google_direct:\n"
                "    type: gemini\n"
                "    base_url: https://generativelanguage.googleapis.com\n"
                "    api_key: AIzaSyRealDirectKey888\n",
                encoding="utf-8",
            )
            ctx = WebAppContext(p, cfg)
            res = ctx.orchestrator.get_profile_voice_session_credentials("prisma")
            self.assertEqual(res.get("api_key"), "AIzaSyRealDirectKey888")


if __name__ == "__main__":
    unittest.main()
