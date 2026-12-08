"""Tests for Prisma v251: WebRTC Silent Audio Fix (Stereo Opus + Transceiver Order + Watchdog) & Non-Blocking Top Toast Pill."""

from __future__ import annotations

from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parent.parent


class TestV251WebRtcAudioFixAndTopToast(unittest.TestCase):
    def test_webrtc_bridge_uses_stereo_opus_and_post_remote_sdp_transceiver(self) -> None:
        src = (ROOT / "src/web/webrtc_voice_bridge.py").read_text(encoding="utf-8")
        self.assertIn('layout="stereo"', src)
        self.assertIn("tr.sender.replaceTrack(out_track)", src)
        idx_remote = src.index("await pc.setRemoteDescription(")
        idx_bind = src.index("tr.sender.replaceTrack(out_track)")
        idx_answer = src.index("answer = await pc.createAnswer()")
        self.assertLess(idx_remote, idx_bind)
        self.assertLess(idx_bind, idx_answer)

    def test_frontend_webrtc_chunks_8kb_verifies_play_and_has_silence_watchdog(self) -> None:
        js = (ROOT / "src/web/static/js/engine/voice-pcm-audio.js").read_text(encoding="utf-8")
        self.assertNotIn("el.style.display = 'none';", js)
        for needle in (
            "const MAX_DC_PCM_BYTES = 8192;",
            "prismaLiveEngine._serverRtcPlayReady = true;",
            "_serverRtcWatchdogArmed",
            "r.type === 'inbound-rtp'",
        ):
            self.assertIn(needle, js)

    def test_toast_moved_to_non_blocking_top_center_pill(self) -> None:
        css_main = (ROOT / "src/web/static/css/theme/layout-and-stage/theme-chat-and-cards.css").read_text(encoding="utf-8")
        css_mob = (ROOT / "src/web/static/css/theme/responsive-mobile/mobile-topbar-and-composer.css").read_text(encoding="utf-8")
        core_js = (ROOT / "src/web/static/js/prisma-core.js").read_text(encoding="utf-8")
        self.assertIn("top: calc(10px + env(safe-area-inset-top, 0px)) !important;", css_main)
        self.assertIn("bottom: auto !important;", css_main)
        self.assertIn("pointer-events: none !important;", css_main)
        self.assertIn("border-radius: 999px !important;", css_main)
        self.assertNotIn("bottom: calc(14px + env(safe-area-inset-bottom, 0px)) !important;", css_mob)
        self.assertIn("while (wrap.children.length >= 1)", core_js)
        self.assertIn("const ttlMs = (kind === 'err') ? 3200 : 1800;", core_js)


if __name__ == "__main__":
    unittest.main()
