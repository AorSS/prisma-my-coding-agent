"""Tests for Prisma v250: Real Python aiortc WebRTC Audio Bridge (Tailscale Direct UDP + Native AEC3)."""

from __future__ import annotations

import array
from pathlib import Path
import unittest

from src.web.webrtc_voice_bridge import WEBRTC_VOICE_BRIDGE, resample_pcm16_to_48k


ROOT = Path(__file__).resolve().parent.parent


class TestV250PythonAiortcWebRtcBridge(unittest.TestCase):
    def test_resample_pcm16_24k_to_48k_and_clipping(self) -> None:
        # 10 samples @ 24kHz -> 20 samples @ 48kHz
        src_arr = array.array("h", [0, 1000, 2000, 3000, 4000, -4000, -3000, -2000, -1000, 0])
        out_bytes = resample_pcm16_to_48k(src_arr.tobytes(), in_rate=24000, gain=1.0)
        out_arr = array.array("h")
        out_arr.frombytes(out_bytes)
        self.assertEqual(len(out_arr), 20)
        self.assertEqual(out_arr[0], 0)
        self.assertEqual(out_arr[-1], 0)

        # High gain clamps safely to Int16 bounds
        loud = array.array("h", [25000, -25000])
        clipped = array.array("h")
        clipped.frombytes(resample_pcm16_to_48k(loud.tobytes(), in_rate=48000, gain=2.0))
        self.assertEqual(clipped[0], 32767)
        self.assertEqual(clipped[1], -32768)

        # Empty / single trailing byte returns empty
        self.assertEqual(resample_pcm16_to_48k(b"", in_rate=24000), b"")
        self.assertEqual(resample_pcm16_to_48k(b"\x01", in_rate=24000), b"")

    def test_bridge_status_and_close_session_safe(self) -> None:
        st = WEBRTC_VOICE_BRIDGE.get_status()
        self.assertTrue(st.get("ok"))
        self.assertIn("available", st)
        self.assertIn("active_sessions", st)
        closed = WEBRTC_VOICE_BRIDGE.close_session("rtc_nonexistent")
        self.assertTrue(closed.get("ok"))
        self.assertFalse(closed.get("closed"))

    def test_backend_webrtc_routes_registered(self) -> None:
        get_src = (ROOT / "src/web/routes/workspace_data_api.py").read_text(encoding="utf-8")
        post_src = (ROOT / "src/web/routes/post_profiles_and_voice.py").read_text(encoding="utf-8")
        self.assertIn("/api/voice/webrtc/status", get_src)
        self.assertIn("/api/voice/webrtc/offer", post_src)
        self.assertIn("/api/voice/webrtc/close", post_src)

    def test_frontend_wires_python_aiortc_bridge_and_barge_in_flush(self) -> None:
        pcm_js = (ROOT / "src/web/static/js/engine/voice-pcm-audio.js").read_text(encoding="utf-8")
        rv_js = (ROOT / "src/web/static/js/views/rooms-avatars-view.js").read_text(encoding="utf-8")
        for needle in (
            "async function _startServerWebRtcBridge",
            "/api/voice/webrtc/status",
            "/api/voice/webrtc/offer",
            "/api/voice/webrtc/close",
            "createDataChannel('prisma_audio'",
            "JSON.stringify({ cmd: 'flush' })",
            "prismaLiveEngine._serverWebRtcActive",
        ):
            self.assertIn(needle, pcm_js)
        self.assertIn("_startServerWebRtcBridge(stream, mySeq)", rv_js)
        self.assertIn("Python WebRTC AEC3 (aiortc)", rv_js)


if __name__ == "__main__":
    unittest.main()
