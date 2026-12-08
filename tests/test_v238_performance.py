"""Tests for Prisma v238 Full-Stack Performance Overhaul (Bundling, Gzip, ETag/304, Lite State & Idle CPU)."""

from __future__ import annotations

import gzip
import json
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

from src.web.routes.static_assets import get_css_bundle, get_js_bundle, optimize_live_html
from src.web.server import SERVER_VERSION, STATIC_DIR, create_server


class TestV238Performance(unittest.TestCase):
    def test_css_and_js_bundles_flatten_and_compress(self) -> None:
        raw_css, gz_css, etag_css = get_css_bundle(STATIC_DIR)
        raw_js, gz_js, etag_js = get_js_bundle(STATIC_DIR)
        self.assertGreater(len(raw_css), 50_000)
        self.assertGreater(len(raw_js), 200_000)
        # Gzip should achieve >= 65% compression ratio
        self.assertLess(len(gz_css), len(raw_css) * 0.35)
        self.assertLess(len(gz_js), len(raw_js) * 0.35)
        self.assertNotIn(b"@import url(", raw_css)
        self.assertTrue(etag_css.startswith('"') and etag_js.startswith('"'))

    def test_live_html_uses_bundles_and_strips_tailwind_jit(self) -> None:
        from src.web.template_engine import render_html_template
        rendered = render_html_template(STATIC_DIR / "index.html", base_dir=STATIC_DIR)
        opt = optimize_live_html(rendered, SERVER_VERSION)
        self.assertIn(f"/static/bundle/prisma-app.css?v={SERVER_VERSION}", opt)
        self.assertIn(f"/static/bundle/prisma-app.js?v={SERVER_VERSION}", opt)
        self.assertNotIn("cdn.tailwindcss.com", opt)
        self.assertIn("ensurePrismaRichLibs", opt)

    def test_live_http_gzip_etag_304_and_lite_state(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            cfg = Path(td) / "config.yaml"
            cfg.write_text("default_provider: local_proxy\nproviders:\n  local_proxy:\n    type: openai_compatible\n    base_url: http://127.0.0.1:9999/v1\n    api_key: dummy\n", encoding="utf-8")
            server, ctx = create_server(td, cfg, host="127.0.0.1", port=0)
            port = server.server_address[1]
            th = threading.Thread(target=server.serve_forever, daemon=True)
            th.start()
            try:
                req = urllib.request.Request(
                    f"http://127.0.0.1:{port}/static/bundle/prisma-app.css?v={SERVER_VERSION}",
                    headers={"Accept-Encoding": "gzip"},
                )
                with urllib.request.urlopen(req, timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertEqual(resp.headers.get("Content-Encoding"), "gzip")
                    self.assertIn("immutable", resp.headers.get("Cache-Control", ""))
                    etag = resp.headers.get("ETag")
                    self.assertTrue(etag)
                    decompressed = gzip.decompress(resp.read())
                    self.assertGreater(len(decompressed), 50_000)

                # Verify 304 Not Modified on matching ETag
                req304 = urllib.request.Request(
                    f"http://127.0.0.1:{port}/static/bundle/prisma-app.css?v={SERVER_VERSION}",
                    headers={"If-None-Match": etag},
                )
                with self.assertRaises(urllib.error.HTTPError) as cm:
                    urllib.request.urlopen(req304, timeout=5)
                self.assertEqual(cm.exception.code, 304)

                # Verify /api/state?lite=1 returns lean JSON + Gzip
                req_st = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/state?lite=1",
                    headers={"Accept-Encoding": "gzip"},
                )
                with urllib.request.urlopen(req_st, timeout=5) as resp:
                    raw_b = resp.read()
                    if resp.headers.get("Content-Encoding") == "gzip":
                        raw_b = gzip.decompress(raw_b)
                    data = json.loads(raw_b.decode("utf-8"))
                    self.assertEqual(data["server_version"], SERVER_VERSION)
                    self.assertEqual(data["translators"], [])
                    self.assertEqual(data["checkpoints"], [])
            finally:
                server.shutdown()
                ctx.shutdown()
                server.server_close()


if __name__ == "__main__":
    unittest.main()
