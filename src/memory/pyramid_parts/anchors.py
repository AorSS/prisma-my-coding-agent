"""Modular mixin part 02 for MemoryPyramidManager."""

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


class MemoryPyramidManagerMixin02:
    def _archive_children(self, child_ids: list[str], parent_id: str) -> None:
        if not child_ids:
            return
        now = _now_iso()
        with self._lock:
            conn = self._connect()
            try:
                placeholders = ",".join("?" for _ in child_ids)
                conn.execute(
                    f"UPDATE memory_nodes SET parent_id = ?, updated_at = ? WHERE id IN ({placeholders})",
                    [parent_id, now] + list(child_ids),
                )
                conn.commit()
            finally:
                conn.close()

    def pin_anchor(
        self,
        session_id: str,
        profile_id: str,
        title: str,
        content: str,
        keywords: list[str] | None = None,
        always_on: bool = True,
    ) -> dict[str, Any]:
        clean_content = str(content or "").strip()[:300]
        clean_title = str(title or "").strip()[:80] or clean_content[:48]
        kws = [str(k).strip().lower() for k in (keywords or []) if str(k).strip()]
        if not kws:
            kws = extract_specific_keywords(f"{clean_title} {clean_content}", max_kw=6)
        now = _now_iso()
        with self._lock:
            conn = self._connect()
            try:
                # Deduplicate if identical content already active; auto-supersede if same title updated with new content!
                existing = conn.execute(
                    "SELECT * FROM memory_anchors WHERE session_id = ? AND active = 1 AND lower(content) = lower(?)",
                    (session_id, clean_content),
                ).fetchone()
                if existing:
                    return self._row_to_anchor(existing)
                conn.execute(
                    "UPDATE memory_anchors SET active = 0, updated_at = ? WHERE session_id = ? AND active = 1 AND lower(title) = lower(?)",
                    (now, session_id, clean_title),
                )
                anc_id = f"ANC-{uuid.uuid4().hex[:6].upper()}"
                conn.execute(
                    """
                    INSERT INTO memory_anchors
                    (id, session_id, profile_id, title, content, keywords_json, always_on, active, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
                    """,
                    (
                        anc_id,
                        session_id,
                        profile_id or "prisma",
                        clean_title,
                        clean_content,
                        json.dumps(kws, ensure_ascii=False),
                        1 if always_on else 0,
                        now,
                        now,
                    ),
                )
                conn.commit()
                row = conn.execute("SELECT * FROM memory_anchors WHERE id = ?", (anc_id,)).fetchone()
                return self._row_to_anchor(row)
            finally:
                conn.close()

    def unpin_anchor(self, anchor_id: str) -> bool:
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.execute(
                    "UPDATE memory_anchors SET active = 0, updated_at = ? WHERE id = ?",
                    (_now_iso(), anchor_id),
                )
                conn.commit()
                return cur.rowcount > 0
            finally:
                conn.close()

    def list_anchors(self, session_id: str, always_on_only: bool = False) -> list[dict[str, Any]]:
        if not session_id:
            return []
        with self._lock:
            conn = self._connect()
            try:
                if always_on_only:
                    rows = conn.execute(
                        "SELECT * FROM memory_anchors WHERE session_id = ? AND active = 1 AND always_on = 1 ORDER BY created_at DESC LIMIT ?",
                        (session_id, MAX_ALWAYS_ON_ANCHORS),
                    ).fetchall()
                else:
                    rows = conn.execute(
                        "SELECT * FROM memory_anchors WHERE session_id = ? AND active = 1 ORDER BY always_on DESC, created_at DESC",
                        (session_id,),
                    ).fetchall()
                return [self._row_to_anchor(r) for r in rows]
            finally:
                conn.close()

