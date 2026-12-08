import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestV283GlobalThemedTooltips(unittest.TestCase):
    def _read(self, rel_path: str) -> str:
        with open(os.path.join(ROOT, rel_path), "r", encoding="utf-8") as f:
            return f.read()

    def test_global_tooltip_engine_intercepts_all_native_titles(self):
        js = self._read("src/web/static/js/components/ui/ui-tooltip.js")
        self.assertIn("window.upgradePrismaTooltips", js)
        self.assertIn("el.removeAttribute('title')", js)
        self.assertIn("data-prisma-tip", js)
        self.assertIn("pointerover", js)
        self.assertIn("MutationObserver", js)

    def test_tooltip_css_above_modals_and_supports_light_and_dark(self):
        css = self._read("src/web/static/css/theme/palette-and-controls/buttons-and-inputs.css")
        self.assertIn("z-index: 10500;", css)
        self.assertIn('[data-theme="light"] .pt-tooltip', css)


if __name__ == "__main__":
    unittest.main()
