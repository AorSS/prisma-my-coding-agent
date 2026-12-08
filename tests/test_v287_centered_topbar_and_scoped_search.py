import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class TestV287CenteredTopbarAndScopedSearch(unittest.TestCase):
    def test_group_rooms_button_removed_from_topbar_and_kept_in_more_menu(self):
        tb = (ROOT / "src/web/static/partials/topbar.html").read_text(encoding="utf-8")
        self.assertNotIn('id="btnGroupRooms"', tb)
        self.assertIn("openGroupRoomsModal()", tb)  # still accessible in moreMenuPop

    def test_topbar_has_true_grid_centering_and_scoped_global_search(self):
        tb = (ROOT / "src/web/static/partials/topbar.html").read_text(encoding="utf-8") + (ROOT / "src/web/static/partials/drawer-and-dialogs.html").read_text(encoding="utf-8")
        self.assertIn('id="topGlobalSearchWrap"', tb)
        self.assertIn('id="topGlobalSearchInput"', tb)
        self.assertIn("setTopGlobalSearchScope('rooms')", tb)
        self.assertIn("setTopGlobalSearchScope('messages')", tb)
        self.assertIn("setTopGlobalSearchScope('settings')", tb)
        self.assertIn("setTopGlobalSearchScope('profiles')", tb)

        css = (ROOT / "src/web/static/css/theme/layout-and-stage/theme-chat-and-cards.css").read_text(encoding="utf-8")
        self.assertIn("grid-template-columns: 1fr auto 1fr", css)
        self.assertIn(".tb-global-search", css)

        js = (ROOT / "src/web/static/js/helpers/fuzzy-search-polish.js").read_text(encoding="utf-8")
        self.assertIn("function openTopGlobalSearch", js)
        self.assertIn("function setTopGlobalSearchScope", js)
        self.assertIn("function renderTopGlobalSearch", js)

        phrases = json.loads((ROOT / "src/web/static/i18n/phrases-en.json").read_text(encoding="utf-8"))
        self.assertIn("ค้นหา (เลือกหมวดได้)...", phrases)


if __name__ == "__main__":
    unittest.main()
