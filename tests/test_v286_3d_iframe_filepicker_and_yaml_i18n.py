import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class TestV286ThreeDIframeFilePickerAndYamlI18n(unittest.TestCase):
    def test_3d_studio_receives_pretranslated_labels_for_sandboxed_iframe(self):
        vvc = (ROOT / "src/web/static/js/engine/voice-visual-canvas.js").read_text(encoding="utf-8")
        self.assertIn("_studioLabels", vvc)
        self.assertIn("labels: labels", vvc)

        studio = (ROOT / "src/web/static/js/prisma-3d-studio.js").read_text(encoding="utf-8")
        self.assertIn("_activeLabels3d", studio)
        self.assertIn("opts.labels", studio)

        spa = (ROOT / "src/web/static/js/engine/stage-present-artifacts.js").read_text(encoding="utf-8")
        self.assertIn("PrismaI18n.onChange", spa)

    def test_custom_i18n_file_pickers_replace_native_browser_file_input(self):
        upd = (ROOT / "src/web/static/partials/settings/pane-ops-updates.html").read_text(encoding="utf-8")
        self.assertIn("prisma-file-picker", upd)
        self.assertIn("updateZipFileName", upd)

        av = (ROOT / "src/web/static/partials/modals/rooms-and-avatar.html").read_text(encoding="utf-8")
        self.assertIn("prisma-file-picker", av)
        self.assertIn("avatarFileName", av)

        phrases = json.loads((ROOT / "src/web/static/i18n/phrases-en.json").read_text(encoding="utf-8"))
        self.assertEqual(phrases.get("เลือกไฟล์"), "Choose File")
        self.assertEqual(phrases.get("ยังไม่ได้เลือกไฟล์"), "No file chosen")

    def test_config_yaml_editor_default_comment_is_localized(self):
        smq = (ROOT / "src/web/static/js/views/saved-models-and-quota-view.js").read_text(encoding="utf-8")
        self.assertIn("Profile-specific settings for @", smq)


if __name__ == "__main__":
    unittest.main()
