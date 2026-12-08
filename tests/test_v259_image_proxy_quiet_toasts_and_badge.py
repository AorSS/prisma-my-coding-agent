"""Prisma v259 regression tests:
1. Real search_images tool + SSRF-safe /api/proxy/image + anti-hotlink Voice Present image renderer
2. Quiet Native-Style Smart Toast Filter (suppresses routine visual-change chatter, keeps errors/saves/background AI completions)
3. Permanent Android One UI badge fix (OS notifications opt-in by default + zero setAppBadge calls)
"""
from pathlib import Path
import unittest

from src.tools.web_tools import WebTools


ROOT = Path(__file__).resolve().parent.parent


class TestV259ImageProxyQuietToastsAndBadge(unittest.TestCase):
    def test_search_images_registered_and_ssrf_guard(self):
        self.assertTrue(hasattr(WebTools, "search_images"))
        self.assertTrue(hasattr(WebTools, "fetch_proxied_image"))
        self.assertFalse(WebTools._is_safe_public_image_url("http://127.0.0.1:8765/icon.png"))
        self.assertFalse(WebTools._is_safe_public_image_url("http://localhost/secret.png"))
        self.assertFalse(WebTools._is_safe_public_image_url("http://192.168.1.1/a.jpg"))
        self.assertFalse(WebTools._is_safe_public_image_url("http://100.73.71.3:8765/a.jpg"))
        self.assertFalse(WebTools._is_safe_public_image_url("file:///etc/passwd"))
        self.assertTrue(WebTools._is_safe_public_image_url("https://upload.wikimedia.org/wikipedia/commons/a/a9/Example.jpg"))

        reg = (ROOT / "src/tools/registry.py").read_text(encoding="utf-8")
        self.assertIn('name="search_images"', reg)
        vsc = (ROOT / "src/agents/orchestrator_parts/voice_session_credentials.py").read_text(encoding="utf-8")
        self.assertIn('"name": "search_images"', vsc)
        sa = (ROOT / "src/web/routes/static_assets.py").read_text(encoding="utf-8")
        self.assertIn('if path == "/api/proxy/image":', sa)
        vvc = (ROOT / "src/web/static/js/engine/voice-visual-canvas.js").read_text(encoding="utf-8")
        self.assertIn("/api/proxy/image?url=", vvc)
        self.assertIn('referrerpolicy="no-referrer"', vvc)

    def test_quiet_native_toast_filter(self):
        pc = (ROOT / "src/web/static/js/prisma-core.js").read_text(encoding="utf-8")
        self.assertIn("function _isImportantPrismaToast(", pc)
        self.assertIn("routineNoiseRe", pc)
        self.assertIn("พื้นหลัง|เบื้องหลัง|ทำงานเสร็จ", pc)

    def test_android_os_noti_opt_in_and_zero_set_app_badge(self):
        nc = (ROOT / "src/web/static/js/components/notification-center.js").read_text(encoding="utf-8")
        self.assertIn("return localStorage.getItem('prisma_noti_os') === '1';", nc)
        self.assertNotIn("navigator.setAppBadge(", nc)
        self.assertIn("navigator.clearAppBadge()", nc)


if __name__ == "__main__":
    unittest.main()
