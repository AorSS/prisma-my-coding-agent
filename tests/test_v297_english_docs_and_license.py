"""Tests for Prisma v297–v304: Pure English Documentation, Requirements, Skills & MIT License Attribution."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
THAI_CHAR_RE = re.compile(r"[\u0E00-\u0E7F]")


class TestV297EnglishDocsAndLicense(unittest.TestCase):
    def test_all_docs_requirements_skills_and_metadata_files_contain_zero_thai_characters(self) -> None:
        targets = [
            PROJECT_ROOT / "README.md",
            PROJECT_ROOT / "LICENSE",
            PROJECT_ROOT / "CHANGELOG.md",
            PROJECT_ROOT / "pyproject.toml",
            PROJECT_ROOT / "config.example.yaml",
            PROJECT_ROOT / "requirements.txt",
            PROJECT_ROOT / "frontend" / "README.md",
            PROJECT_ROOT / "mobile_flutter" / "README.md",
            *sorted((PROJECT_ROOT / "requirements").glob("*.txt")),
            *sorted((PROJECT_ROOT / "docs").glob("*.md")),
            *sorted((PROJECT_ROOT / "skills").glob("*/SKILL.md")),
        ]
        self.assertGreaterEqual(len(targets), 25)
        for path in targets:
            self.assertTrue(path.is_file(), f"Missing doc/metadata file: {path}")
            content = path.read_text(encoding="utf-8")
            m = THAI_CHAR_RE.search(content)
            self.assertIsNone(
                m,
                f"Found unexpected Thai character in {path.relative_to(PROJECT_ROOT)}: {m.group(0) if m else ''}",
            )

    def test_v304_blueprints_document_core_modern_capabilities(self) -> None:
        blueprint = (PROJECT_ROOT / "docs" / "MASTER_BLUEPRINT.md").read_text(encoding="utf-8")
        for kw in (
            "v1.0.0-alpha",
            "Per-Profile Isolation",
            "get_memory_tool_context",
            "webrtc_voice_bridge.py",
            "128kbps Stereo Opus",
            "Manifest-Based Safe Sync",
            "scripts/bootstrap.py",
            "Prisma-TunnelWatchdog",
            "tunnel_hub.py",
            "API Key Vault",
        ):
            self.assertIn(kw, blueprint, f"MASTER_BLUEPRINT.md missing expected section/keyword: {kw}")

        tools_ref = (PROJECT_ROOT / "docs" / "TOOLS_REFERENCE.md").read_text(encoding="utf-8")
        for kw in ("63 Chat Tools", "18 Real-Time Voice Live Tools", "manage_autostart", "edit_3d_scene", "pin_memory_anchor"):
            self.assertIn(kw, tools_ref)

    def test_license_and_readme_credit_siripongs_suksumran(self) -> None:
        lic = (PROJECT_ROOT / "LICENSE").read_text(encoding="utf-8")
        self.assertIn("MIT License", lic)
        self.assertIn("Siripongs Suksumran", lic)

        readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("Siripongs Suksumran", readme)
        self.assertIn("https://www.facebook.com/oa.zazajung", readme)
        self.assertIn("https://github.com/oaonlinegame", readme)

        pyproject = (PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn("Siripongs Suksumran", pyproject)
        self.assertIn("https://www.facebook.com/oa.zazajung", pyproject)

    def test_v304_dynamic_profile_clone_i18n_patterns(self) -> None:
        i18n_js = (PROJECT_ROOT / "src" / "web" / "static" / "js" / "core" / "prisma-i18n.js").read_text(encoding="utf-8")
        for pat in ("Into $1", "→ Into $1", "Configuring profile $1", "Cloned settings from $1 into $2"):
            self.assertIn(pat, i18n_js)
