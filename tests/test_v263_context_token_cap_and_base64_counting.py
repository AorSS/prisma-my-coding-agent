"""Prisma v263 regression tests:
1. System prompt enforces per-section and total character caps so a new/empty room NEVER starts at 93% context
2. count_messages_tokens counts base64 images realistically (~512 tokens) instead of 150,000+ raw base64 chars
"""
from pathlib import Path
import tempfile
import unittest

from src.config_loader import load_config_from_dict
from src.memory.compressor import count_messages_tokens
from src.memory.memory_manager import MemoryManager


class TestV263ContextTokenCapAndBase64Counting(unittest.TestCase):
    def test_base64_image_does_not_inflate_context_tokens(self):
        fake_b64 = "A" * 400_000  # ~400KB base64 image
        msgs_multimodal = [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "ดูรูปนี้ให้หน่อย"},
                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{fake_b64}"}},
                ],
            }
        ]
        tok_mm = count_messages_tokens(msgs_multimodal)
        self.assertLess(tok_mm, 1000, f"Multimodal image inflated token count to {tok_mm}")

        msgs_inline = [{"role": "user", "content": f"รูป: data:image/png;base64,{fake_b64}"}]
        tok_inline = count_messages_tokens(msgs_inline)
        self.assertLess(tok_inline, 1000, f"Inline base64 inflated token count to {tok_inline}")

    def test_oversized_profile_and_rules_capped_in_new_room(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            mem_dir = p / "workspace_memory"
            mem_dir.mkdir(parents=True, exist_ok=True)
            prof_dir = p / "profiles"
            prof_dir.mkdir(parents=True, exist_ok=True)
            # Simulate huge bloated profile & project_rules (500KB each)
            (prof_dir / "prisma.md").write_text("กฎและประวัติยาวมาก " * 30_000, encoding="utf-8")
            (mem_dir / "project_rules.md").write_text("กติกาโปรเจกต์ " * 30_000, encoding="utf-8")
            cfg = load_config_from_dict({"limits": {"max_context_tokens": 200000, "max_request_tokens": 200000}})
            mm = MemoryManager(role="prisma", config=cfg, profiles_dir=prof_dir, workspace_memory_dir=mem_dir)
            usage = mm.get_token_usage()
            self.assertLess(usage["current_tokens"], 25_000, f"Empty room token usage too high: {usage['current_tokens']}")
            self.assertLess(usage["ratio"], 0.15)


if __name__ == "__main__":
    unittest.main()
