"""Tests for Prisma v296: Manifest-Based Safe Sync & Migration Smart Updater."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
import zipfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class TestV296ManifestSyncUpdater(unittest.TestCase):
    def test_legacy_pre_v296_root_migration_and_code_dir_sync_with_backup(self) -> None:
        from src.updater import MANIFEST_REL_PATH, apply_safe_update

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "installed_app"
            (target / "src" / "legacy_pkg").mkdir(parents=True)
            (target / "src" / "app.py").write_text("V = 294\n", encoding="utf-8")
            (target / "src" / "legacy_pkg" / "old_helper.py").write_text("OLD = True\n", encoding="utf-8")
            (target / "run.py").write_text("# old run\n", encoding="utf-8")

            # Pre-v296 legacy system files sitting in root
            (target / "MASTER_BLUEPRINT.md").write_text("# Old root blueprint\n", encoding="utf-8")
            (target / "Dockerfile").write_text("FROM python:3.11\n", encoding="utf-8")
            (target / "start_tui.sh").write_text("#!/bin/bash\n", encoding="utf-8")
            (target / "requirements-webrtc.txt").write_text("aiortc\n", encoding="utf-8")

            # Protected user data + custom root scripts (MUST NEVER BE TOUCHED)
            (target / "config.yaml").write_text("secret: KEEP_100\n", encoding="utf-8")
            (target / ".env").write_text("API_KEY=SECRET\n", encoding="utf-8")
            (target / "my_custom_ngrok.sh").write_text("#!/bin/bash\nngrok http 8765\n", encoding="utf-8")
            (target / "my_personal_notes.txt").write_text("do not delete me\n", encoding="utf-8")
            (target / "profiles").mkdir()
            (target / "profiles" / "my_bot.md").write_text("# User Profile\n", encoding="utf-8")
            (target / "skills").mkdir()
            (target / "skills" / "custom_skill.md").write_text("# User Skill\n", encoding="utf-8")
            (target / "workspace_memory").mkdir()
            (target / "workspace_memory" / "chats.db").write_text("SQLITE_DATA", encoding="utf-8")

            # Build organized v296 release zip
            rel_zip = root / "prisma_v296.zip"
            with zipfile.ZipFile(rel_zip, "w") as zf:
                zf.writestr("my-coding-agent/src/app.py", "V = 296\n")
                zf.writestr("my-coding-agent/src/web/server.py", 'SERVER_VERSION = "v296"\n')
                zf.writestr("my-coding-agent/run.py", "# new run v296\n")
                zf.writestr("my-coding-agent/docs/MASTER_BLUEPRINT.md", "# Organized blueprint\n")
                zf.writestr("my-coding-agent/deploy/Dockerfile", "FROM python:3.12\n")
                zf.writestr("my-coding-agent/requirements/webrtc.txt", "aiortc>=1.9.0\n")
                zf.writestr("my-coding-agent/scripts/bootstrap.py", "#!/usr/bin/env python3\n")
                zf.writestr("my-coding-agent/scripts/launchers/start_tui.sh", "#!/bin/bash\n")
                zf.writestr("my-coding-agent/Start_Prisma_Mac.command", "#!/bin/bash\n")

            # 1. Dry-run must preview deletions without mutating disk
            dry = apply_safe_update(target, source_path=rel_zip, dry_run=True)
            self.assertTrue(dry["ok"])
            self.assertEqual(dry["new_version"], "v296")
            self.assertEqual(dry["deleted_count"], 5)
            for expected_del in (
                "MASTER_BLUEPRINT.md",
                "Dockerfile",
                "start_tui.sh",
                "requirements-webrtc.txt",
                "src/legacy_pkg/old_helper.py",
            ):
                self.assertIn(expected_del, dry["deleted_files"])
                self.assertTrue((target / expected_del).is_file(), f"Dry-run must not delete {expected_del}")

            # 2. Real apply must move/clean obsolete files, prune empty dirs, and back up deleted files
            res = apply_safe_update(target, source_path=rel_zip, dry_run=False)
            self.assertTrue(res["ok"])
            self.assertEqual(res["deleted_count"], 5)
            self.assertIn("src/legacy_pkg", res["pruned_dirs"])
            self.assertFalse((target / "MASTER_BLUEPRINT.md").exists())
            self.assertFalse((target / "Dockerfile").exists())
            self.assertFalse((target / "start_tui.sh").exists())
            self.assertFalse((target / "requirements-webrtc.txt").exists())
            self.assertFalse((target / "src" / "legacy_pkg").exists())

            # New organized files exist
            self.assertTrue((target / "docs" / "MASTER_BLUEPRINT.md").is_file())
            self.assertTrue((target / "deploy" / "Dockerfile").is_file())
            self.assertTrue((target / "requirements" / "webrtc.txt").is_file())
            self.assertTrue((target / "scripts" / "launchers" / "start_tui.sh").is_file())

            # Deleted files were safely backed up before removal
            bdir = Path(res["backup_path"])
            self.assertTrue((bdir / "_deleted" / "MASTER_BLUEPRINT.md").is_file())
            self.assertTrue((bdir / "_deleted" / "src" / "legacy_pkg" / "old_helper.py").is_file())

            # Manifest was saved
            mf = target / MANIFEST_REL_PATH
            self.assertTrue(mf.is_file())
            mdata = json.loads(mf.read_text(encoding="utf-8"))
            self.assertEqual(mdata["version"], "v296")
            self.assertIn("docs/MASTER_BLUEPRINT.md", mdata["files"])

            # Executable bits preserved on POSIX (check mode bit directly so noexec /tmp mounts still pass)
            if os.name != "nt":
                import stat
                self.assertTrue(bool((target / "Start_Prisma_Mac.command").stat().st_mode & stat.S_IXUSR))
                self.assertTrue(bool((target / "scripts" / "bootstrap.py").stat().st_mode & stat.S_IXUSR))

            # Protected user data and custom root scripts 100% untouched
            self.assertEqual((target / "config.yaml").read_text(encoding="utf-8"), "secret: KEEP_100\n")
            self.assertEqual((target / ".env").read_text(encoding="utf-8"), "API_KEY=SECRET\n")
            self.assertTrue((target / "my_custom_ngrok.sh").is_file())
            self.assertTrue((target / "my_personal_notes.txt").is_file())
            self.assertTrue((target / "profiles" / "my_bot.md").is_file())
            self.assertTrue((target / "skills" / "custom_skill.md").is_file())
            self.assertEqual((target / "workspace_memory" / "chats.db").read_text(encoding="utf-8"), "SQLITE_DATA")

    def test_manifest_diff_deletes_removed_root_and_code_files_across_versions(self) -> None:
        from src.updater import apply_safe_update

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "installed_app"
            (target / "src").mkdir(parents=True)
            (target / "run.py").write_text("# v1\n", encoding="utf-8")

            # Release 1 includes tunnel_hub.py and src/feature_a.py
            zip1 = root / "rel_v1.zip"
            with zipfile.ZipFile(zip1, "w") as zf:
                zf.writestr("my-coding-agent/src/web/server.py", 'SERVER_VERSION = "v296"\n')
                zf.writestr("my-coding-agent/src/feature_a.py", "A = 1\n")
                zf.writestr("my-coding-agent/run.py", "# v296\n")
                zf.writestr("my-coding-agent/tunnel_hub.py", "# hub\n")

            r1 = apply_safe_update(target, source_path=zip1, dry_run=False)
            self.assertTrue(r1["ok"])
            self.assertTrue((target / "tunnel_hub.py").is_file())
            self.assertTrue((target / "src" / "feature_a.py").is_file())

            # Release 2 removes tunnel_hub.py and renames src/feature_a.py -> src/feature_b.py
            zip2 = root / "rel_v2.zip"
            with zipfile.ZipFile(zip2, "w") as zf:
                zf.writestr("my-coding-agent/src/web/server.py", 'SERVER_VERSION = "v297"\n')
                zf.writestr("my-coding-agent/src/feature_b.py", "B = 2\n")
                zf.writestr("my-coding-agent/run.py", "# v297\n")

            r2 = apply_safe_update(target, source_path=zip2, dry_run=False)
            self.assertTrue(r2["ok"])
            self.assertIn("tunnel_hub.py", r2["deleted_files"])
            self.assertIn("src/feature_a.py", r2["deleted_files"])
            self.assertFalse((target / "tunnel_hub.py").exists())
            self.assertFalse((target / "src" / "feature_a.py").exists())
            self.assertTrue((target / "src" / "feature_b.py").is_file())

    def test_ui_updater_shows_deleted_files_list(self) -> None:
        js = (PROJECT_ROOT / "src" / "web" / "static" / "js" / "engine" / "tunnel-autostart-engine.js").read_text(encoding="utf-8")
        self.assertIn("res.deleted_count", js)
        self.assertIn("res.deleted_files", js)
