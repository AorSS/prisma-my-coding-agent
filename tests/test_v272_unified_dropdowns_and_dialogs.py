import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestV272UnifiedDropdownsAndDialogs(unittest.TestCase):
    def _read(self, rel_path: str) -> str:
        with open(os.path.join(ROOT, rel_path), "r", encoding="utf-8") as f:
            return f.read()

    def test_zero_native_select_opt_outs(self):
        """No <select> in static JS or HTML partials may opt out with data-native-select."""
        for sub in ("src/web/static/js", "src/web/static/partials"):
            base = os.path.join(ROOT, sub)
            for dirpath, _, filenames in os.walk(base):
                for fn in filenames:
                    if not fn.endswith((".js", ".html")):
                        continue
                    p = os.path.join(dirpath, fn)
                    with open(p, "r", encoding="utf-8") as f:
                        txt = f.read()
                    self.assertNotIn(
                        "data-native-select",
                        txt,
                        f"Native browser select opt-out found in {os.path.relpath(p, ROOT)}",
                    )

    def test_ui_select_engine_covers_selects_and_datalists(self):
        js = self._read("src/web/static/js/components/ui/ui-select.js")
        self.assertIn("enhanceDatalistInput", js)
        self.assertIn("openDatalistMenu", js)
        self.assertIn("window.syncPrismaSelect", js)
        self.assertIn("ps-menu-search", js)
        self.assertIn("ps-combo-wrap", js)
        self.assertIn("removeAttribute('list')", js)
        self.assertIn("!_activeMenu.contains(e.target)", js)

    def test_dropdown_and_toast_z_index_above_modals(self):
        btn_css = self._read("src/web/static/css/theme/palette-and-controls/buttons-and-inputs.css")
        self.assertIn("z-index: 10200 !important", btn_css)
        self.assertIn(".ps-combo-wrap", btn_css)
        self.assertIn(".ps-menu-search", btn_css)

        chat_css = self._read("src/web/static/css/theme/layout-and-stage/theme-chat-and-cards.css")
        self.assertIn("z-index: 10300 !important", chat_css)
        self.assertIn(".toast .toast-icon", chat_css)

        dlg_css = self._read("src/web/static/css/base/mobile-and-modals/modals-and-dialogs.css")
        self.assertIn(".prisma-dlg-icon", dlg_css)
        self.assertIn('data-dlg-type="danger"', dlg_css)

    def test_unified_dialogs_and_window_alert_override(self):
        dlg_js = self._read("src/web/static/js/components/dialogs-and-menus.js")
        self.assertIn("function prismaDialogAlert(", dlg_js)
        self.assertIn("window.prismaAlert = prismaDialogAlert", dlg_js)
        self.assertIn("window.prismaConfirm = prismaDialogConfirm", dlg_js)
        self.assertIn("window.prismaPrompt = prismaDialogPrompt", dlg_js)
        self.assertIn("window[_aKey] = function", dlg_js)

        mob_js = self._read("src/web/static/js/components/mobile-first-ux.js")
        self.assertNotIn("prismaDialogBackdrop", mob_js)
        self.assertIn("prismaCustomDialogOverlay", mob_js)

        bk_js = self._read("src/web/static/js/components/ui/ui-backup-panel.js")
        self.assertIn("prismaDialogConfirm", bk_js)

    def test_toast_normalizes_kinds_and_uses_icons(self):
        core_js = self._read("src/web/static/js/prisma-core.js")
        self.assertIn("kind === 'success' ? 'ok'", core_js)
        self.assertIn("ri-checkbox-circle-fill", core_js)
        self.assertIn("ri-error-warning-fill", core_js)
        self.assertIn("toast-icon", core_js)


if __name__ == "__main__":
    unittest.main()
