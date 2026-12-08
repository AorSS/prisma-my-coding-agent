"""Modular tests for codebase standardization, security, extensibility, build/deploy, and JS/Py modularity."""

from __future__ import annotations

import ast
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class TestStandardsAndModularRoutes(unittest.TestCase):
    """Verify modular backend/frontend frameworks, security, extensibility, and build/deploy standards."""

    def test_server_py_is_lean_and_modular_routes_exist(self) -> None:
        srv_path = ROOT / "src" / "web" / "server.py"
        srv_lines = srv_path.read_text(encoding="utf-8").splitlines()
        self.assertLess(len(srv_lines), 500, "src/web/server.py should stay lean (< 500 lines)")

        for mod_name in (
            "context.py",
            "middleware.py",
            "security.py",
            "framework.py",
            "routes/__init__.py",
            "routes/system.py",
            "routes_get.py",
            "routes_post.py",
            "routes_mutations.py",
        ):
            mod_path = ROOT / "src" / "web" / mod_name
            self.assertTrue(mod_path.exists(), f"Missing modular backend file: {mod_path}")

    def test_backend_micro_framework_router_and_logging(self) -> None:
        from src.logging_config import get_logger, setup_logging
        from src.web.framework import PrismaRouter, error_response, ok_response
        from src.web.routes import build_app_router

        logger = setup_logging()
        self.assertIsNotNone(logger)
        self.assertTrue(get_logger("test").name.startswith("prisma."))

        r = PrismaRouter(prefix="/api")

        @r.get("/items/{item_id}")
        def get_item(req):
            return ok_response({"id": req.params["item_id"]})

        matched = r.match("GET", "/api/items/42")
        self.assertIsNotNone(matched)
        _, params = matched
        self.assertEqual(params["item_id"], "42")
        self.assertEqual(error_response("bad", code="err")["ok"], False)

        app_router = build_app_router()
        self.assertIsNotNone(app_router.match("GET", "/api/health"))
        self.assertIsNotNone(app_router.match("GET", "/api/system/features"))

    def test_security_rate_limiter_path_traversal_and_secret_masking(self) -> None:
        from src.web.security import (
            RateLimiter,
            mask_secret,
            redact_dict_secrets,
            safe_resolve_path,
            sanitize_filename,
            validate_json_size,
        )

        rl = RateLimiter(max_requests=2, window_seconds=60.0)
        self.assertTrue(rl.allow("10.0.0.1")[0])
        self.assertTrue(rl.allow("10.0.0.1")[0])
        allowed, retry = rl.allow("10.0.0.1")
        self.assertFalse(allowed)
        self.assertGreaterEqual(retry, 1)

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            ok_p = safe_resolve_path(base, "sub/file.txt")
            self.assertTrue(str(ok_p).startswith(str(base.resolve())))
            with self.assertRaises(ValueError):
                safe_resolve_path(base, "../../etc/passwd")
            with self.assertRaises(ValueError):
                safe_resolve_path(base, "bad\x00name.txt")

        self.assertEqual(mask_secret("AIzaSy1234567890"), "AI***7890")
        self.assertEqual(redact_dict_secrets({"api_key": "sk-secret1234", "host": "localhost"})["api_key"], "sk***1234")
        self.assertEqual(sanitize_filename("../my file?.png"), "my_file_.png")
        with self.assertRaises(ValueError):
            validate_json_size(50 * 1024 * 1024)

    def test_extensibility_feature_flags_hooks_plugins_and_migrations(self) -> None:
        from src.extensibility import FeatureFlags, HookRegistry, MigrationRunner, PluginManager

        os.environ["PRISMA_FF_VOICE_MODE"] = "0"
        try:
            ff = FeatureFlags()
            self.assertFalse(ff.is_enabled("voice_mode"))
            self.assertTrue(ff.is_enabled("rate_limiting"))
        finally:
            os.environ.pop("PRISMA_FF_VOICE_MODE", None)

        hooks = HookRegistry()
        seen = []
        hooks.register("after_chat", lambda msg: seen.append(msg))
        hooks.emit("after_chat", "ok")
        self.assertEqual(seen, ["ok"])

        with tempfile.TemporaryDirectory() as tmp:
            pdir = Path(tmp) / "plugins"
            pdir.mkdir()
            (pdir / "sample_plugin.py").write_text(
                "def register(hooks, router=None):\n    hooks.register('ping', lambda: 'pong')\n",
                encoding="utf-8",
            )
            pm = PluginManager(pdir)
            loaded = pm.discover_and_load(hooks)
            self.assertEqual(loaded, ["sample_plugin"])
            self.assertEqual(hooks.emit("ping"), ["pong"])

        mr = MigrationRunner()
        applied = []
        mr.register(2, "add_index", lambda: applied.append(2))
        mr.register(1, "init_tbl", lambda: applied.append(1))
        self.assertEqual(mr.run_pending(current_version=0), [1, 2])
        self.assertEqual(applied, [1, 2])

    def test_frontend_layers_core_helpers_engine_components_and_deploy_files(self) -> None:
        for rel in (
            "src/web/static/js/core/prisma-framework.js",
            "src/web/static/js/helpers/prisma-helpers.js",
            "src/web/static/js/engine/stage-3d-engine.js",
            "src/web/static/js/engine/tunnel-autostart-engine.js",
            "src/web/static/js/components/markdown-renderer.js",
            "src/web/static/js/components/voice-visualizer.js",
            "src/web/static/js/components/settings-modal.js",
            "frontend/src/api/prismaApi.js",
            "frontend/src/components/Topbar.jsx",
            "frontend/src/components/Sidebar.jsx",
            "frontend/src/components/ChatPanel.jsx",
            "frontend/src/components/SettingsPanel.jsx",
            "frontend/src/App.jsx",
            "scripts/build_frontend.py",
            "deploy/Makefile",
            "deploy/docker-compose.yml",
            "deploy/.env.example",
        ):
            self.assertTrue((ROOT / rel).exists(), f"Missing modular/deploy file: {rel}")

    def test_repository_governance_and_ci_standards(self) -> None:
        required_files = [
            "LICENSE",
            ".editorconfig",
            "docs/SECURITY.md",
            "requirements/dev.txt",
            "pyproject.toml",
            ".gitignore",
            ".dockerignore",
            "deploy/Dockerfile",
            "CHANGELOG.md",
            "docs/CONTRIBUTING.md",
            "config.example.yaml",
            ".github/workflows/ci.yml",
        ]
        for rel in required_files:
            self.assertTrue((ROOT / rel).exists(), f"Missing standard repo file: {rel}")

        from src.web.server import SERVER_VERSION

        ver_num = SERVER_VERSION.lstrip("v")
        dotted_ver = ".".join(ver_num) if ver_num.isdigit() and len(ver_num) == 3 else ver_num
        pyproj = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn(f'version = "{dotted_ver}"', pyproj)

        ci_yml = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        self.assertIn("scripts/build_frontend.py", ci_yml)

    def test_zero_bare_excepts_and_valid_js_modules(self) -> None:
        for py_file in sorted((ROOT / "src").rglob("*.py")):
            src = py_file.read_text(encoding="utf-8", errors="ignore")
            tree = ast.parse(src, filename=str(py_file))
            for node in ast.walk(tree):
                if isinstance(node, ast.ExceptHandler):
                    self.assertIsNotNone(node.type, f"Bare except found in {py_file}:{node.lineno}")

        if shutil.which("node"):
            for js_file in sorted((ROOT / "src" / "web" / "static" / "js").rglob("*.js")):
                res = subprocess.run(["node", "--check", str(js_file)], capture_output=True, text=True, timeout=15)
                self.assertEqual(res.returncode, 0, f"JS syntax error in {js_file.name}: {res.stderr}")

    def test_updater_protects_user_data_and_includes_standard_root_files(self) -> None:
        from src.updater import PROTECTED_PATHS, UPDATABLE_ROOT_FILES

        for protected in ("config.yaml", "workspace_memory", "profiles", "skills"):
            self.assertIn(protected, PROTECTED_PATHS)
        for root_file in ("LICENSE", ".editorconfig", "pyproject.toml", "README.md", "CHANGELOG.md", "requirements.txt"):
            self.assertIn(root_file, UPDATABLE_ROOT_FILES)

    def test_v201_html_partials_modular_css_and_zero_monolith_js(self) -> None:
        from src.web.template_engine import render_html_template

        static_dir = ROOT / "src" / "web" / "static"
        idx_lines = (static_dir / "index.html").read_text(encoding="utf-8").splitlines()
        self.assertLess(len(idx_lines), 100, "index.html shell should be < 100 lines using @include partials")

        rendered = render_html_template(static_dir / "index.html", base_dir=static_dir)
        self.assertIn("prismaCustomDialogOverlay", rendered)
        self.assertIn("cloudAutoUpdateCard", rendered)
        self.assertNotIn("<!-- @include", rendered)

        partials = list((static_dir / "partials").glob("*.html"))
        self.assertGreaterEqual(len(partials), 9)

        for css_file in (static_dir / "css").rglob("*.css"):
            cnt = len(css_file.read_text(encoding="utf-8").splitlines())
            self.assertLess(cnt, 1000, f"CSS file {css_file.name} should stay modular (< 1000 lines)")

        for js_file in (static_dir / "js").rglob("*.js"):
            cnt = len(js_file.read_text(encoding="utf-8").splitlines())
            self.assertLess(cnt, 1600, f"JS file {js_file.name} should stay modular (< 1600 lines)")

        self.assertTrue((ROOT / "docs/ARCHITECTURE.md").exists())

    def test_v202_modals_dom_before_scripts_and_exact_js_load_order(self) -> None:
        from src.web.template_engine import render_html_template

        static_dir = ROOT / "src" / "web" / "static"
        rendered = render_html_template(static_dir / "index.html", base_dir=static_dir)
        first_script = rendered.index('<script src="/static/js/')
        for dom_id in ("settingsModalOverlay", "prismaVoiceModal", "prismaRoomsModal", "prismaAvatarModal"):
            pos = rendered.index(f'id="{dom_id}"')
            self.assertLess(pos, first_script, f"#{dom_id} must be rendered BEFORE JS scripts load")

        # voice-visualizer must load AFTER stage-3d-map-view & voice-live-engine (monkey-patch order)
        self.assertLess(
            rendered.index("/static/js/engine/voice-live-engine.js"),
            rendered.index("/static/js/components/voice-visualizer.js"),
        )
        self.assertLess(
            rendered.index("/static/js/prisma-core.js"),
            rendered.index("/static/js/components/markdown-renderer.js"),
        )
