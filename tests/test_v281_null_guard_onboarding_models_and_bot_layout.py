import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestV281NullGuardOnboardingModelsAndBotLayout(unittest.TestCase):
    def _read(self, rel_path: str) -> str:
        with open(os.path.join(ROOT, rel_path), "r", encoding="utf-8") as f:
            return f.read()

    def test_load_config_null_guards_removed_role_swap_elements(self):
        ss = self._read("src/web/static/js/views/skills-studio-view.js")
        self.assertNotIn("document.getElementById('swapProvider').innerHTML =", ss)
        self.assertNotIn("document.getElementById('modelsSummary').textContent =", ss)
        self.assertIn("if (_spEl) _spEl.innerHTML =", ss)
        self.assertIn("if (_msEl) _msEl.textContent =", ss)

    def test_onboarding_wizard_has_12_providers_including_chinese_and_model_select(self):
        sm_html = self._read("src/web/static/partials/modals/settings-modal.html")
        for key in ("gemini", "anthropic", "openai", "deepseek", "qwen", "kimi", "glm", "minimax", "xai", "openrouter", "ollama", "local_proxy"):
            self.assertIn(f'data-ob-prov="{key}"', sm_html)
        self.assertIn('id="obModelSelect"', sm_html)

        sm_js = self._read("src/web/static/js/components/settings-modal.js")
        self.assertIn("function _obPopulateModelSelect(", sm_js)
        self.assertIn("function obOnModelSelectChange(", sm_js)

    def test_bot_channel_cards_use_clean_two_line_subtitle_and_copy_url_btn(self):
        ss = self._read("src/web/static/js/views/skills-studio-view.js")
        self.assertIn("คัดลอก URL", ss)
        self.assertIn("● เชื่อมต่อแล้ว", ss)


if __name__ == "__main__":
    unittest.main()
