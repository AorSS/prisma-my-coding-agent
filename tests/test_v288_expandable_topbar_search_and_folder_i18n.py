import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class TestV288ExpandableTopbarSearchAndFolderI18n(unittest.TestCase):
    def test_stage_folder_stats_badge_has_english_dynamic_pattern(self):
        src = (ROOT / "src/web/static/js/core/prisma-i18n.js").read_text(encoding="utf-8")
        self.assertIn("$1 · $2 folder(s)", src)
        self.assertIn("$1 · $2 folder(s) · $3 AI-touched", src)

    def test_topbar_search_starts_as_icon_and_expands_over_room_pill(self):
        tb = (ROOT / "src/web/static/partials/topbar.html").read_text(encoding="utf-8")
        self.assertIn('id="topGlobalSearchToggle"', tb)
        self.assertIn("expandTopGlobalSearch()", tb)

        css = (ROOT / "src/web/static/css/theme/layout-and-stage/theme-chat-and-cards.css").read_text(encoding="utf-8")
        self.assertIn(".tb-gs-trigger", css)
        self.assertIn(".tb-global-search.expanded .tb-gs-bar", css)

        js = (ROOT / "src/web/static/js/helpers/fuzzy-search-polish.js").read_text(encoding="utf-8")
        self.assertIn("function expandTopGlobalSearch()", js)
        self.assertIn("openTopGlobalSearch()", js)
        self.assertIn("modal.classList.remove('open')", js)


if __name__ == "__main__":
    unittest.main()
