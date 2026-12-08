"""Tests for Prisma v241: Voice Settings Save Fix + Android OS Deep Settings Search + Google-Style Ranked & Highlighted Chat Search."""

from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class TestV241SettingsVoiceAndSearch(unittest.TestCase):
    def test_mobile_sticky_save_targets_edited_card_and_syncs_voice_select(self) -> None:
        mob_js = (ROOT / "src/web/static/js/components/mobile-first-ux.js").read_text(encoding="utf-8")
        voice_js = (ROOT / "src/web/static/js/views/voice-settings-and-topbar-view.js").read_text(encoding="utf-8")

        self.assertIn("_lastEditedEl", mob_js)
        self.assertIn("lastEl.closest('.card, details.st-acc')", mob_js)
        self.assertIn("syncPrismaSelect(el)", voice_js)
        self.assertIn("syncPrismaSelect(modeEl)", voice_js)
        self.assertIn("markSettingsDirty(false)", voice_js)

    def test_android_os_deep_settings_search_and_focus_mode(self) -> None:
        search_js = (ROOT / "src/web/static/js/helpers/fuzzy-search-polish.js").read_text(encoding="utf-8")
        css = (ROOT / "src/web/static/css/theme/ux-standards.css").read_text(encoding="utf-8")

        self.assertIn("function prismaHighlightMatch(", search_js)
        self.assertIn("function jumpToSettingsMatchIdx(", search_js)
        self.assertIn("function clearSettingsSearchFocus(", search_js)
        self.assertIn("_filterSettingsSidebarByQuery", search_js)
        self.assertIn("it.detailsEl.open = true", search_js)
        self.assertIn("sm-search-dimmed", search_js)
        self.assertIn("prisma-search-spotlight", search_js)
        self.assertIn("mark.prisma-hl", css)
        self.assertIn(".sm-search-focus-bar", css)
        self.assertIn(".prisma-search-spotlight", css)

    def test_sidebar_chat_search_title_weighted_and_highlighted(self) -> None:
        sync_js = (ROOT / "src/web/static/js/prisma-state-sync.js").read_text(encoding="utf-8")
        core_js = (ROOT / "src/web/static/js/prisma-core.js").read_text(encoding="utf-8")

        self.assertIn("titleSc * 1.45", sync_js)
        self.assertIn("renderSessionsList(scored, lastStateCache ? lastStateCache.session_id : '', q)", sync_js)
        self.assertIn("function renderSessionsList(sessions, activeId, highlightQuery)", core_js)
        self.assertIn("prismaHighlightMatch(s.title, highlightQuery)", core_js)


if __name__ == "__main__":
    unittest.main()
