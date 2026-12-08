import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestV279SearchPolishAutoKeyNameAndOnboarding(unittest.TestCase):
    def _read(self, rel_path: str) -> str:
        with open(os.path.join(ROOT, rel_path), "r", encoding="utf-8") as f:
            return f.read()

    def test_dev_toggle_pinned_bottom_role_swap_hidden_and_soft_gray_highlight(self):
        ux = self._read("src/web/static/css/theme/ux-standards.css")
        self.assertIn(".sm-adv-toggle-wrap {\n  margin-top: auto;", ux)
        self.assertIn("#roleSwapCard {\n  display: none !important;", ux)
        self.assertIn("rgba(148, 163, 184, 0.26)", ux)

        md = self._read("src/web/static/css/base/mobile-and-modals/modals-and-dialogs.css")
        self.assertIn("appearance: none !important;", md)
        self.assertIn("border: 1px solid var(--border-strong) !important;", md)

    def test_auto_key_name_formula_with_provider_model_proxy_and_sequence(self):
        smq = self._read("src/web/static/js/views/saved-models-and-quota-view.js")
        self.assertIn("window.buildAutoKeyName = function(provider, model, baseUrl)", smq)
        self.assertIn("parts.push('Proxy')", smq)
        self.assertIn("window.autoFillQuickKeyName = function(force)", smq)

    def test_first_run_onboarding_wizard_wired(self):
        sm_html = self._read("src/web/static/partials/modals/settings-modal.html")
        self.assertIn('id="prismaOnboardingOverlay"', sm_html)
        self.assertIn('id="obStep1"', sm_html)
        self.assertIn('id="obStep2"', sm_html)
        self.assertIn('id="obStep3"', sm_html)

        sm_js = self._read("src/web/static/js/components/settings-modal.js")
        self.assertIn("function openPrismaOnboardingWizard()", sm_js)
        self.assertIn("window.maybeShowPrismaOnboarding", sm_js)

        sync = self._read("src/web/static/js/prisma-state-sync.js")
        self.assertIn("window.maybeShowPrismaOnboarding(st)", sync)


if __name__ == "__main__":
    unittest.main()
