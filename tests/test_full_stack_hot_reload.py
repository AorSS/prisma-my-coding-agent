"""Regression tests for Full-Stack Live Hot-Reload (recursive UI, per-profile skills, Python syntax-safe auto-restart, and hash cache-busting)."""

from __future__ import annotations

import os
from pathlib import Path
import tempfile
import time
import unittest

from src.hot_reload import HotReloadWatcher
from src.web.routes.static_assets import optimize_live_html


ROOT = Path(__file__).resolve().parent.parent


class TestFullStackHotReload(unittest.TestCase):
    def test_recursive_ui_private_skills_and_syntax_safe_python_watcher(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            cfg = base / "config.yaml"
            cfg.write_text("web:\n  port: 8765\n", encoding="utf-8")

            profiles = base / "profiles"
            (profiles / "prisma" / "skills" / "custom_skill").mkdir(parents=True)
            priv_skill = profiles / "prisma" / "skills" / "custom_skill" / "SKILL.md"
            priv_skill.write_text("# v1\n", encoding="utf-8")

            skills = base / "skills"
            skills.mkdir(parents=True)

            static_dir = base / "static"
            (static_dir / "js" / "views").mkdir(parents=True)
            (static_dir / "css").mkdir(parents=True)
            (static_dir / "partials").mkdir(parents=True)
            js_file = static_dir / "js" / "views" / "demo.js"
            js_file.write_text("const a = 1;\n", encoding="utf-8")

            py_dir = base / "src"
            py_dir.mkdir(parents=True)
            py_file = py_dir / "sample_mod.py"
            py_file.write_text("X = 1\n", encoding="utf-8")

            py_events: list[list[str]] = []
            watcher = HotReloadWatcher(
                config_path=cfg,
                profiles_dir=profiles,
                skills_dir=skills,
                static_dir=static_dir,
                python_dirs=[py_dir],
                on_python_change=lambda files: py_events.append(files),
            )

            # 1. Nested JS file change triggers 'ui'
            time.sleep(0.02)
            js_file.write_text("const a = 2;\n// updated\n", encoding="utf-8")
            self.assertIn("ui", watcher.check_once())

            # 2. Per-profile private skill change triggers 'skills'
            time.sleep(0.02)
            priv_skill.write_text("# v2 updated private skill\n", encoding="utf-8")
            self.assertIn("skills", watcher.check_once())

            # 3. Invalid Python syntax must NOT trigger reload (syntax-safety gate)
            time.sleep(0.02)
            py_file.write_text("def broken(:\n", encoding="utf-8")
            self.assertNotIn("python", watcher.check_once())
            self.assertEqual(py_events, [])

            # 4. Valid Python edit triggers 'python' with exact file path
            time.sleep(0.02)
            py_file.write_text("X = 42\n", encoding="utf-8")
            self.assertIn("python", watcher.check_once())
            self.assertEqual(len(py_events), 1)
            self.assertIn(str(py_file.resolve()), py_events[0])

    def test_hash_based_bundle_cache_busting_and_frontend_backend_restart_handler(self) -> None:
        sample_html = (
            '<link rel="stylesheet" href="/static/css/prisma-base.css" />'
            '<link rel="stylesheet" href="/static/css/prisma-theme.css" />'
            '<script src="/static/js/a.js"></script>'
            '<script src="/static/js/b.js"></script>'
            '<script src="/static/js/c.js"></script>'
            '<script src="/static/js/d.js"></script>'
            '<script src="/static/js/e.js"></script>'
        )
        out = optimize_live_html(sample_html, "v1.0.0-alpha", css_hash="abc1234567", js_hash="def9876543")
        self.assertIn('/static/bundle/prisma-app.css?v=v1.0.0-alpha-abc1234567', out)
        self.assertIn('/static/bundle/prisma-app.js?v=v1.0.0-alpha-def9876543', out)

        js_view = (ROOT / "src/web/static/js/views/chat-execution-view.js").read_text(encoding="utf-8")
        self.assertIn("ex.reload_event === 'backend_restarting'", js_view)
        self.assertIn("fetch('/api/health', { cache: 'no-store' })", js_view)

        ctx_src = (ROOT / "src/web/context.py").read_text(encoding="utf-8")
        self.assertIn("on_python_change=self.hot_reload_python_backend", ctx_src)


if __name__ == "__main__":
    unittest.main()
