import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class TestV290SearchDropdownLayoutAndPlaceholderFix(unittest.TestCase):
    def test_settings_search_icon_scoped_to_direct_child_and_structured_items(self):
        css = (ROOT / "src/web/static/css/base/mobile-and-modals/modals-and-dialogs.css").read_text(encoding="utf-8")
        self.assertIn(".sm-search-wrap > i {", css)
        self.assertNotIn(".sm-search-wrap i {", css)
        self.assertIn(".sm-search-item-ico {", css)
        self.assertIn(".sm-search-item-body {", css)

        js = (ROOT / "src/web/static/js/helpers/fuzzy-search-polish.js").read_text(encoding="utf-8")
        self.assertIn('class="sm-search-item-ico"', js)
        self.assertIn('class="sm-search-item-body"', js)

    def test_prisma_select_search_input_beats_global_input_padding(self):
        css = (ROOT / "src/web/static/css/theme/palette-and-controls/buttons-and-inputs.css").read_text(encoding="utf-8")
        self.assertIn('.ps-menu-search-wrap input.ps-menu-search[type="text"]', css)
        self.assertIn("padding: 0 12px 0 34px !important;", css)


if __name__ == "__main__":
    unittest.main()
