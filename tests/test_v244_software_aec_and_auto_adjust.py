"""Regression tests for Prisma v244 Software Echo Canceller (2-Way Delay + NLMS) & 2s Auto-Adjust."""
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class TestV244SoftwareAecAndAutoAdjust(unittest.TestCase):
    def test_v244_aec_engine_and_auto_adjust_present_in_pcm_audio(self):
        pcm = (ROOT / "src/web/static/js/engine/voice-pcm-audio.js").read_text(encoding="utf-8")
        for sym in [
            "function getPrismaAecConfig()",
            "function savePrismaAecConfig(patch)",
            "function _aecPushRefPcm(",
            "function _aecProcessMicFrame16k(",
            "function _buildCalibrationChirp16k(",
            "function _estimateLagCrossCorr16k(",
            "async function runPrismaAecAutoAdjust()",
            "_aecClearRefBuffer()",
        ]:
            self.assertIn(sym, pcm)

    def test_v244_quick_settings_ui_and_wiring(self):
        html = (ROOT / "src/web/static/partials/modals/voice-stage.html").read_text(encoding="utf-8")
        vqc = (ROOT / "src/web/static/js/engine/voice-quick-controls.js").read_text(encoding="utf-8")
        rav = (ROOT / "src/web/static/js/views/rooms-avatars-view.js").read_text(encoding="utf-8")
        for el_id in ["vqsAecEnabled", "vqsAecAutoBtn", "vqsAecStatus", "vqsAecAiDelay", "vqsAecMicDelay", "vqsAecStrength"]:
            self.assertIn(el_id, html)
        for el_id in ["vqsAecEnabled", "vqsAecStatus", "vqsAecAiDelay", "vqsAecMicDelay", "vqsAecStrength"]:
            self.assertIn(el_id, vqc)
        self.assertIn("_aecProcessMicFrame16k(", rav)
        self.assertIn("prismaLiveEngine._calibratingAec", rav)


if __name__ == "__main__":
    unittest.main()
