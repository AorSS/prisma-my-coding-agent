"""Modular mixin part 05 for MemoryPyramidManager."""

from __future__ import annotations

"""5-Tier Human-Like Memory Pyramid (L0 -> L1(6) -> L2(4) -> L3(1) -> L4 SQLite Vault)
with Pinned Anchors (Milestone Landmarks) and Associative Keyword Triggers.
"""
import json
import re
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
L0_DEFAULT_KEEP = 18
L1_MAX_ACTIVE = 6
L1_MERGE_BATCH = 3
L2_MAX_ACTIVE = 4
L2_MERGE_BATCH = 2
L3_MAX_ACTIVE = 1
MAX_ALWAYS_ON_ANCHORS = 10
STOP_WORDS: set[str] = {
    "the", "and", "for", "that", "this", "with", "from", "have", "what", "when",
    "where", "which", "about", "there", "their", "would", "could", "should",
    "please", "thank", "thanks", "hello", "okay", "yeah", "just", "like",
    "ครับ", "ค่ะ", "นะ", "นะครับ", "นะคะ", "ไหม", "มั้ย", "หรือ", "แล้ว", "ก็",
    "ที่", "ของ", "ให้", "ได้", "ไม่", "ใช่", "เป็น", "อยู่", "คือ", "มัน",
    "เรา", "ผม", "คุณ", "ฉัน", "เขา", "อันนี้", "อันนั้น", "อะไร", "ทำไม",
    "ยังไง", "อย่างไร", "หน่อย", "เลย", "ด้วย", "แต่", "เพราะ", "ว่า", "จะ",
    "ต้อง", "ช่วย", "ดู", "ทำ", "พูด", "บอก", "เข้าใจ", "อ๋อ", "โอเค", "เออ",
    "ระบบ", "ข้อความ", "ข้อมูล", "คำถาม", "คำตอบ",
}
L1_SUMMARY_PROMPT = """คุณคือระบบจัดกลุ่มและสรุปความจำระยะกลาง (L1 Semantic Episode Compressor)
หน้าที่: อ่านช่วงบทสนทนาด้านล่างแล้วสรุปตาม "หัวข้อและแนวคิดที่คุย"
กฎสำคัญ:
- หากมี 2 แนวคิดที่คล้ายกันแต่เป็นคนละทางเลือก ต้องแยกเป็นคนละรายการใน episodes (สูงสุด 2 ชุด) ห้ามเอามายำรวมกัน
- ต้องคง Path ไฟล์/โฟลเดอร์เต็ม (เช่น /home/.../file.py), เลขพอร์ต, ชื่อโมเดล, และค่า Config สำคัญไว้ใน summary หรือ keywords เสมอ ห้ามตัดทิ้ง
- ระบุชื่อแนวคิด (topic) และสถานะการตัดสินใจ (decision) ให้ชัดเจนทุกใบ:
  * "adopted" = ตกลงเลือกใช้แนวนี้จริง / ทำเสร็จแล้ว
  * "rejected" = ปัดตก / ไม่ใช้แล้ว / ผู้ใช้เปลี่ยนใจยกเลิก (ห้ามหยิบมาปนกับแนวที่เลือกใช้)
  * "idea_only" = แค่คุยเปรียบเทียบหรือระดมไอเดีย ยังไม่ได้เลือก
  * "active" = กำลังคุยหรือกำลังทำค้างอยู่
- ห้ามตอบคำถามผู้ใช้เอง
ตอบกลับเป็น JSON Object เดียวเท่านั้นตามโครงสร้างนี้:
{
  "episodes": [
    {
      "topic": "ชื่อแนวคิด/หัวข้อสั้นๆ (เช่น แนวคิด A: ngrok หรือ แนวคิด B: Cloudflare Tunnel)",
      "decision": "active หรือ adopted หรือ rejected หรือ idea_only",
      "summary": "สรุปแบบมีโครงสร้าง: [ทำแล้ว/ผลลัพธ์] ... | [ความจริงห้ามเพี้ยน: Path เต็ม/Port/URL/Model] ... | [พลาด/ทางตัน] ... | [กฎผู้ใช้/เปลี่ยนจาก X->Y] ...",
      "status": "active หรือ done",
      "keywords": ["คีย์เวิร์ดเฉพาะทาง 3-6 คำ"],
      "anchor": "หากมีกฎเหล็กหรือข้อตกลงถาวรให้เขียนสั้นๆ 1 บรรทัด ถ้าไม่มีให้ใส่ค่าว่าง \"\""
    }
  ]
}
"""
L2_MERGE_PROMPT = """คุณคือระบบรวบสรุปความจำระดับบท (L2 Chapter Compressor)
หน้าที่: รวบการ์ดสรุป L1 หลายชุดด้านล่างให้เป็นบทสรุปเดียวที่กระชับ ชัดเจน
กฎสำคัญ: ห้ามเอาแนวคิดที่ระบุว่า "rejected (ปัดตก)" มารวมปนว่าเป็นแนวคิดที่ใช้งานจริง ให้ยึดแนวคิดที่ "adopted" ล่าสุดเป็นหลักและระบุชัดเจนว่าแนวไหนถูกยกเลิกไปแล้ว
ตอบกลับเป็น JSON Object เดียวเท่านั้น:
{
  "topic": "ชื่อบท/แนวคิดหลักของช่วงนี้",
  "decision": "adopted หรือ active หรือ rejected หรือ idea_only",
  "summary": "บทสรุปความคืบหน้าและข้อสรุปสำคัญ 3-5 ประโยค",
  "status": "done",
  "keywords": ["คีย์เวิร์ดสำคัญ 4-8 คำ"]
}
"""
L3_OVERVIEW_PROMPT = """คุณคือระบบสรุปภาพรวมห้องแชท (L3 Session Overview Compressor)
หน้าที่: รวบภาพรวมบทสรุป L2 เข้ากับภาพรวมเดิม (ถ้ามี) ให้เป็นภาพรวมใหญ่ชุดเดียวสั้นๆ ไม่เกิน 6 ประโยค เพื่อให้รู้ประวัติภาพใหญ่ของห้องนี้
ตอบกลับเป็น JSON Object เดียวเท่านั้น:
{
  "summary": "ภาพรวมใหญ่ของห้อง: เป้าหมายหลัก + Path/Port/URL สำคัญที่ใช้งานจริง + สิ่งที่ทำจบ/ค้าง + กฎเฉพาะตัวของผู้ใช้ (ไม่เกิน 6 ประโยค)",
  "status": "done",
  "keywords": ["คีย์เวิร์ดหลักของห้อง 4-8 คำ"]
}
"""

