import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class TestV292GlobalSearchModalTransitionAndHistory(unittest.TestCase):
    def test_global_search_modal_has_open_close_transitions(self):
        css = (ROOT / "src/web/static/css/theme/layout-and-stage/theme-chat-and-cards.css").read_text(encoding="utf-8")
        self.assertIn("transition: opacity 200ms ease, visibility 200ms ease;", css)
        self.assertIn("transform: translateY(-14px) scale(0.96);", css)
        self.assertIn(".tb-gs-modal-backdrop.open .tb-gs-modal-dialog {", css)
        self.assertIn("transform: translateY(0) scale(1);", css)

    def test_global_search_modal_has_recent_search_history(self):
        dd = (ROOT / "src/web/static/partials/drawer-and-dialogs.html").read_text(encoding="utf-8")
        self.assertIn('id="topGlobalSearchHistory"', dd)
        self.assertIn("saveTopGlobalSearchHistory", dd)

        js = (ROOT / "src/web/static/js/helpers/fuzzy-search-polish.js").read_text(encoding="utf-8")
        self.assertIn("prisma_global_search_history", js)
        self.assertIn("function renderTopGlobalSearchHistory(", js)
        self.assertIn("function _runTopGlobalSearchAction(", js)


if __name__ == "__main__":
    unittest.main()
