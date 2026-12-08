"""v230 Native-Grade Mobile-First UX/UI Standards Verification."""

from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "src/web/static"


class TestV230MobileFirstUX(unittest.TestCase):
    def test_mobile_first_css_loaded_and_scoped_to_mobile(self) -> None:
        theme_css = (STATIC / "css/prisma-theme.css").read_text(encoding="utf-8")
        self.assertIn('@import url("./theme/mobile-first-app.css");', theme_css)
        mob_css = (STATIC / "css/theme/mobile-first-app.css").read_text(encoding="utf-8")
        for marker in (
            "--mobile-vh",
            "env(safe-area-inset-top",
            "env(safe-area-inset-bottom",
            "font-size: 16px !important",
            "#mobileQuickNewChatBtn",
            "#mobileComposerPlusBtn",
            ".sm-mobile-detail",
            "#smMobileBackBar",
            "#smMobileStickySave",
            "#mobileComposerSheet",
            "prismaSheetUp",
        ):
            self.assertIn(marker, mob_css)

    def test_mobile_first_js_and_html_wiring(self) -> None:
        mob_js = (STATIC / "js/components/mobile-first-ux.js").read_text(encoding="utf-8")
        for fn in (
            "initVisualViewportSync",
            "openMobileComposerSheet",
            "closeAllMobileSheets",
            "attachSwipeDownToClose",
            "enterMobileSettingsDetail",
            "showMobileSettingsList",
        ):
            self.assertIn(fn, mob_js)

        scripts = (STATIC / "partials/scripts.html").read_text(encoding="utf-8")
        self.assertIn("/static/js/components/mobile-first-ux.js", scripts)

        topbar = (STATIC / "partials/topbar.html").read_text(encoding="utf-8")
        self.assertIn('id="mobileQuickNewChatBtn"', topbar)

        chat_stage = (STATIC / "partials/tab-chat-stage.html").read_text(encoding="utf-8")
        self.assertIn('id="mobileComposerPlusBtn"', chat_stage)

        sm_js = (STATIC / "js/components/settings-modal.js").read_text(encoding="utf-8")
        self.assertIn("PrismaMobileUX", sm_js)



    def test_v231_mobile_settings_layout_clean_roles_and_model_dropdowns(self):
        """v231: Guard against #smScopeMount blank-space bug, legacy internal roles, and empty model dropdowns."""
        bp_css = (STATIC / "css" / "theme" / "responsive-mobile" / "mobile-layout-breakpoints.css").read_text(encoding="utf-8")
        mob_css = (STATIC / "css" / "theme" / "mobile-first-app.css").read_text(encoding="utf-8")
        ss_js = (STATIC / "js" / "views" / "skills-studio-view.js").read_text(encoding="utf-8")
        mob_js = (STATIC / "js" / "components" / "mobile-first-ux.js").read_text(encoding="utf-8")
        pane_html = (STATIC / "partials" / "settings" / "pane-models-voice.html").read_text(encoding="utf-8")

        # 1. No order: 4 / flex: 1 0 100% giant blank space on #smScopeMount
        self.assertNotIn("order: 4 !important;", bp_css)
        self.assertNotIn("flex: 1 0 100% !important;", bp_css)
        self.assertIn("#settingsModalOverlay #smScopeMount", mob_css)
        self.assertIn("order: 0 !important;", mob_css)

        # 2. Mobile settings card-head stacking & scrollable tables
        self.assertIn("#settingsModalOverlay .sm-content .card-head", mob_css)
        self.assertIn("#settingsModalOverlay .sm-content table", mob_css)

        # 3. No hardcoded legacy internal roles in #swapRole
        self.assertNotIn("(บทบาทภายใน)", ss_js)
        self.assertIn("activeRoleList", ss_js)

        # 4. Real selectable model dropdowns populated from catalog + live models
        self.assertIn('id="quickModelSelect"', pane_html)
        self.assertIn('id="swapModelSelect"', pane_html)
        self.assertIn("function onQuickModelSelectChange(", ss_js)
        self.assertIn("populateMobileModelSelect(", mob_js)



    def test_v232_all_mobile_polish_popovers_theme_and_icons(self):
        """v232: Verify anchored (...) popover, stacked mobile tables, borderless voice overlay, slide switches, tappable handle, 1-tap theme, stage back btn, and unified icons."""
        mob_css = (STATIC / "css" / "theme" / "mobile-first-app.css").read_text(encoding="utf-8")
        sw_css = (STATIC / "css" / "theme" / "layout-and-stage" / "theme-surfaces-and-sidebar.css").read_text(encoding="utf-8")
        mob_js = (STATIC / "js" / "components" / "mobile-first-ux.js").read_text(encoding="utf-8")
        dm_js = (STATIC / "js" / "components" / "dialogs-and-menus.js").read_text(encoding="utf-8")
        thm_js = (STATIC / "js" / "views" / "stage-3d-map-view.js").read_text(encoding="utf-8")
        stage_html = (STATIC / "partials" / "tab-chat-stage.html").read_text(encoding="utf-8")
        idx_html = (STATIC / "index.html").read_text(encoding="utf-8")

        # Anchored top-right (...) popover, vertical mobile table cards, borderless voice captions
        self.assertIn("#moreMenuPop.open", mob_css)
        self.assertIn("top: calc(56px + var(--safe-top)) !important;", mob_css)
        self.assertIn("#settingsModalOverlay .sm-content table tr", mob_css)
        self.assertIn("#voiceChatOverlay.voice-chat-overlay", mob_css)
        self.assertIn('id="mobileStageBackBtn"', stage_html)
        self.assertIn('.voice-quick-settings input[type="checkbox"]', sw_css)
        # Tappable handle bar + universal click-outside dismiss + kebab re-click toggle
        self.assertIn("mcsHandleBtn", mob_js)
        self.assertIn("wireUniversalPopoverDismiss", mob_js)
        self.assertIn("pop.dataset.activeSid", dm_js)
        # 1-tap theme toggle
        self.assertIn("const rendered = document.documentElement.getAttribute('data-theme')", thm_js)
        # Cache-busted unified icon links
        self.assertIn("/favicon.svg?v=241", idx_html)
        self.assertIn("/icon-192.png?v=241", idx_html)
        # v238: User chat bubbles must align right (flex-direction: row + flex-end, not row-reverse + flex-end)
        self.assertIn("flex-direction: row !important;\n    justify-content: flex-end !important;", mob_css)
        self.assertIn("margin-left: auto !important;", mob_css)
        # v238: Signature conversational chat UI (atmospheric canvas, gradient user pill, tap-to-reveal actions, centered scroll-down, purple voice/send orb)
        self.assertIn("linear-gradient(135deg, #5b52f6 0%, #7c3aed 100%)", mob_css)
        self.assertIn(".msg-row.user .msg-foot", mob_css)
        self.assertIn("#btnChatScrollDown.chat-scroll-down-btn", mob_css)
        self.assertIn("wireMessageTapActions", mob_js)
        # v238: Restore user avatar/name/time on user bubble & move green online dot onto profile circle bottom-right
        self.assertIn(".msg-row.user .msg-head.msg-head-user .msg-sender-wrap { display: inline-flex !important;", mob_css)
        self.assertIn(".prof-online-dot", sw_css)
        # v238: Settings table code wrap fix + 3D Map mobile touch tap & spacious modern glass cards
        self.assertIn("#settingsModalOverlay .sm-content table td code", mob_css)
        insp_js = (STATIC / "js" / "views" / "stage-3d-inspector-view.js").read_text(encoding="utf-8")
        self.assertIn("handlePrisma3DMapTap", insp_js)
        self.assertIn("opts.onTap", insp_js)





if __name__ == "__main__":
    unittest.main()
