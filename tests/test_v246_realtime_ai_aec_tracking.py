"""Regression tests for Prisma v246 Real-Time Live Auto-Adjust from AI Speech."""
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class TestV246RealtimeAiAecTracking(unittest.TestCase):
    def test_v246_live_250hz_envelope_tracker_and_ui_toggle(self):
        pcm = (ROOT / "src/web/static/js/engine/voice-pcm-audio.js").read_text(encoding="utf-8")
        html = (ROOT / "src/web/static/partials/modals/voice-stage.html").read_text(encoding="utf-8")
        vqc = (ROOT / "src/web/static/js/engine/voice-quick-controls.js").read_text(encoding="utf-8")
        self.assertIn("const _PRISMA_ENV_BIN_SAMP = 64;", pcm)
        self.assertIn("const _PRISMA_ENV_RING_LEN = 512;", pcm)
        self.assertIn("function _aecLiveTrackDelayFromAiSpeech(nowMs)", pcm)
        self.assertIn("autoTrack: p.autoTrack !== false", pcm)
        self.assertIn('id="vqsAecAutoTrack"', html)
        self.assertIn("vqsAecAutoTrack", vqc)
        self.assertIn("Auto สดจากเสียง AI", vqc)


if __name__ == "__main__":
    unittest.main()
