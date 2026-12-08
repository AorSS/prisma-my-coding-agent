import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestV278SidebarScopeStep2NameAndBotCards(unittest.TestCase):
    def _read(self, rel_path: str) -> str:
        with open(os.path.join(ROOT, rel_path), "r", encoding="utf-8") as f:
            return f.read()

    def test_sidebar_no_gap_and_scope_inline_in_header(self):
        sm = self._read("src/web/static/partials/modals/settings-modal.html")
        self.assertNotIn("margin-top:auto", sm)
        self.assertIn('id="smBackendGroup"', sm)
        # #smScopeMount lives cleanly inside #sm-pane-models header row
        self.assertLess(sm.index('id="sm-pane-models"'), sm.index('id="smScopeMount"'))

    def test_step2_has_key_name_input_and_no_fetch_models_button(self):
        mv = self._read("src/web/static/partials/settings/pane-models-voice.html")
        self.assertIn('id="quickKeyName"', mv)
        self.assertNotIn("fetchModelsFromEndpoint()", mv)

        smq = self._read("src/web/static/js/views/saved-models-and-quota-view.js")
        self.assertIn("document.getElementById('quickKeyName')", smq)

    def test_bots_list_uses_clean_cards_without_table_wrapping(self):
        ss = self._read("src/web/static/js/views/skills-studio-view.js")
        self.assertIn("bot-channel-card", ss)
        self.assertIn("enhanceAllPrismaSelects(listEl)", ss)


if __name__ == "__main__":
    unittest.main()
