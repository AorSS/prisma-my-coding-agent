from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.agents.orchestrator import Orchestrator
from src.config_loader import load_config
from tests._test_helpers import FakeLLMClient, _read_web_bundle


class TestV219SelfEvolutionMemoryAndDropdown(unittest.TestCase):
    def test_profile_dropdown_signature_guard_prevents_flicker(self):
        html = _read_web_bundle()
        self.assertIn("topC.dataset.profSig !== _profSig", html)

    def test_live_version_unified_memory_and_skill_auto_evolution(self):
        root = Path(__file__).resolve().parent.parent
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            cfg_path = root / "config.yaml"
            cfg = load_config(cfg_path)
            # Mock summarizer returning a new_skill + user_preference + memory_lesson
            mock_json = json.dumps({
                "user_preference": "ชอบให้สรุปข่าวสั้นกระชับเป็นข้อๆ",
                "memory_lesson": "ใช้รูปแบบสรุป 5 บรรทัดสำหรับข่าวหุ้น",
                "profile_rule": "สรุปข่าวหุ้นเป็นข้อๆ เสมอ",
                "knowledge_fact": {"entity": "SET_News", "content": "Format 5 bullets"},
                "new_skill": {
                    "action": "create",
                    "name": "stock_news_digest",
                    "description": "Summarize daily stock trends into 5 crisp bullets",
                    "instructions": "1. Search latest market data\n2. Output 5 concise bullet points",
                },
            }, ensure_ascii=False)
            orch = Orchestrator(
                config=cfg,
                workspace_root=tmp,
                profiles_dir=root / "profiles",
                workspace_memory_dir=tmp / "workspace_memory",
                skills_dir=root / "skills",
                config_path=cfg_path,
                llm_client=FakeLLMClient([]),
            )
            orch._summarize_fn = lambda _p: mock_json

            # 1) Live version injected into system prompt (overrides stale v56)
            sys_prompt = orch.memory.load_system_prompt()
            from src.web.server import SERVER_VERSION
            self.assertIn(SERVER_VERSION, sys_prompt)
            self.assertNotIn("Core v56", sys_prompt)

            # 2) manage_memory writes per-agent user_profile AND load_system_prompt merges both global + per-agent
            (orch.memory_dir / "user_profile.md").write_text("- [legacy] ชอบโทนสุภาพ\n", encoding="utf-8")
            orch.self_manage_tools.manage_memory(action="write", target="user_profile", content="ชื่อเล่น: บอย")
            merged_prompt = orch.memory.load_system_prompt()
            self.assertIn("ชื่อเล่น: บอย", merged_prompt)
            self.assertIn("ชอบโทนสุภาพ", merged_prompt)

            # 3) Private skill auto-created even when user teaches in chat with 0 tool calls!
            res = orch.run_post_answer_self_evolution(
                user_prompt="จำไว้คราวหน้าช่วยสร้างสกิลสรุปข่าวหุ้น 5 ข้อให้ด้วย",
                final_reply="รับทราบครับ เดี๋ยวสรุปเป็น 5 ข้อกระชับให้เสมอครับ",
                tool_traces=[],
                profile_id="prisma",
            )
            self.assertTrue(any("skill:stock_news_digest" in x for x in res.get("updated", [])))
            priv_sm = orch.get_profile_skill_manager("prisma")
            self.assertTrue((priv_sm.skills_dir / "stock_news_digest" / "SKILL.md").exists())
