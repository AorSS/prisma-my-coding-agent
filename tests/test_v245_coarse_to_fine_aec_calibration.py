"""Regression tests for Prisma v245 3-Stage Coarse-to-Fine Auto-Adjust (0-1000ms) & Envelope Hybrid Correlation."""
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class TestV245CoarseToFineAecCalibration(unittest.TestCase):
    def test_v245_1000ms_sliders_and_3stage_narrowing(self):
        pcm = (ROOT / "src/web/static/js/engine/voice-pcm-audio.js").read_text(encoding="utf-8")
        html = (ROOT / "src/web/static/partials/modals/voice-stage.html").read_text(encoding="utf-8")
        self.assertIn("const _PRISMA_AEC_REF_LEN = 48000;", pcm)
        self.assertIn("const _PRISMA_AEC_MIC_MAX = 16000;", pcm)
        self.assertIn("function _computeEnergyEnvelope16k(", pcm)
        self.assertIn("function _computeTrimmedMeanDelay(", pcm)
        self.assertIn("runOneChirpMeasure(0, 1000, 4)", pcm)
        self.assertIn("runOneChirpMeasure(min2, max2, 2)", pcm)
        self.assertIn("runOneChirpMeasure(min3, max3, 0.5)", pcm)
        self.assertIn('id="vqsAecAiDelay" min="0" max="1000"', html)
        self.assertIn('id="vqsAecMicDelay" min="0" max="1000"', html)


if __name__ == "__main__":
    unittest.main()
