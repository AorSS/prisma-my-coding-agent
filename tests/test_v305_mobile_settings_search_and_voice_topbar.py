"""Regression tests for Prisma v305: Mobile settings alignment, voice alias routing, multilingual search, and voice topbar."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class TestV305MobileSettingsSearchAndVoiceTopbar(unittest.TestCase):
    def test_mobile_settings_sidebar_stretch_and_fixed_search_dropdown(self):
        css = (ROOT / "src/web/static/css/theme/mobile-first-app.css").read_text(encoding="utf-8")
        self.assertIn("align-items: stretch !important;", css)
        self.assertIn("#smBackendGroup", css)
        self.assertIn("#settingsModalOverlay .sm-search-results", css)
        self.assertIn("position: fixed !important;", css)
        self.assertLess(len(css.splitlines()), 1000)

    def test_voice_topbar_mobile_media_after_base_rules_and_present_label_ellipsis(self):
        css = (ROOT / "src/web/static/css/base/voice-and-stage/voice-controls-and-stage.css").read_text(encoding="utf-8")
        base_pos = css.find(".voice-min-btn {")
        media_pos = css.find("@media (max-width: 640px)")
        self.assertNotEqual(base_pos, -1)
        self.assertNotEqual(media_pos, -1)
        self.assertGreater(media_pos, base_pos)
        self.assertIn("#voiceStageSwitcher.voice-stage-switcher", css)
        self.assertIn("max-width: calc(100% - 114px) !important;", css)
        self.assertIn("#vTabPresent.voice-stage-tab { display: block !important;", css)

    def test_settings_modal_voice_alias_routes_to_profiles_and_expands_voice_accordion(self):
        js = (ROOT / "src/web/static/js/components/settings-modal.js").read_text(encoding="utf-8")
        self.assertIn("const focusVoiceSection = (pane === 'voice');", js)
        self.assertIn("if (pane === 'voice') pane = 'profiles';", js)
        self.assertIn("document.getElementById('smMountVoice')", js)
        self.assertIn("det.open = true;", js)

    def test_settings_fuzzy_search_supports_cross_language_voice_aliases(self):
        js = (ROOT / "src/web/static/js/helpers/fuzzy-search-polish.js").read_text(encoding="utf-8")
        self.assertIn("_SM_PANE_ALIASES", js)
        self.assertIn("sprache", js)
        self.assertIn("voice", js)
        self.assertIn("_smExtraKeywords", js)


if __name__ == "__main__":
    unittest.main()
