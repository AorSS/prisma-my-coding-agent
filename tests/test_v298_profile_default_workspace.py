"""Tests for Prisma v298: Per-Profile Default Working Directory (workspace_memory/agents/<id>/workspace/)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.agents.orchestrator import Orchestrator
from src.config_loader import load_config
from src.tools.fs_tools import FileSystemTools

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class TestV298ProfileDefaultWorkspace(unittest.TestCase):
    def test_create_and_list_profile_provisions_isolated_workspace_folder(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            prof_dir = ws / "profiles"
            prof_dir.mkdir()
            (prof_dir / "prisma.md").write_text("# Default Prisma\n", encoding="utf-8")
            cfg = load_config(PROJECT_ROOT / "config.yaml")
            orch = Orchestrator(
                config=cfg,
                workspace_root=ws,
                profiles_dir=prof_dir,
                skills_dir=PROJECT_ROOT / "skills",
            )

            created = orch.create_profile("web_builder", "# Web Builder Agent\nBuilds web apps.")
            self.assertEqual(created["name"], "web_builder")
            self.assertEqual(created["workspace_dir"], "agents/web_builder/workspace")
            ws_path = Path(created["workspace_path"])
            self.assertTrue(ws_path.is_dir())
            self.assertTrue((ws / "workspace_memory" / "agents" / "web_builder" / "workspace").is_dir())

            # list_profiles exposes workspace_dir & workspace_path for all profiles
            listed = {p["name"]: p for p in orch.list_profiles()}
            self.assertIn("web_builder", listed)
            self.assertEqual(listed["web_builder"]["workspace_dir"], "agents/web_builder/workspace")
            self.assertTrue((ws / "workspace_memory" / "agents" / "prisma" / "workspace").is_dir())

            # System prompt informs the active profile of its default workspace
            orch.switch_profile("web_builder")
            prompt = orch.memory.load_system_prompt()
            self.assertIn("DEFAULT PROFILE WORKSPACE", prompt)
            self.assertIn("agents/web_builder/workspace", prompt)

    def test_fs_tools_routes_new_files_into_profile_workspace_inside_prisma_root(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            app_root = Path(tmp)
            # Simulate running inside Prisma's own root directory
            (app_root / "run.py").write_text("# prisma runner\n", encoding="utf-8")
            (app_root / "src").mkdir()
            (app_root / "src" / "existing.py").write_text("X = 1\n", encoding="utf-8")
            prof_ws = app_root / "workspace_memory" / "agents" / "coder" / "workspace"
            prof_ws.mkdir(parents=True)

            fs = FileSystemTools(
                app_root,
                get_default_create_dir_fn=lambda: prof_ws,
            )

            # 1. Bare new files route cleanly into workspace_memory/agents/coder/workspace/
            res_html = fs.create_file("domino.html", "<h1>Domino</h1>\n")
            self.assertTrue(res_html.startswith("OK:"))
            self.assertIn("workspace_memory/agents/coder/workspace/domino.html", res_html)
            self.assertFalse((app_root / "domino.html").exists())
            self.assertTrue((prof_ws / "domino.html").is_file())

            # 2. Nested new project folder also routes cleanly into profile workspace
            res_sub = fs.create_file("my_game/app.js", "console.log('hi');\n")
            self.assertTrue(res_sub.startswith("OK:"))
            self.assertTrue((prof_ws / "my_game" / "app.js").is_file())
            self.assertFalse((app_root / "my_game").exists())

            # 3. Subsequent read_file_range and patch_file find the routed file seamlessly by bare name
            read_out = fs.read_file_range("domino.html")
            self.assertIn("Domino", read_out)
            patch_out = fs.patch_file("domino.html", "<h1>Domino</h1>", "<h1>Domino v2</h1>")
            self.assertTrue(patch_out.startswith("OK:"))
            self.assertIn("Domino v2", (prof_ws / "domino.html").read_text(encoding="utf-8"))

            # 4. Explicit existing codebase directory (src/) still targets the real codebase
            res_src = fs.create_file("src/new_module.py", "Y = 2\n")
            self.assertTrue(res_src.startswith("OK:"))
            self.assertTrue((app_root / "src" / "new_module.py").is_file())
            self.assertFalse((prof_ws / "src" / "new_module.py").exists())

    def test_thread_local_profile_context_isolates_parallel_file_creation(self) -> None:
        from src.tools.memory_tools import set_memory_tool_context

        with tempfile.TemporaryDirectory() as tmp:
            app_root = Path(tmp)
            (app_root / "run.py").write_text("# prisma\n", encoding="utf-8")
            (app_root / "src").mkdir()
            prof_dir = app_root / "profiles"
            prof_dir.mkdir()
            (prof_dir / "prisma.md").write_text("# Prisma\n", encoding="utf-8")
            (prof_dir / "coder.md").write_text("# Coder\n", encoding="utf-8")
            cfg = load_config(PROJECT_ROOT / "config.yaml")
            orch = Orchestrator(
                config=cfg,
                workspace_root=app_root,
                profiles_dir=prof_dir,
                skills_dir=PROJECT_ROOT / "skills",
            )
            orch.switch_profile("prisma")
            self.assertEqual(orch.active_profile, "prisma")
            set_memory_tool_context("sess_tg_1", "coder")
            try:
                out = orch.fs_tools.create_file("bot_demo.py", "print('coder')\n")
                self.assertTrue(out.startswith("OK:"))
                self.assertIn("workspace_memory/agents/coder/workspace/bot_demo.py", out)
                self.assertTrue((app_root / "workspace_memory" / "agents" / "coder" / "workspace" / "bot_demo.py").is_file())
                self.assertFalse((app_root / "workspace_memory" / "agents" / "prisma" / "workspace" / "bot_demo.py").exists())
            finally:
                set_memory_tool_context("", "")
