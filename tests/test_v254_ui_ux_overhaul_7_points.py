"""Tests for Prisma v254: 7-Point UI/UX Overhaul (Badge Clear, Transparent Composer + Wallpaper, Compact Avatar Pill, Update % Bar, 3D No Auto-Play + Glass HUD, Modern Voice Present)."""

from __future__ import annotations

from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parent.parent


class TestV254UiUxOverhaul7Points(unittest.TestCase):
    def test_1_pwa_app_badge_auto_clear(self) -> None:
        nc = (ROOT / "src/web/static/js/components/notification-center.js").read_text(encoding="utf-8")
        self.assertIn("function _syncPrismaAppBadge(unreadCount)", nc)
        self.assertIn("navigator.clearAppBadge", nc)
        self.assertIn("reg.getNotifications()", nc)

    def test_2_transparent_composer_and_per_profile_wallpaper(self) -> None:
        mob = (ROOT / "src/web/static/css/theme/v254-ui-polish.css").read_text(encoding="utf-8")
        tb = (ROOT / "src/web/static/partials/topbar.html").read_text(encoding="utf-8")
        dd = (ROOT / "src/web/static/partials/drawer-and-dialogs.html").read_text(encoding="utf-8")
        vtop = (ROOT / "src/web/static/js/views/voice-settings-and-topbar-view.js").read_text(encoding="utf-8")
        self.assertIn("background: transparent !important;", mob)
        self.assertIn("openChatWallpaperModal()", tb)
        self.assertIn('id="chatWallpaperModal"', dd)
        self.assertIn("function applyProfileChatWallpaper(profileId)", vtop)
        self.assertIn("function generateAiChatWallpaper()", vtop)

    def test_3_compact_avatar_only_topbar_pill(self) -> None:
        mob = (ROOT / "src/web/static/css/theme/v254-ui-polish.css").read_text(encoding="utf-8")
        self.assertIn(".top-prof-dd-btn .prof-name-lbl", mob)
        self.assertIn("display: none !important;", mob)

    def test_4_safe_info_btn_and_real_update_progress_bar(self) -> None:
        mob = (ROOT / "src/web/static/css/theme/v254-ui-polish.css").read_text(encoding="utf-8")
        sm = (ROOT / "src/web/static/partials/modals/settings-modal.html").read_text(encoding="utf-8")
        ops = (ROOT / "src/web/static/partials/settings/pane-ops-updates.html").read_text(encoding="utf-8")
        cu = (ROOT / "src/web/static/js/views/cloud-update-view.js").read_text(encoding="utf-8")
        self.assertIn(".prisma-info-btn {", mob)
        self.assertIn('id="cloudUpdateProgressWrap"', sm)
        self.assertIn('id="smartUpdateProgressWrap"', ops)
        self.assertIn("function _setUpdateProgressUI(", cu)

    def test_5_and_6_3d_studio_no_autoplay_vector_icons_and_floating_glass_hud(self) -> None:
        s3d = (ROOT / "src/web/static/js/prisma-3d-studio.js").read_text(encoding="utf-8")
        self.assertIn("var isPlaying = false;", s3d)
        self.assertNotIn("var isPlaying = true;", s3d)
        self.assertNotIn("⏸ หยุด", s3d)
        self.assertNotIn("▶ เล่น", s3d)
        self.assertIn("backdrop-filter:blur(14px)", s3d)

    def test_7_modern_glassmorphic_voice_present_stage(self) -> None:
        mob = (ROOT / "src/web/static/css/theme/v254-ui-polish.css").read_text(encoding="utf-8")
        vvc = (ROOT / "src/web/static/js/engine/voice-visual-canvas.js").read_text(encoding="utf-8")
        self.assertIn("#voiceVisualPanel.voice-visual-panel", mob)
        self.assertIn("backdrop-filter: blur(22px) saturate(1.35) !important;", mob)
        self.assertIn("vp-empty-stage", vvc)
        self.assertIn("voicePresentQuickAsk", vvc)


    def test_v255_floating_composer_wallpaper_modal_and_3d_parts_clearance(self) -> None:
        css = (ROOT / "src/web/static/css/theme/v254-ui-polish.css").read_text(encoding="utf-8")
        dd = (ROOT / "src/web/static/partials/drawer-and-dialogs.html").read_text(encoding="utf-8")
        s3d = (ROOT / "src/web/static/js/prisma-3d-studio.js").read_text(encoding="utf-8")
        self.assertIn("#tab-chat .composer-wrap {", css)
        self.assertIn("position: absolute !important;", css)
        self.assertIn("#chatWallpaperModal .wp-modal-card {", css)
        self.assertIn('class="wp-modal-card"', dd)
        self.assertIn("top:54px!important;bottom:60px!important", s3d)


    def test_v256_real_chat_wallpaper_save_btn_3d_turntable_and_zero_window_present(self) -> None:
        vtop = (ROOT / "src/web/static/js/views/voice-settings-and-topbar-view.js").read_text(encoding="utf-8")
        dd = (ROOT / "src/web/static/partials/drawer-and-dialogs.html").read_text(encoding="utf-8")
        s3d = (ROOT / "src/web/static/js/prisma-3d-studio.js").read_text(encoding="utf-8")
        css = (ROOT / "src/web/static/css/theme/v254-ui-polish.css").read_text(encoding="utf-8")
        self.assertIn("document.getElementById('chatDropArea')", vtop)
        self.assertIn("function confirmSaveChatWallpaper()", vtop)
        self.assertIn("confirmSaveChatWallpaper()", dd)
        self.assertIn("var _hasMeshAnim =", s3d)
        self.assertIn("var _angle = (t / duration) * Math.PI * 2;", s3d)
        self.assertIn("#tab-chat.has-custom-wallpaper #chatDropArea", css)
        self.assertIn("ZERO-WINDOW SEAMLESS VOICE PRESENT STAGE", css)


if __name__ == "__main__":
    unittest.main()
