import tempfile
import unittest
from pathlib import Path

from src.agents.orchestrator import Orchestrator
from src.config_loader import load_config

ROOT = Path(__file__).resolve().parent.parent


class TestV285No3DMapAutoPopAndChatMediaRules(unittest.TestCase):
    def test_3d_map_never_auto_opens_on_reply_or_file_tools(self):
        eng = (ROOT / "src/web/static/js/engine/stage-3d-engine.js").read_text(encoding="utf-8")
        self.assertNotIn("if (lastAsstTraces > 0 && !prisma3D.open)", eng)
        self.assertIn("prismaStageState.mode === 'map'", eng)

        vis = (ROOT / "src/web/static/js/components/voice-visualizer.js").read_text(encoding="utf-8")
        self.assertNotIn("autoOpenedRunId", vis)
        self.assertNotIn("togglePrisma3DMap(true)", vis)

        m3d = (ROOT / "src/web/static/js/views/stage-model3d-view.js").read_text(encoding="utf-8")
        self.assertIn("_isMapOnly", m3d)
        self.assertIn("if (st.open && !prisma3D.open && !_isMapOnly) togglePrisma3DMap(true)", m3d)

    def test_present_board_does_not_auto_harvest_chat_code_boxes(self):
        pres = (ROOT / "src/web/static/js/engine/stage-present-artifacts.js").read_text(encoding="utf-8")
        self.assertNotIn("m.content.includes('```')", pres)

    def test_manage_stage_board_redirects_image_and_code_to_chat_but_allows_rich_media(self):
        with tempfile.TemporaryDirectory() as td:
            orch = Orchestrator(
                load_config(ROOT / "config.yaml"),
                workspace_root=Path(td),
                profiles_dir=ROOT / "profiles",
                skills_dir=ROOT / "skills",
                config_path=ROOT / "config.yaml",
            )
            r_img = orch.registry.execute("prisma", "manage_stage_board", {
                "action": "present_add", "title": "Photo", "kind": "image", "content": "https://example.com/a.png"
            })
            self.assertIn("REDIRECT_TO_CHAT", r_img)

            r_code = orch.registry.execute("prisma", "manage_stage_board", {
                "action": "present_add", "title": "Snippet", "kind": "code", "content": "print(1)"
            })
            self.assertIn("REDIRECT_TO_CHAT", r_code)

            r_chart = orch.registry.execute("prisma", "manage_stage_board", {
                "action": "present_add", "title": "Sales Chart", "kind": "chart", "content": "{}"
            })
            self.assertIn("OK:", r_chart)
            self.assertTrue(orch.stage_state["open"])
            self.assertEqual(orch.stage_state["mode"], "present")


if __name__ == "__main__":
    unittest.main()
