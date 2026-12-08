"""Regression tests for Prisma v247 Resilient Multi-Hypothesis AEC (Kalman + VFF + Signed 2-Way + Hysteresis + CPU/Net Guards)."""
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class TestV247ResilientMultiHypothesisAec(unittest.TestCase):
    def test_v247_kalman_vff_histogram_shadow_bank_and_hysteresis(self):
        pcm = (ROOT / "src/web/static/js/engine/voice-pcm-audio.js").read_text(encoding="utf-8")
        for marker in [
            "const _PRISMA_HIST_MIN_MS = -300;",
            "delayHist: new Float32Array(_PRISMA_HIST_BINS)",
            "kalmanMu:",
            "vffLambda:",
            "shadowWeights:",
            "noiseFloorRms:",
            "bargeActive:",
            "prismaAecState.bargeProb > 0.78",
            "prismaAecState.bargeProb < 0.35",
            "prismaAecState.driftStreak >= 3",
            "const nextMicDelay = signedFinal < 0 ? Math.abs(signedFinal) : 0;",
            "prismaLiveEngine._netJitterMs",
            "prismaAecState.cpuThrottleMs",
        ]:
            self.assertIn(marker, pcm)

    def test_v247_cpu_stutter_and_ws_backpressure_guards(self):
        rav = (ROOT / "src/web/static/js/views/rooms-avatars-view.js").read_text(encoding="utf-8")
        self.assertIn("ws.bufferedAmount > 32768", rav)
        self.assertIn("_cpuStutter", rav)


if __name__ == "__main__":
    unittest.main()
