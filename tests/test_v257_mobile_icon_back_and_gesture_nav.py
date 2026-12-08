"""Tests for Prisma v257: Icon-Only Mobile Back Buttons & Android System Back Gesture Navigation."""

from __future__ import annotations

from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parent.parent


class TestV257MobileIconBackAndGestureNav(unittest.TestCase):
    def test_mobile_back_buttons_are_icon_only_without_thai_label(self) -> None:
        stage_html = (ROOT / "src/web/static/partials/tab-chat-stage.html").read_text(encoding="utf-8")
        mf_js = (ROOT / "src/web/static/js/components/mobile-first-ux.js").read_text(encoding="utf-8")
        self.assertIn('id="mobileStageBackBtn"', stage_html)
        self.assertNotIn("</i> กลับแชท</button>", stage_html)
        self.assertNotIn("</i> กลับ</button>", mf_js)
        self.assertIn('id="smMobileBackBtn"', mf_js)

    def test_android_back_gesture_history_popstate_engine_present(self) -> None:
        mf_js = (ROOT / "src/web/static/js/components/mobile-first-ux.js").read_text(encoding="utf-8")
        for needle in (
            "initPrismaMobileBackGesture",
            "window.history.pushState",
            "window.addEventListener('popstate'",
            "window.PrismaBackNav",
            "case 'settings_detail':",
            "case 'voice_present':",
            "case 'stage_board':",
        ):
            self.assertIn(needle, mf_js)


if __name__ == "__main__":
    unittest.main()
