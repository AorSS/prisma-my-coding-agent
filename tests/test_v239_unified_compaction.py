"""Tests for Prisma v239: Unified 20-50 Dual-Trigger Background Compaction + Hybrid SQLite/RAM Hot Cache + Voice Resumption."""

from __future__ import annotations

import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

from src.memory.background_compactor import (
    UnifiedBackgroundCompactor,
    smart_trim_voice_message,
)
from src.memory.memory_pyramid import MemoryPyramidManager
from src.memory.session_manager import SessionManager


class _DummyOrchestrator:
    """Minimal orchestrator stub backed by real SQLite SessionManager + MemoryPyramidManager."""

    def __init__(self, tmp_dir: Path, summarize_fn=None) -> None:
        self.active_profile = "prisma"
        self.memory_dir = tmp_dir
        self.session_manager = SessionManager(tmp_dir)
        self.pyramid = MemoryPyramidManager(tmp_dir / "prisma_sessions.db")
        self.memory = SimpleNamespace(
            pyramid=self.pyramid,
            l1_messages=[],
            raw_messages=[],
            summarize_fn=summarize_fn,
        )
        self.config = SimpleNamespace(
            limits=SimpleNamespace(
                keep_recent_turns=20,
                max_request_tokens=32000,
                compact_threshold_ratio=0.70,
            )
        )
        self._active_sid = ""
        self._summarize_fn = summarize_fn
        self.text_agent_called = False

    def get_active_session_id(self) -> str:
        return self._active_sid

    def get_profile_summarize_fn(self, profile_id: str):
        return self._summarize_fn


def _make_msgs(n: int, prefix: str = "คุยเสียง", channel: str = "voice") -> list[dict]:
    msgs = []
    for i in range(1, n + 1):
        role = "user" if i % 2 == 1 else "assistant"
        msgs.append({
            "role": role,
            "content": f"{prefix} ข้อความที่ {i} รายละเอียดงาน",
            "channel": channel,
            "ts": f"2026-12-04T10:00:{i % 60:02d}",
        })
    return msgs


