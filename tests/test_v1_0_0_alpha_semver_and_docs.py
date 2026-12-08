"""Regression tests for Prisma v1.0.0-alpha.1: SemVer CloudAutoUpdater & synchronized English Blueprint/Docs."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class TestV100AlphaSemverAndDocs(unittest.TestCase):
    def test_cloud_updater_semver_ordering_and_legacy_upgrade_path(self):
        from src.cloud_updater_parts.models import parse_version_num, extract_version_label
        self.assertEqual(parse_version_num("prisma-v196-cloud-auto-updater.zip"), 196)
        self.assertEqual(parse_version_num("v307"), 307)
        self.assertGreater(parse_version_num("v1.0.0-alpha.1"), parse_version_num("v307"))
        self.assertGreater(parse_version_num("v1.0.0-alpha.2"), parse_version_num("v1.0.0-alpha.1"))
        self.assertGreater(parse_version_num("v1.0.0-beta.1"), parse_version_num("v1.0.0-alpha.2"))
        self.assertGreater(parse_version_num("v1.0.0-rc.1"), parse_version_num("v1.0.0-beta.1"))
        self.assertGreater(parse_version_num("v1.0.0"), parse_version_num("v1.0.0-rc.1"))
        self.assertEqual(extract_version_label("prisma-my-coding-agent-opensource-v1.0.0-alpha.1.zip"), "v1.0.0-alpha.1")
        self.assertEqual(extract_version_label("prisma-v196-test.zip"), "v196")

    def test_blueprint_and_manual_sync_v1_0_0_alpha_1(self):
        mb = (ROOT / "docs/MASTER_BLUEPRINT.md").read_text(encoding="utf-8")
        um = (ROOT / "docs/USER_MANUAL.md").read_text(encoding="utf-8")
        self.assertIn("v1.0.0-alpha", mb)
        self.assertIn("Advanced Audio & Echo Control", mb)
        self.assertIn("unicode-bidi: isolate", mb)
        self.assertIn("v1.0.0-alpha", um)
        self.assertIn("Advanced Audio & Echo Control", um)



    def test_about_and_docs_tab_in_settings_and_api_route(self):
        smh = (ROOT / "src/web/static/partials/modals/settings-modal.html").read_text(encoding="utf-8")
        self.assertIn('data-sm-pane="about"', smh)
        self.assertIn('id="sm-pane-about"', smh)
        self.assertIn("Prisma — My Coding Agent Open Source", smh)
        wda = (ROOT / "src/web/routes/workspace_data_api.py").read_text(encoding="utf-8")
        self.assertIn('path == "/api/system/docs"', wda)
        smj = (ROOT / "src/web/static/js/components/settings-modal.js").read_text(encoding="utf-8")
        self.assertIn("async function loadSystemDocs", smj)


if __name__ == "__main__":
    unittest.main()
