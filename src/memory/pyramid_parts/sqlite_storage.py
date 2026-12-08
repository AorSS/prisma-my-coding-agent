"""Modular mixin part 01 for MemoryPyramidManager."""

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


class MemoryPyramidManagerMixin01:
    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
            conn.execute("PRAGMA busy_timeout=10000")
        except Exception:
            pass
        return conn

    def _init_db(self) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.executescript(
                    """
                    CREATE TABLE IF NOT EXISTS memory_nodes (
                        id TEXT PRIMARY KEY,
                        session_id TEXT NOT NULL,
                        profile_id TEXT NOT NULL DEFAULT 'prisma',
                        level INTEGER NOT NULL,
                        status TEXT NOT NULL DEFAULT 'done',
                        topic TEXT NOT NULL DEFAULT '',
                        decision TEXT NOT NULL DEFAULT 'adopted',
                        parent_id TEXT,
                        start_msg_idx INTEGER NOT NULL DEFAULT 0,
                        end_msg_idx INTEGER NOT NULL DEFAULT 0,
                        keywords_json TEXT NOT NULL DEFAULT '[]',
                        summary_text TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL
                    );
                    CREATE INDEX IF NOT EXISTS idx_mem_nodes_sess_lvl
                        ON memory_nodes (session_id, level, parent_id, created_at);

                    CREATE TABLE IF NOT EXISTS memory_anchors (
                        id TEXT PRIMARY KEY,
                        session_id TEXT NOT NULL,
                        profile_id TEXT NOT NULL DEFAULT 'prisma',
                        title TEXT NOT NULL,
                        content TEXT NOT NULL,
                        keywords_json TEXT NOT NULL DEFAULT '[]',
                        always_on INTEGER NOT NULL DEFAULT 1,
                        active INTEGER NOT NULL DEFAULT 1,
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL
                    );
                    CREATE INDEX IF NOT EXISTS idx_mem_anchors_sess
                        ON memory_anchors (session_id, active, always_on);

                    CREATE TABLE IF NOT EXISTS work_ledger (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        session_id TEXT NOT NULL,
                        kind TEXT NOT NULL,
                        target TEXT NOT NULL,
                        status TEXT NOT NULL DEFAULT 'modified',
                        edit_count INTEGER NOT NULL DEFAULT 1,
                        note TEXT NOT NULL DEFAULT '',
                        updated_at TEXT NOT NULL
                    );
                    CREATE UNIQUE INDEX IF NOT EXISTS idx_work_ledger_sess_kind_target
                        ON work_ledger (session_id, kind, target);
                    """
                )
                # Safe schema migration for existing v101-v104 SQLite DBs
                for _col, _def in (("topic", "TEXT NOT NULL DEFAULT ''"), ("decision", "TEXT NOT NULL DEFAULT 'adopted'")):
                    try:
                        conn.execute(f"ALTER TABLE memory_nodes ADD COLUMN {_col} {_def}")
                    except Exception:
                        pass
                conn.commit()
            finally:
                conn.close()

    def _row_to_node(self, row: sqlite3.Row) -> dict[str, Any]:
        try:
            kws = json.loads(row["keywords_json"] or "[]")
        except Exception:
            kws = []
        return {
            "id": row["id"],
            "session_id": row["session_id"],
            "profile_id": row["profile_id"],
            "level": int(row["level"]),
            "status": row["status"],
            "topic": row["topic"] if "topic" in row.keys() else "",
            "decision": row["decision"] if "decision" in row.keys() else ("active" if row["status"] == "active" else "adopted"),
            "parent_id": row["parent_id"],
            "start_msg_idx": int(row["start_msg_idx"]),
            "end_msg_idx": int(row["end_msg_idx"]),
            "keywords": kws if isinstance(kws, list) else [],
            "summary": row["summary_text"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def _row_to_anchor(self, row: sqlite3.Row) -> dict[str, Any]:
        try:
            kws = json.loads(row["keywords_json"] or "[]")
        except Exception:
            kws = []
        return {
            "id": row["id"],
            "session_id": row["session_id"],
            "profile_id": row["profile_id"],
            "title": row["title"],
            "content": row["content"],
            "keywords": kws if isinstance(kws, list) else [],
            "always_on": bool(row["always_on"]),
            "active": bool(row["active"]),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def list_active_nodes(self, session_id: str, level: int | None = None) -> list[dict[str, Any]]:
        if not session_id:
            return []
        with self._lock:
            conn = self._connect()
            try:
                if level is not None:
                    rows = conn.execute(
                        "SELECT * FROM memory_nodes WHERE session_id = ? AND level = ? AND parent_id IS NULL ORDER BY created_at ASC, rowid ASC",
                        (session_id, int(level)),
                    ).fetchall()
                else:
                    rows = conn.execute(
                        "SELECT * FROM memory_nodes WHERE session_id = ? AND parent_id IS NULL ORDER BY level DESC, created_at ASC, rowid ASC",
                        (session_id,),
                    ).fetchall()
                return [self._row_to_node(r) for r in rows]
            finally:
                conn.close()

    def get_last_compacted_msg_idx(self, session_id: str) -> int:
        """Return the highest 1-based message index already compacted into MemoryPyramid for this session."""
        if not session_id:
            return 0
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute(
                    "SELECT COALESCE(MAX(end_msg_idx), 0) AS mx FROM memory_nodes WHERE session_id = ?",
                    (session_id,),
                ).fetchone()
                return int(row["mx"]) if row and row["mx"] is not None else 0
            finally:
                conn.close()

    def count_archived_nodes(self, session_id: str) -> int:
        if not session_id:
            return 0
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute(
                    "SELECT COUNT(*) AS c FROM memory_nodes WHERE session_id = ? AND parent_id IS NOT NULL",
                    (session_id,),
                ).fetchone()
                return int(row["c"]) if row else 0
            finally:
                conn.close()

    def _insert_node(
        self,
        session_id: str,
        profile_id: str,
        level: int,
        summary: str,
        status: str,
        keywords: list[str],
        start_msg_idx: int,
        end_msg_idx: int,
        prefix: str,
        topic: str = "",
        decision: str = "adopted",
    ) -> dict[str, Any]:
        now = _now_iso()
        node_id = f"{prefix}-{uuid.uuid4().hex[:6].upper()}"
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    """
                    INSERT INTO memory_nodes
                    (id, session_id, profile_id, level, status, topic, decision, parent_id, start_msg_idx, end_msg_idx, keywords_json, summary_text, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, NULL, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        node_id,
                        session_id,
                        profile_id or "prisma",
                        int(level),
                        status,
                        str(topic or "").strip()[:90],
                        decision if decision in ("active", "adopted", "rejected", "idea_only") else "adopted",
                        int(start_msg_idx),
                        int(end_msg_idx),
                        json.dumps(keywords, ensure_ascii=False),
                        summary,
                        now,
                        now,
                    ),
                )
                conn.commit()
            finally:
                conn.close()
        return {
            "id": node_id,
            "session_id": session_id,
            "profile_id": profile_id or "prisma",
            "level": int(level),
            "status": status,
            "topic": str(topic or "").strip()[:90],
            "decision": decision if decision in ("active", "adopted", "rejected", "idea_only") else "adopted",
            "parent_id": None,
            "start_msg_idx": int(start_msg_idx),
            "end_msg_idx": int(end_msg_idx),
            "keywords": keywords,
            "summary": summary,
            "created_at": now,
            "updated_at": now,
        }