from src.memory.pyramid_parts.models import _now_iso, extract_specific_keywords, _parse_json_summary, _parse_l1_episodes_json, _fallback_episode_summary


class MemoryPyramidManagerMixin05:
    def ai_merge_to_l2(
        self,
        session_id: str,
        profile_id: str,
        node_ids: list[str],
        summary: str,
        keywords: list[str] | None = None,
        summarize_fn: Callable[[str], str] | None = None,
        topic: str = "",
        decision: str = "adopted",
    ) -> dict[str, Any]:
        """AI chooses specific related L1 Episode IDs to merge into 1 semantic L2 Chapter."""
        active_l1 = {n["id"]: n for n in self.list_active_nodes(session_id, level=1)}
        chosen = [active_l1[nid] for nid in node_ids if nid in active_l1]
        if not chosen:
            raise ValueError("ไม่พบการ์ด L1 ที่ระบุในห้องแชทนี้")
        clean_sum = str(summary or "").strip()[:1800]
        kws = [str(k).strip().lower() for k in (keywords or []) if str(k).strip()] or list(dict.fromkeys(k for n in chosen for k in n["keywords"]))[:8]
        min_idx = min(n["start_msg_idx"] for n in chosen)
        max_idx = max(n["end_msg_idx"] for n in chosen)
        l2_node = self._insert_node(
            session_id=session_id,
            profile_id=profile_id,
            level=2,
            summary=clean_sum,
            status="done",
            keywords=kws,
            start_msg_idx=min_idx,
            end_msg_idx=max_idx,
            prefix="CH",
            topic=topic,
            decision=decision,
        )
        self._archive_children([n["id"] for n in chosen], l2_node["id"])
        if len(self.list_active_nodes(session_id, level=2)) > L2_MAX_ACTIVE:
            self._cascade_overflow(session_id, profile_id, summarize_fn=summarize_fn)
        return l2_node

    def ai_update_l3(
        self,
        session_id: str,
        profile_id: str,
        summary: str,
        keywords: list[str] | None = None,
        archive_l2_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        """AI updates the single L3 Session Overview and optionally archives selected L2 chapters into L4 Vault."""
        clean_sum = str(summary or "").strip()[:1800]
        existing_l3 = self.list_active_nodes(session_id, level=3)
        active_l2 = {n["id"]: n for n in self.list_active_nodes(session_id, level=2)}
        chosen_l2 = [active_l2[nid] for nid in (archive_l2_ids or []) if nid in active_l2]
        kws = [str(k).strip().lower() for k in (keywords or []) if str(k).strip()] or extract_specific_keywords(clean_sum, max_kw=8)
        all_prev = existing_l3 + chosen_l2
        min_idx = min([n["start_msg_idx"] for n in all_prev] or [0])
        max_idx = max([n["end_msg_idx"] for n in all_prev] or [0])
        l3_node = self._insert_node(
            session_id=session_id,
            profile_id=profile_id,
            level=3,
            summary=clean_sum,
            status="done",
            keywords=kws,
            start_msg_idx=min_idx,
            end_msg_idx=max_idx,
            prefix="OV",
        )
        self._archive_children([n["id"] for n in all_prev], l3_node["id"])
        return l3_node

    def ai_mark_status(self, node_id: str, status: str) -> bool:
        """Mark an L1/L2 node as 'done' or 'active'."""
        st = status.strip().lower()
        if st not in ("active", "done"):
            return False
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.execute(
                    "UPDATE memory_nodes SET status = ?, updated_at = ? WHERE id = ?",
                    (st, _now_iso(), node_id.strip()),
                )
                conn.commit()
                return cur.rowcount > 0
            finally:
                conn.close()

    def _cascade_overflow(
        self,
        session_id: str,
        profile_id: str,
        summarize_fn: Callable[[str], str] | None = None,
    ) -> None:
        """Enforce L1 <= 6 and L2 <= 4 and L3 <= 1 bounds after AI manual curation."""
        while True:
            active_l1 = self.list_active_nodes(session_id, level=1)
            if len(active_l1) <= L1_MAX_ACTIVE:
                break
            batch = active_l1[:L1_MERGE_BATCH]
            fb_l2 = " / ".join(n["summary"][:160] for n in batch)
            kws = list(dict.fromkeys(k for n in batch for k in n["keywords"]))[:8]
            l2_node = self._insert_node(
                session_id, profile_id, 2, fb_l2, "done", kws,
                batch[0]["start_msg_idx"], batch[-1]["end_msg_idx"], "CH",
            )
            self._archive_children([n["id"] for n in batch], l2_node["id"])
        while True:
            active_l2 = self.list_active_nodes(session_id, level=2)
            if len(active_l2) <= L2_MAX_ACTIVE:
                break
            batch_l2 = active_l2[:L2_MERGE_BATCH]
            existing_l3 = self.list_active_nodes(session_id, level=3)
            fb_l3 = " | ".join(n["summary"][:180] for n in (existing_l3 + batch_l2))
            kws = list(dict.fromkeys(k for n in (existing_l3 + batch_l2) for k in n["keywords"]))[:8]
            l3_node = self._insert_node(
                session_id, profile_id, 3, fb_l3, "done", kws,
                min(n["start_msg_idx"] for n in (existing_l3 + batch_l2)),
                max(n["end_msg_idx"] for n in (existing_l3 + batch_l2)),
                "OV",
            )
            self._archive_children([n["id"] for n in (existing_l3 + batch_l2)], l3_node["id"])

    def record_work_file(self, session_id: str, file_path: str, status: str = "modified", note: str = "") -> None:
        """Record a file edit/creation in the session Work Ledger (< 1ms SQLite upsert, 0 LLM calls)."""
        if not session_id or not file_path:
            return
        clean_path = str(file_path).strip()[:240]
        clean_note = str(note or "").strip()[:220]
        now = _now_iso()
        with self._lock:
            conn = self._connect()
            try:
                existing = conn.execute(
                    "SELECT id, status, edit_count FROM work_ledger WHERE session_id = ? AND kind = 'file' AND target = ?",
                    (session_id, clean_path),
                ).fetchone()
                if existing:
                    prev_st = str(existing["status"] or "")
                    eff_status = prev_st if (status == "inspected" and prev_st in ("modified", "verified")) else status
                    new_cnt = int(existing["edit_count"]) + (0 if status == "inspected" else 1)
                    conn.execute(
                        "UPDATE work_ledger SET status = ?, edit_count = ?, note = ?, updated_at = ? WHERE id = ?",
                        (eff_status, new_cnt, clean_note or "", now, existing["id"]),
                    )
                else:
                    conn.execute(
                        "INSERT INTO work_ledger (session_id, kind, target, status, edit_count, note, updated_at) VALUES (?, 'file', ?, ?, 1, ?, ?)",
                        (session_id, clean_path, status, clean_note, now),
                    )
                conn.commit()
            finally:
                conn.close()

    def mark_recent_files_verified(self, session_id: str, note: str = "tests passed") -> int:
        """Mark modified files in this session as VERIFIED when a test/verification command succeeds."""
        if not session_id:
            return 0
        now = _now_iso()
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.execute(
                    "UPDATE work_ledger SET status = 'verified', note = ?, updated_at = ? WHERE session_id = ? AND kind = 'file' AND status = 'modified'",
                    (str(note or "verified")[:180], now, session_id),
                )
                conn.commit()
                return cur.rowcount
            finally:
                conn.close()

    def record_failed_attempt(self, session_id: str, target: str, reason: str) -> None:
        """Record a failed tool/command attempt so long loops never repeat the exact same dead end."""
        if not session_id or not target:
            return
        clean_target = str(target).strip()[:180]
        clean_reason = str(reason or "").strip().replace("\n", " ")[:220]
        now = _now_iso()
        with self._lock:
            conn = self._connect()
            try:
                existing = conn.execute(
                    "SELECT id, edit_count FROM work_ledger WHERE session_id = ? AND kind = 'failed' AND target = ?",
                    (session_id, clean_target),
                ).fetchone()
                if existing:
                    conn.execute(
                        "UPDATE work_ledger SET edit_count = ?, note = ?, updated_at = ? WHERE id = ?",
                        (int(existing["edit_count"]) + 1, clean_reason, now, existing["id"]),
                    )
                else:
                    conn.execute(
                        "INSERT INTO work_ledger (session_id, kind, target, status, edit_count, note, updated_at) VALUES (?, 'failed', ?, 'failed', 1, ?, ?)",
                        (session_id, clean_target, clean_reason, now),
                    )
                conn.commit()
            finally:
                conn.close()

