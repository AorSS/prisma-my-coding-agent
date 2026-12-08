import json
from pathlib import Path
import unittest

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class TestI18nFullCoverage(unittest.TestCase):
    EXPECTED_LOCALES = ["th", "en", "ja", "zh", "ko", "es", "fr", "de", "vi", "ar"]

    def test_all_ten_locales_exist_and_have_100_percent_key_parity(self) -> None:
        from src.i18n import I18nManager

        i18n_dir = PROJECT_ROOT / "src/web/static/i18n"
        mgr = I18nManager(i18n_dir)
        listed_codes = {item["code"] for item in mgr.list_locales()}
        for code in self.EXPECTED_LOCALES:
            self.assertIn(code, listed_codes, f"Missing locale bundle: {code}")

        en_bundle = json.loads((i18n_dir / "en.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(en_bundle), 70)
        base_keys = set(en_bundle.keys())

        for code in self.EXPECTED_LOCALES:
            bundle = json.loads((i18n_dir / f"{code}.json").read_text(encoding="utf-8"))
            self.assertEqual(set(bundle.keys()), base_keys, f"Key parity mismatch in {code}.json")
            for k, v in bundle.items():
                self.assertTrue(str(v).strip(), f"Empty translation for {code}:{k}")

        self.assertEqual(mgr.translate("meta.dir", locale="ar"), "rtl")
        self.assertEqual(mgr.translate("meta.dir", locale="en"), "ltr")
        self.assertEqual(mgr.negotiate_accept_language("ko-KR,ko;q=0.9,en;q=0.8"), "ko")
        self.assertEqual(mgr.negotiate_accept_language("ar-SA,ar;q=0.9"), "ar")

    def test_runtime_web_html_and_components_wired_to_i18n(self) -> None:
        from src.web.template_engine import render_html_template

        html = render_html_template(PROJECT_ROOT / "src/web/static/index.html")
        for key in [
            'data-i18n="settings.title"',
            'data-i18n="settings.tab_models"',
            'data-i18n="settings.tab_update"',
            'data-i18n="settings.language"',
            'data-i18n="backup.create_now"',
            'data-i18n-placeholder="settings.search_placeholder"',
            'data-i18n-placeholder="cmd.placeholder"',
            'data-i18n-placeholder="voice.overlay_placeholder"',
        ]:
            self.assertIn(key, html)

        backup_js = (PROJECT_ROOT / "src/web/static/js/components/ui/ui-backup-panel.js").read_text(encoding="utf-8")
        self.assertIn("PrismaI18n.onChange", backup_js)
        self.assertIn("backup.empty_title", backup_js)
        self.assertIn("backup.restore", backup_js)

        i18n_js = (PROJECT_ROOT / "src/web/static/js/core/prisma-i18n.js").read_text(encoding="utf-8")
        self.assertIn("onChange(fn)", i18n_js)
        self.assertIn("data-i18n-aria-label", i18n_js)

    def test_react_and_flutter_components_wired_to_i18n_and_rtl(self) -> None:
        ctx_tsx = (PROJECT_ROOT / "frontend/src/i18n/I18nContext.tsx").read_text(encoding="utf-8")
        self.assertIn("I18nProvider", ctx_tsx)
        self.assertIn("useI18n", ctx_tsx)
        self.assertIn("'ar'", ctx_tsx)

        for rel in [
            "frontend/src/components/ui/LanguageSwitcher.tsx",
            "frontend/src/components/ui/BackupManagerPanel.tsx",
            "frontend/src/components/VoicePanel.tsx",
            "frontend/src/components/SettingsPanel.jsx",
        ]:
            content = (PROJECT_ROOT / rel).read_text(encoding="utf-8")
            self.assertIn("useI18n", content, f"{rel} should use useI18n()")

        fl_i18n = (PROJECT_ROOT / "mobile_flutter/lib/services/i18n_service.dart").read_text(encoding="utf-8")
        self.assertIn("TextDirection", fl_i18n)
        self.assertIn("'ar'", fl_i18n)
        fl_settings = (PROJECT_ROOT / "mobile_flutter/lib/screens/settings_screen.dart").read_text(encoding="utf-8")
        self.assertIn("Directionality", fl_settings)
        self.assertIn("_i18n.t(", fl_settings)
        fl_backup = (PROJECT_ROOT / "mobile_flutter/lib/widgets/backup_panel.dart").read_text(encoding="utf-8")
        self.assertIn("backup.title", fl_backup)

    def test_topbar_globe_switcher_and_full_english_phrase_coverage(self) -> None:
        import re
        from html.parser import HTMLParser
        from src.i18n import I18nManager
        from src.web.template_engine import render_html_template

        mgr = I18nManager(PROJECT_ROOT / "src/web/static/i18n")
        codes = [item["code"] for item in mgr.list_locales()]
        self.assertNotIn("phrases-en", codes)

        html = render_html_template(PROJECT_ROOT / "src/web/static/index.html")
        self.assertIn('id="moreMenuLangSelect"', html)
        self.assertNotIn('id="btnQuickLang"', html)
        self.assertIn('id="btnSmQuickLang"', html)
        self.assertIn("togglePrismaQuickLangMenu", html)

        phrases_en = json.loads((PROJECT_ROOT / "src/web/static/i18n/phrases-en.json").read_text(encoding="utf-8"))
        thai_re = re.compile(r"[\u0e00-\u0e7f]")
        found = set()
        class P(HTMLParser):
            def handle_starttag(self, tag, attrs):
                for k, v in attrs:
                    if k in ("placeholder", "title", "aria-label") and v and thai_re.search(v):
                        found.add(v.strip())
            def handle_data(self, data):
                s = re.sub(r"\s+", " ", data).strip()
                if s and thai_re.search(s):
                    found.add(s)
        for p in sorted((PROJECT_ROOT / "src/web/static/partials").rglob("*.html")):
            parser = P()
            parser.feed(p.read_text(encoding="utf-8"))
        missing = found - set(phrases_en.keys())
        self.assertEqual(len(missing), 0, f"Untranslated Thai UI phrases: {sorted(missing)[:5]}")


if __name__ == "__main__":
    unittest.main()
