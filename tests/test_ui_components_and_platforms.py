from pathlib import Path
import unittest

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class TestUIComponentsAndPlatforms(unittest.TestCase):
    def test_runtime_ui_component_library_and_live_wiring(self) -> None:
        from src.web.template_engine import render_html_template

        ui_dir = PROJECT_ROOT / "src/web/static/js/components/ui"
        expected_js = [
            "ui-avatar.js",
            "ui-badge.js",
            "ui-card.js",
            "ui-language-switcher.js",
            "ui-backup-panel.js",
            "ui-select.js",
            "ui-tooltip.js",
        ]
        for fname in expected_js:
            self.assertTrue((ui_dir / fname).is_file(), f"Missing runtime UI component: {fname}")

        modals_dir = PROJECT_ROOT / "src/web/static/partials/modals"
        for mfile in ["cmd-palette.html", "voice-stage.html", "rooms-and-avatar.html", "settings-modal.html"]:
            self.assertTrue((modals_dir / mfile).is_file(), f"Missing modal partial: {mfile}")

        html = render_html_template(PROJECT_ROOT / "src/web/static/index.html")
        idx_i18n = html.index("/static/js/core/prisma-i18n.js")
        idx_core = html.index("/static/js/prisma-core.js")
        for fname in expected_js:
            idx_ui = html.index(f"/static/js/components/ui/{fname}")
            self.assertGreater(idx_ui, idx_i18n)
            self.assertLess(idx_ui, idx_core)

        self.assertIn('id="prismaI18nBackupCard"', html)
        self.assertIn('id="prismaLocaleMount"', html)
        self.assertIn('id="prismaBackupList"', html)
        self.assertIn('id="settingsModalOverlay"', html)
        self.assertIn('id="prismaVoiceModal"', html)

    def test_react_ts_ui_component_library_and_wiring(self) -> None:
        ui_dir = PROJECT_ROOT / "frontend/src/components/ui"
        expected_tsx = [
            "Button.tsx",
            "Card.tsx",
            "Badge.tsx",
            "Avatar.tsx",
            "Modal.tsx",
            "EmptyState.tsx",
            "LanguageSwitcher.tsx",
            "BackupManagerPanel.tsx",
            "index.ts",
        ]
        for fname in expected_tsx:
            self.assertTrue((ui_dir / fname).is_file(), f"Missing React UI component: {fname}")
        barrel = (ui_dir / "index.ts").read_text(encoding="utf-8")
        for comp in ["Button", "Card", "Badge", "Avatar", "Modal", "EmptyState", "LanguageSwitcher", "BackupManagerPanel"]:
            self.assertIn(comp, barrel)

        settings_jsx = (PROJECT_ROOT / "frontend/src/components/SettingsPanel.jsx").read_text(encoding="utf-8")
        self.assertIn("LanguageSwitcher", settings_jsx)
        self.assertIn("BackupManagerPanel", settings_jsx)
        self.assertTrue((PROJECT_ROOT / "frontend/src/components/VoicePanel.tsx").is_file())

    def test_flutter_widgets_services_and_desktop_wrapper(self) -> None:
        flutter_files = [
            "mobile_flutter/lib/widgets/prisma_avatar.dart",
            "mobile_flutter/lib/widgets/prisma_badge.dart",
            "mobile_flutter/lib/widgets/prisma_card.dart",
            "mobile_flutter/lib/widgets/language_switcher.dart",
            "mobile_flutter/lib/widgets/backup_panel.dart",
            "mobile_flutter/lib/services/i18n_service.dart",
            "mobile_flutter/lib/services/sync_service.dart",
        ]
        for rel in flutter_files:
            self.assertTrue((PROJECT_ROOT / rel).is_file(), f"Missing Flutter file: {rel}")

        flutter_settings = (PROJECT_ROOT / "mobile_flutter/lib/screens/settings_screen.dart").read_text(encoding="utf-8")
        for sym in ["PrismaI18nService", "PrismaSyncService", "PrismaLanguageSwitcher", "PrismaBackupPanel", "PrismaCard", "PrismaBadge", "PrismaAvatar"]:
            self.assertIn(sym, flutter_settings)

        desktop_main = (PROJECT_ROOT / "desktop/main.js").read_text(encoding="utf-8")
        self.assertIn("contextIsolation: true", desktop_main)
        self.assertIn("sandbox: true", desktop_main)
        self.assertIn("startLocalBackend", desktop_main)
        self.assertIn("createSystemTray", desktop_main)
        desktop_pkg = (PROJECT_ROOT / "desktop/package.json").read_text(encoding="utf-8")
        self.assertIn("electron-builder", desktop_pkg)
        self.assertTrue((PROJECT_ROOT / "desktop/preload.js").is_file())

    def test_modular_channel_adapters_and_sre_ops_routes(self) -> None:
        import base64
        import hashlib
        import hmac
        from types import SimpleNamespace

        from src.channels.adapters import (
            build_facebook_reply_payload,
            build_line_reply_payload,
            format_telegram_html,
            parse_telegram_command,
            verify_facebook_webhook,
            verify_line_signature,
        )
        from src.web.framework import Request
        from src.web.routes import ops

        self.assertEqual(parse_telegram_command("/status@MyBot now"), ("/status", "now"))
        self.assertIn("&lt;b&gt;", format_telegram_html("<b>hi</b>"))

        body = b'{"events":[]}'
        secret = "line-secret-123"
        sig = base64.b64encode(hmac.new(secret.encode(), body, hashlib.sha256).digest()).decode()
        self.assertTrue(verify_line_signature(body, sig, secret))
        self.assertFalse(verify_line_signature(body, "bad-sig", secret))
        self.assertEqual(build_line_reply_payload("tok", "hello")["replyToken"], "tok")

        ok, challenge = verify_facebook_webhook("subscribe", "my-tok", "12345", "my-tok")
        self.assertTrue(ok)
        self.assertEqual(challenge, "12345")
        self.assertEqual(build_facebook_reply_payload("u1", "hi")["recipient"]["id"], "u1")

        fake_ctx = SimpleNamespace(orchestrator=SimpleNamespace(active_profile="prisma"))
        fake_handler = SimpleNamespace(
            _read_json=lambda: {"text": "Contact test@example.com with key sk-1234567890abcdef1234567890"}
        )
        req = Request(
            method="GET",
            path="/api/ops/sre-status",
            query={},
            handler=fake_handler,
            ctx=fake_ctx,
            server_version="v207",
            project_root=PROJECT_ROOT,
        )
        sre = ops.get_sre_status(req)
        self.assertTrue(sre["ok"])
        self.assertEqual(sre["circuit_breaker"]["state"], "closed")

        scrub_req = Request(
            method="POST",
            path="/api/ops/pii-scrub",
            query={},
            handler=fake_handler,
            ctx=fake_ctx,
            server_version="v207",
            project_root=PROJECT_ROOT,
        )
        scrubbed = ops.scrub_text_endpoint(scrub_req)
        self.assertTrue(scrubbed["ok"])
        self.assertGreaterEqual(scrubbed["redacted_count"], 1)
        self.assertNotIn("sk-1234567890", scrubbed["scrubbed_text"])
        self.assertIn("REDACTED", scrubbed["scrubbed_text"])

    def test_project_index_and_graceful_shutdown_wired(self) -> None:
        from src.updater import UPDATABLE_ROOT_FILES

        self.assertTrue((PROJECT_ROOT / "docs/PROJECT_INDEX.md").is_file())
        self.assertIn("docs", __import__("src.updater", fromlist=["UPDATABLE_DIRS"]).UPDATABLE_DIRS)

        server_py = (PROJECT_ROOT / "src/web/server.py").read_text(encoding="utf-8")
        self.assertIn("GracefulShutdownManager", server_py)
        self.assertIn("install_signal_handlers", server_py)


if __name__ == "__main__":
    unittest.main()
