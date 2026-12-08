"""Regression tests for Prisma v249 Chrome Native C++ WebRTC AEC3 via Local Loopback RTCPeerConnection."""
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class TestV249WebRtcLoopbackAec3(unittest.TestCase):
    def test_v249_webrtc_loopback_pipeline_and_teardown(self):
        pcm = (ROOT / "src/web/static/js/engine/voice-pcm-audio.js").read_text(encoding="utf-8")
        rav = (ROOT / "src/web/static/js/views/rooms-avatars-view.js").read_text(encoding="utf-8")
        for sym in [
            "function isWebRtcAec3Enabled()",
            "function _teardownWebRtcAec3Loopback()",
            "async function _startWebRtcAec3Loopback(",
            "new RTCPeerConnection()",
            "prismaWebRtcAecAudio",
        ]:
            self.assertIn(sym, pcm)
        self.assertIn("_teardownWebRtcAec3Loopback()", rav)
        self.assertIn("const useWebRtcAec3 =", rav)
        self.assertIn("useHardwareAec = !isMobileDevice || useHeadphoneBarge || useWebRtcAec3;", rav)

    def test_v249_quick_settings_toggle_and_orb_tap_barge_in(self):
        html = (ROOT / "src/web/static/partials/modals/voice-stage.html").read_text(encoding="utf-8")
        vqc = (ROOT / "src/web/static/js/engine/voice-quick-controls.js").read_text(encoding="utf-8")
        self.assertIn('id="vqsWebRtcAec3"', html)
        self.assertIn("interruptVoiceBot()", html)
        self.assertIn("function toggleWebRtcAec3Mode(enabled)", vqc)


if __name__ == "__main__":
    unittest.main()
