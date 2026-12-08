import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class TestV295CleanRootDirectoryStructure(unittest.TestCase):
    def test_root_directory_is_decluttered_and_organized(self):
        visible_root_files = [
            p.name
            for p in ROOT.iterdir()
            if p.is_file() and not p.name.startswith(".")
        ]
        self.assertLessEqual(
            len(visible_root_files),
            15,
            f"Root folder should stay clean (<=15 visible files), found {len(visible_root_files)}: {sorted(visible_root_files)}",
        )
        for required_dir in ("docs", "deploy", "requirements", "scripts/launchers"):
            self.assertTrue((ROOT / required_dir).is_dir(), f"Missing organized folder: {required_dir}")

        for rel in (
            "docs/ARCHITECTURE.md",
            "docs/MASTER_BLUEPRINT.md",
            "docs/USER_MANUAL.md",
            "docs/TOOLS_REFERENCE.md",
            "docs/PROJECT_INDEX.md",
            "docs/CONTRIBUTING.md",
            "docs/SECURITY.md",
            "deploy/Dockerfile",
            "deploy/docker-compose.yml",
            "deploy/Makefile",
            "deploy/.env.example",
            "requirements/webrtc.txt",
            "requirements/optional.txt",
            "requirements/dev.txt",
            "scripts/launchers/start_tui.sh",
            "scripts/launchers/start_tui_windows.bat",
            "scripts/launchers/start_tunnel_hub.sh",
            "scripts/launchers/start_tunnel_hub.bat",
        ):
            self.assertTrue((ROOT / rel).is_file(), f"Missing organized file: {rel}")


if __name__ == "__main__":
    unittest.main()