class TestV239UnifiedCompaction(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_dir = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_count_trigger_20_to_50_zero_gap(self) -> None:
        """49 msgs -> skip; 50 msgs -> compact oldest 30 into SQLite L1, leave 20 raw, zero gap."""
        orch = _DummyOrchestrator(self.tmp_dir)
        sid = "sess_v239_count"
        orch._active_sid = sid

        # 49 messages: below 50 count trigger and well below token trigger
        msgs49 = _make_msgs(49)
        orch.session_manager.save_session(l1_messages=msgs49, raw_messages=msgs49, profile_id="prisma", session_id=sid)

        comp = UnifiedBackgroundCompactor(orch, keep_recent=20, max_uncompressed=50, token_trigger=6000)
        try:
            did49 = comp.compact_session_if_needed(sid, profile_id="prisma")
            self.assertFalse(did49, "49 short messages should NOT trigger compaction yet")
            self.assertEqual(orch.pyramid.get_last_compacted_msg_idx(sid), 0)

            # Add 50th message -> triggers compaction of oldest 30, keeping 20 verbatim
            msgs50 = _make_msgs(50)
            orch.session_manager.save_session(l1_messages=msgs50, raw_messages=msgs50, profile_id="prisma", session_id=sid)
            did50 = comp.compact_session_if_needed(sid, profile_id="prisma")
            self.assertTrue(did50, "50 uncompressed messages MUST trigger compaction")

            wm = orch.pyramid.get_last_compacted_msg_idx(sid)
            self.assertEqual(wm, 30, f"Expected watermark=30 (oldest 30 compacted), got {wm}")
            l1_nodes = orch.pyramid.list_active_nodes(sid, level=1)
            self.assertGreaterEqual(len(l1_nodes), 1)
            self.assertEqual(len(orch.memory.l1_messages), 20)

            # Add 5 more messages (total 55: 30 compacted + 25 uncompressed) -> voice bundle MUST include ALL 25 (> 18!)
            msgs55 = _make_msgs(55)
            orch.session_manager.save_session(l1_messages=msgs55[30:], raw_messages=msgs55, profile_id="prisma", session_id=sid)
            bundle = comp.build_voice_context_bundle(sid, profile_id="prisma")
            self.assertEqual(bundle["watermark_idx"], 30)
            self.assertEqual(bundle["uncompressed_count"], 25)
            self.assertEqual(bundle["total_messages"], 55)
            self.assertIn("<MEMORY_PYRAMID>", bundle["pyramid_block"])
            self.assertIn("#31 ", bundle["history_block"])
            self.assertIn("#55 ", bundle["history_block"])
            self.assertNotIn("#30 ", bundle["history_block"])
        finally:
            comp.shutdown()

    def test_dual_trigger_token_budget_before_50(self) -> None:
        """Heavy code/text messages (< 50 count) trigger compaction early when token threshold is exceeded."""
        orch = _DummyOrchestrator(self.tmp_dir)
        sid = "sess_v239_tok"
        orch._active_sid = sid

        heavy_msgs = []
        for i in range(1, 27):
            role = "user" if i % 2 == 1 else "assistant"
            heavy_msgs.append({
                "role": role,
                "content": f"ข้อความโค้ดยาวที่ {i}: " + ("def process_item(x): return x * 2\n" * 45),
                "channel": "web",
                "ts": f"2026-12-04T10:01:{i:02d}",
            })
        orch.session_manager.save_session(l1_messages=heavy_msgs, raw_messages=heavy_msgs, profile_id="prisma", session_id=sid)

        comp = UnifiedBackgroundCompactor(orch, keep_recent=20, max_uncompressed=50, token_trigger=2500)
        try:
            did = comp.compact_session_if_needed(sid, profile_id="prisma")
            self.assertTrue(did, "Token-heavy room with 26 msgs MUST trigger compaction early")
            wm = orch.pyramid.get_last_compacted_msg_idx(sid)
            self.assertGreater(wm, 0)
            self.assertLessEqual(wm, 10)
        finally:
            comp.shutdown()

    def test_voice_smart_trim_condenses_long_code_keeps_speech(self) -> None:
        """Voice Smart Trim preserves Thai speech verbatim while condensing long fenced code blocks."""
        speech = "โอเคครับ เดี๋ยวเราแก้ฟังก์ชันนี้ให้รองรับ 20-50 ข้อความเลย"
        self.assertEqual(smart_trim_voice_message(speech), speech)

        long_code = "ลองดูโค้ดนี้ครับ\n```python\n" + "\n".join(f"x_{i} = {i} * 2" for i in range(40)) + "\n```\nจบแล้วครับ"
        trimmed = smart_trim_voice_message(long_code)
        self.assertIn("ลองดูโค้ดนี้ครับ", trimmed)
        self.assertIn("[โค้ด python", trimmed)
        self.assertIn("จบแล้วครับ", trimmed)
        self.assertLess(len(trimmed), len(long_code))

    def test_hybrid_ram_hot_cache_hit_and_invalidation(self) -> None:
        """RAM Hot Cache hits on repeated reads and invalidates cleanly when messages change."""
        orch = _DummyOrchestrator(self.tmp_dir)
        sid = "sess_v239_cache"
        msgs = _make_msgs(12)
        orch.session_manager.save_session(l1_messages=msgs, raw_messages=msgs, profile_id="prisma", session_id=sid)

        comp = UnifiedBackgroundCompactor(orch, keep_recent=20, max_uncompressed=50)
        try:
            b1 = comp.build_voice_context_bundle(sid)
            b2 = comp.build_voice_context_bundle(sid)
            self.assertEqual(b1["uncompressed_count"], 12)
            self.assertEqual(b2["uncompressed_count"], 12)
            stats = comp.get_stats()
            self.assertEqual(stats["cache_misses"], 1)
            self.assertEqual(stats["cache_hits"], 1)

            # Adding a new message changes cache signature -> fresh read
            msgs13 = _make_msgs(13)
            orch.session_manager.save_session(l1_messages=msgs13, raw_messages=msgs13, profile_id="prisma", session_id=sid)
            b3 = comp.build_voice_context_bundle(sid)
            self.assertEqual(b3["uncompressed_count"], 13)
            self.assertEqual(comp.get_stats()["cache_misses"], 2)
        finally:
            comp.shutdown()

    def test_single_flight_concurrency_no_duplicate_nodes(self) -> None:
        """Concurrent schedule() calls on the same session never produce duplicate overlapping L1 nodes."""
        call_count = 0
        lock = threading.Lock()

        def slow_sum(prompt: str) -> str:
            nonlocal call_count
            time.sleep(0.08)
            with lock:
                call_count += 1
            return json.dumps({
                "episodes": [{
                    "topic": "คุยทดสอบขนาน",
                    "decision": "adopted",
                    "summary": "สรุปช่วงข้อความที่ 1-30 เรียบร้อย",
                    "status": "done",
                    "keywords": ["v239", "compaction"],
                    "anchor": "",
                }]
            }, ensure_ascii=False)

        orch = _DummyOrchestrator(self.tmp_dir, summarize_fn=slow_sum)
        sid = "sess_v239_conc"
        msgs50 = _make_msgs(50)
        orch.session_manager.save_session(l1_messages=msgs50, raw_messages=msgs50, profile_id="prisma", session_id=sid)

        sess_locks: dict[str, threading.RLock] = {}
        meta_lock = threading.Lock()

        def get_lock(s: str) -> threading.RLock:
            with meta_lock:
                return sess_locks.setdefault(s, threading.RLock())

        done_ev = threading.Event()
        comp = UnifiedBackgroundCompactor(
            orch,
            session_lock_fn=get_lock,
            on_compacted_fn=lambda _s: done_ev.set(),
            keep_recent=20,
            max_uncompressed=50,
            max_workers=2,
        )
        try:
            for _ in range(6):
                comp.schedule(sid, profile_id="prisma")
            self.assertTrue(done_ev.wait(timeout=4.0), "Background compaction did not finish in time")
            # Wait briefly for any recheck pass to settle
            time.sleep(0.15)
            self.assertEqual(call_count, 1, f"Expected exactly 1 summarization call, got {call_count}")
            self.assertEqual(orch.pyramid.get_last_compacted_msg_idx(sid), 30)
            self.assertEqual(len(orch.pyramid.list_active_nodes(sid, level=1)), 1)
            self.assertFalse(orch.text_agent_called, "Background compaction must NEVER invoke text agent")
        finally:
            comp.shutdown()

    def test_frontend_voice_resumption_and_flush_present(self) -> None:
        """Frontend rooms-avatars-view.js must wire await flush, onclose flush, sessionResumption & goAway."""
        js_path = Path(__file__).resolve().parent.parent / "src/web/static/js/views/rooms-avatars-view.js"
        js = js_path.read_text(encoding="utf-8")
        self.assertIn("await pendingFlush", js)
        self.assertIn("setupCfg.sessionResumption", js)
        self.assertIn("msg.sessionResumptionUpdate", js)
        self.assertIn("msg.goAway", js)
        self.assertIn("isAutoReconnect", js)


if __name__ == "__main__":
    unittest.main()
