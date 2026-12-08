"""Regression tests for Prisma v252: Fix WebRTC self-kill bug that stopped dest.stream and closed Python aiortc bridge."""

from __future__ import annotations

from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parent.parent


class TestV252WebRtcSelfKillAudioFix(unittest.TestCase):
    def test_local_loopback_never_stops_own_dest_stream_or_server_rtc(self) -> None:
        js = (ROOT / "src/web/static/js/engine/voice-pcm-audio.js").read_text(encoding="utf-8")
        self.assertIn("function _teardownLocalLoopbackOnly(preserveStream)", js)
        self.assertIn("function _teardownServerWebRtcBridge()", js)
        self.assertIn("_teardownLocalLoopbackOnly(destStream);", js)
        self.assertIn("const serverRtcInUse = !!(prismaLiveEngine._serverRtcPc || prismaLiveEngine._serverWebRtcActive);", js)
        # Ensure _startWebRtcAec3Loopback does NOT call full _teardownWebRtcAec3Loopback()
        start_idx = js.index("async function _startWebRtcAec3Loopback(")
        end_idx = js.index("function _ensureLiveAudioOutputChain(", start_idx)
        loop_body = js[start_idx:end_idx]
        self.assertNotIn("_teardownWebRtcAec3Loopback()", loop_body)

    def test_pill_preserves_python_webrtc_label(self) -> None:
        rv = (ROOT / "src/web/static/js/views/rooms-avatars-view.js").read_text(encoding="utf-8")
        self.assertIn("!prismaLiveEngine._serverWebRtcActive && !prismaLiveEngine._serverRtcPc", rv)


if __name__ == "__main__":
    unittest.main()
