"""Regression tests for Prisma v253: Eliminate dual overlapping AI voices on long replies."""

from __future__ import annotations

from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parent.parent


class TestV253SingleVoiceNoOverlap(unittest.TestCase):
    def test_auto_speak_skips_when_gemini_live_is_connected(self) -> None:
        ce = (ROOT / "src/web/static/js/views/chat-execution-view.js").read_text(encoding="utf-8")
        self.assertIn("if (typeof prismaLiveEngine !== 'undefined' && prismaLiveEngine.connected) return;", ce)

    def test_single_sink_lock_and_stop_speaking_on_live_start(self) -> None:
        js = (ROOT / "src/web/static/js/engine/voice-pcm-audio.js").read_text(encoding="utf-8")
        rv = (ROOT / "src/web/static/js/views/rooms-avatars-view.js").read_text(encoding="utf-8")
        self.assertIn("function _stopLocalSourcesOnly()", js)
        self.assertIn("prismaLiveEngine._turnAudioSink", js)
        self.assertIn("if (typeof stopSpeaking === 'function') stopSpeaking();", rv)
        self.assertIn("prismaLiveEngine._turnAudioSink = '';", rv)

    def test_python_webrtc_buffer_supports_long_90s_replies_even_aligned(self) -> None:
        br = (ROOT / "src/web/webrtc_voice_bridge.py").read_text(encoding="utf-8")
        self.assertIn("MAX_BUFFER_SECONDS = 300", br)
        self.assertIn("overflow -= (overflow % 2)", br)


if __name__ == "__main__":
    unittest.main()
