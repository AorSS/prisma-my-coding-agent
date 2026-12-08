"""Regression tests for Prisma v306: Native flat mobile settings, edge-to-edge detail panes, chat wrap, and Arabic RTL."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class TestV306MobileNativeSettingsChatWrapAndRtl(unittest.TestCase):
    def test_mobile_settings_list_is_flat_hairline_and_detail_is_edge_to_edge(self):
        css = (ROOT / "src/web/static/css/theme/mobile-first-app.css").read_text(encoding="utf-8")
        self.assertIn("border-bottom: 1px solid var(--border) !important;", css)
        self.assertIn("border-radius: 0 !important;", css)
        self.assertIn("#settingsModalOverlay .sm-content details.st-acc .card", css)
        self.assertIn("#settingsModalOverlay .voice-viz-preview-modes", css)
        self.assertLess(len(css.splitlines()), 1000)

    def test_mobile_chat_bubble_actions_compact_single_row_and_scrollable_chips(self):
        css = (ROOT / "src/web/static/css/theme/mobile-first-app.css").read_text(encoding="utf-8")
        self.assertIn(".msg-row.assistant .msg-foot {", css)
        self.assertIn("font-size: 10.5px !important; gap: 3px !important;", css)
        self.assertIn(".prisma-followup-row {", css)
        self.assertIn("flex-wrap: nowrap !important; overflow-x: auto !important;", css)

    def test_arabic_rtl_layout_mirroring_and_bidi_isolation(self):
        css = (ROOT / "src/web/static/css/theme/v254-ui-polish.css").read_text(encoding="utf-8")
        self.assertIn('[dir="rtl"] #settingsModalOverlay .sm-header .sm-search-wrap > i', css)
        self.assertIn('[dir="rtl"] .ri-arrow-left-s-line', css)
        self.assertIn('[dir="rtl"] #sidebar,', css)
        self.assertIn("unicode-bidi: isolate;", css)
        self.assertIn("transform: scaleX(-1);", css)


if __name__ == "__main__":
    unittest.main()
