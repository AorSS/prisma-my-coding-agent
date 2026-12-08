import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class TestV291DropdownAlignHistoryAndMicIcon(unittest.TestCase):
    def test_settings_search_dropdown_aligned_and_themed_history(self):
        css = (ROOT / "src/web/static/css/base/mobile-and-modals/modals-and-dialogs.css").read_text(encoding="utf-8")
        self.assertIn("left: 50%; right: auto; translate: -50% 0;", css)
        self.assertIn(".sm-search-hist-head {", css)
        self.assertIn(".sm-search-hist-row {", css)

        sm = (ROOT / "src/web/static/partials/modals/settings-modal.html").read_text(encoding="utf-8")
        self.assertIn('autocomplete="off"', sm)
        self.assertIn('onfocus="onSettingsSearchFocus()"', sm)

        js = (ROOT / "src/web/static/js/helpers/fuzzy-search-polish.js").read_text(encoding="utf-8")
        self.assertIn("function renderSettingsSearchHistory()", js)
        self.assertIn("function saveSettingsSearchHistory(", js)
        self.assertIn("ri-history-line", js)

        phrases = json.loads((ROOT / "src/web/static/i18n/phrases-en.json").read_text(encoding="utf-8"))
        self.assertEqual(phrases.get("ประวัติการค้นหาล่าสุด"), "Recent Searches")
        self.assertEqual(phrases.get("ล้าง"), "Clear")

    def test_voice_room_mic_emoji_replaced_with_font_icon(self):
        fr = (ROOT / "src/web/static/js/helpers/format-and-render.js").read_text(encoding="utf-8")
        self.assertIn("function formatRoomTitleHtml(", fr)
        self.assertIn("ri-mic-line room-voice-ico", fr)

        pc = (ROOT / "src/web/static/js/prisma-core.js").read_text(encoding="utf-8")
        self.assertIn("formatRoomTitleHtml(s.title, highlightQuery)", pc)

        us = (ROOT / "src/web/static/js/components/ui/ui-select.js").read_text(encoding="utf-8")
        self.assertIn("ri-mic-line room-voice-ico", us)
        self.assertIn("ps-opt-inline", us)


if __name__ == "__main__":
    unittest.main()
