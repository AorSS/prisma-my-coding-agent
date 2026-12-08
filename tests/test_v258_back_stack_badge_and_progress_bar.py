"""Prisma v258 regression tests:
1. Full Navigation-Stack Android Back Gesture (real IDs #prismaVoiceModal, .sm-dialog.sm-mobile-detail, _navStack, double-swipe root exit, #smMobileRootBackBtn)
2. Zero stuck Android One UI notification badge '1' (unified /sw.js, SW PRISMA_CLEAR_BADGE, OS notification only when hidden/unfocused)
3. Non-shrinking full-width update progress bar (#cloudUpdateProgressWrap outside .row + 100% flex-basis CSS)
"""
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parent.parent


class TestV258BackStackBadgeAndProgressBar(unittest.TestCase):
    def test_back_nav_uses_real_voice_and_settings_selectors_with_stack(self):
        js = (ROOT / "src/web/static/js/components/mobile-first-ux.js").read_text(encoding="utf-8")
        self.assertIn("prismaVoiceModal", js)
        self.assertIn("showing-present", js)
        self.assertIn("setVoiceStageView('voice')", js)
        self.assertIn("#settingsModalOverlay .sm-dialog", js)
        self.assertIn("const _navStack = [];", js)
        self.assertIn("ปัดกลับอีกครั้งเพื่อออกจากแอป", js)
        self.assertIn("goBack", js)

    def test_settings_modal_has_mobile_root_back_btn_and_full_width_progress_bar(self):
        html = (ROOT / "src/web/static/partials/modals/settings-modal.html").read_text(encoding="utf-8")
        self.assertIn('id="smMobileRootBackBtn"', html)
        self.assertIn("window.PrismaBackNav.goBack()", html)
        # Ensure #cloudUpdateProgressWrap is outside the button .row wrapper
        btn_idx = html.index('id="btnApplyCloudUpd"')
        close_row_idx = html.index("</div>", btn_idx)
        prog_idx = html.index('id="cloudUpdateProgressWrap"')
        self.assertLess(close_row_idx, prog_idx, "#cloudUpdateProgressWrap must be outside button .row")

        css = (ROOT / "src/web/static/css/theme/v254-ui-polish.css").read_text(encoding="utf-8")
        self.assertIn("PRISMA v258:", css)
        self.assertIn("min-width: 100% !important;", css)
        self.assertIn("flex: 1 0 100% !important;", css)
        self.assertIn("#smMobileRootBackBtn", css)

    def test_android_badge_hygiene_and_unified_service_worker(self):
        nc = (ROOT / "src/web/static/js/components/notification-center.js").read_text(encoding="utf-8")
        self.assertNotIn("register('/sw-noti.js'", nc)
        self.assertIn("PRISMA_CLEAR_BADGE", nc)
        self.assertIn("const shouldShowBadge = false;", nc)
        self.assertIn("window.addEventListener('pageshow'", nc)

        sw = (ROOT / "src/web/static/sw.js").read_text(encoding="utf-8")
        self.assertIn("PRISMA_CLEAR_BADGE", sw)
        self.assertIn("_clearSwBadgesAndNotifications", sw)
        self.assertIn("notificationclick", sw)


if __name__ == "__main__":
    unittest.main()
