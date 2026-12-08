import json
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestV273ProfileDropdownVoiceIconsAndI18n(unittest.TestCase):
    def _read(self, rel_path: str) -> str:
        with open(os.path.join(ROOT, rel_path), "r", encoding="utf-8") as f:
            return f.read()

    def test_profile_dropdown_scroll_grace_and_topbar_zindex(self):
        sel_js = self._read("src/web/static/js/components/ui/ui-select.js")
        self.assertIn("_menuOpenedAt = Date.now()", sel_js)
        self.assertIn("preventScroll: true", sel_js)
        self.assertNotIn("selBtn.scrollIntoView", sel_js)

        mob_css = self._read("src/web/static/css/theme/mobile-first-app.css")
        self.assertIn("z-index: 30 !important;", mob_css)
        ss_css = self._read("src/web/static/css/base/mobile-and-modals/settings-shell.css")
        self.assertIn(".tb-left { flex: 1 1 auto; overflow: visible !important;", ss_css)
        vo_css = self._read("src/web/static/css/base/voice-and-stage/voice-overlay-and-tabs.css")
        self.assertIn("z-index: 450;", vo_css)

        dlg_css = self._read("src/web/static/css/base/mobile-and-modals/modals-and-dialogs.css")
        self.assertIn("z-index: 3200 !important; pointer-events: auto;", dlg_css)

    def test_voice_topbar_and_minimized_pill_icon_sizes(self):
        vc_css = self._read("src/web/static/css/base/voice-and-stage/voice-controls-and-stage.css")
        self.assertIn(".voice-top #voiceNewMenuBtn", vc_css)
        self.assertIn("font-size: 20px !important;", vc_css)
        self.assertIn("font-size: 21px !important;", vc_css)

        vo_css = self._read("src/web/static/css/base/voice-and-stage/voice-overlay-and-tabs.css")
        self.assertIn(
            ".prisma-voice-modal.minimized-pill .voice-ctrl-btn { width: 44px !important; height: 44px !important; font-size: 20px !important; }",
            vo_css,
        )
        self.assertIn(".prisma-voice-modal.minimized-pill #voiceMinBtn", vo_css)

    def test_expanded_english_i18n_coverage_for_dialogs_notifications_and_buttons(self):
        with open(os.path.join(ROOT, "src/web/static/i18n/phrases-en.json"), "r", encoding="utf-8") as f:
            phrases = json.load(f)
        self.assertGreaterEqual(len(phrases), 1450)
        for key in (
            "ยืนยันการดำเนินการ",
            "ทดสอบการแจ้งเตือน Prisma",
            "ปิดไมค์ชั่วคราว (ยังฟังบอทพูดได้ตามปกติ)",
            "พัก (Pause)",
            "ทำต่อ (Resume)",
            "ตั้งค่าด่วน Prisma 3 ขั้น",
            "กว้างเต็มจอ",
            "ปกติ",
        ):
            self.assertIn(key, phrases, f"Missing English translation for: {key}")

        i18n_js = self._read("src/web/static/js/core/prisma-i18n.js")
        self.assertIn("Switch to $1", i18n_js)
        self.assertIn("Running in $1 room(s)", i18n_js)
        self.assertIn("Delete profile $1?", i18n_js)

        dlg_js = self._read("src/web/static/js/components/dialogs-and-menus.js")
        self.assertIn("function _tDlg(", dlg_js)

        noti_js = self._read("src/web/static/js/components/notification-center.js")
        self.assertIn("function _tNoti(", noti_js)


if __name__ == "__main__":
    unittest.main()
