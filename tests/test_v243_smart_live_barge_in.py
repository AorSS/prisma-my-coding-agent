"""Regression tests for Prisma v243 Mode 2 (Gemini 3.8 Live) Natural Full-Duplex & Smart Loudspeaker Barge-In."""
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class TestV243SmartLiveBargeIn(unittest.TestCase):
    def test_v243_desktop_and_headphone_full_duplex_barge_in(self):
        rav = (ROOT / "src/web/static/js/views/rooms-avatars-view.js").read_text(encoding="utf-8")
        self.assertIn("const fullDuplexBarge = bargeAllowed && (!isMobileDevice || headphoneBarge || useWebRtcAec3);", rav)
        self.assertIn("if (botTalking && !fullDuplexBarge)", rav)

    def test_v243_mobile_loudspeaker_smart_adaptive_barge_in_and_preroll(self):
        rav = (ROOT / "src/web/static/js/views/rooms-avatars-view.js").read_text(encoding="utf-8")
        self.assertIn("_echoBaselineRms", rav)
        self.assertIn("_bargePreRoll", rav)
        self.assertIn("const smartThresh = Math.max(0.085, _echoBaselineRms * 2.15);", rav)
        self.assertIn("_stopLivePlaybackQueue()", rav)
        self.assertIn("if (inEchoTail)", rav)
        self.assertIn("effRms >= 0.032", rav)


if __name__ == "__main__":
    unittest.main()
