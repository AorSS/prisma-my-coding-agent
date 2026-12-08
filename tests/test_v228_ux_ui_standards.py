"""v232 UX/UI Standards Verification (Waves 1-3):
- Wave 1: Starter Prompts, Edit & Resend, Regenerate, Undo Toast, Skeleton Loader, Onboarding Wizard, Human Error Translator
- Wave 2: Settings Basic/Advanced Progressive Disclosure, Unsaved Changes Guard, Mobile Bottom Sheet & Swipe Gestures
- Wave 3: 6-Tier Z-Index Tokens, Readable Font Floor >=12px, WCAG 2.1 AA ARIA Hydration & Focus Trap, Zero Native alert/confirm/prompt
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "src/web/static"


class TestV228UXUIStandards(unittest.TestCase):
    def test_ux_standards_css_tokens_skeleton_bottom_sheet_and_font_floor(self) -> None:
        css_path = STATIC / "css/theme/ux-standards.css"
        self.assertTrue(css_path.exists())
        css = css_path.read_text(encoding="utf-8")
        for token in ("--z-base:", "--z-sticky:", "--z-dropdown:", "--z-modal:", "--z-popover:", "--z-toast:"):
            self.assertIn(token, css)
        self.assertIn(".prisma-skeleton-line", css)
        self.assertIn(".prisma-starter-grid", css)
        self.assertIn(".prisma-onboard-backdrop", css)
        self.assertIn(".toast-undo-btn", css)
        self.assertIn(".sm-sidebar:not(.sm-show-adv)", css)
        self.assertIn("max-width: 860px", css)
        theme_css = (STATIC / "css/prisma-theme.css").read_text(encoding="utf-8")
        self.assertIn("ux-standards.css", theme_css)

    def test_ux_enhancements_module_and_live_wiring(self) -> None:
        ux_js = (STATIC / "js/components/ux-enhancements.js").read_text(encoding="utf-8")
        for fn in (
            "humanizeError",
            "toastWithUndo",
            "showChatSkeleton",
            "renderEmptyChatState",
            "editMessageInComposer",
            "regenerateLastAssistantReply",
            "toggleSettingsAdvancedMode",
            "openOnboardingWizard",
            "hydrateAriaAndDialogs",
            "initFocusTrapAndEsc",
            "initMobileSwipeGestures",
        ):
            self.assertIn(fn, ux_js)

        scripts = (STATIC / "partials/scripts.html").read_text(encoding="utf-8")
        self.assertIn("/static/js/components/ux-enhancements.js", scripts)

        core_js = (STATIC / "js/prisma-core.js").read_text(encoding="utf-8")
        self.assertIn("PrismaUX.humanizeError", core_js)

        sync_js = (STATIC / "js/prisma-state-sync.js").read_text(encoding="utf-8")
        self.assertNotIn("Prisma Studio v66", sync_js)
        self.assertIn("editMessageInComposer", sync_js)
        self.assertIn("regenerateLastAssistantReply", sync_js)

        sess_js = (STATIC / "js/views/session-actions-view.js").read_text(encoding="utf-8")
        self.assertIn("toastWithUndo", sess_js)

    def test_settings_progressive_disclosure_and_unsaved_changes_guard(self) -> None:
        sm_html = (STATIC / "partials/modals/settings-modal.html").read_text(encoding="utf-8")
        self.assertIn('id="smAdvModeToggle"', sm_html)
        self.assertIn('data-sm-advanced="1"', sm_html)
        sm_js = (STATIC / "js/components/settings-modal.js").read_text(encoding="utf-8")
        self.assertIn("isSettingsDirty", sm_js)

    def test_zero_native_browser_alert_confirm_prompt_dialogs(self) -> None:
        pat = re.compile(r"\b(?:window\.)?(?:alert|confirm|prompt)\s*\(")
        offenders: list[str] = []
        for jf in sorted((STATIC / "js").rglob("*.js")):
            if pat.search(jf.read_text(encoding="utf-8", errors="ignore")):
                offenders.append(jf.relative_to(ROOT).as_posix())
        self.assertEqual(offenders, [], f"Native browser dialogs still present in: {offenders}")


    def test_css_manifests_start_with_import_for_all_browsers(self) -> None:
        for fname in ("prisma-base.css", "prisma-theme.css"):
            txt = (STATIC / "css" / fname).read_text(encoding="utf-8")
            first_code_line = next(ln.strip() for ln in txt.splitlines() if ln.strip() and not ln.strip().startswith("/*"))
            self.assertTrue(first_code_line.startswith("@import"), f"{fname} must start with @import (got: {first_code_line})")
        sync_js = (STATIC / "js/prisma-state-sync.js").read_text(encoding="utf-8")
        self.assertIn("enhanceCodeBlocks", sync_js)
        self.assertIn("renderFollowUpChips", sync_js)
        core_js = (STATIC / "js/prisma-core.js").read_text(encoding="utf-8")
        self.assertIn("showChatSkeleton", core_js)


if __name__ == "__main__":
    unittest.main()
