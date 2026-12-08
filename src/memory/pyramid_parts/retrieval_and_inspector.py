"""Modular mixin part 04 for MemoryPyramidManager."""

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


class MemoryPyramidManagerMixin04:
    def match_keyword_triggers(
        self,
        session_id: str,
        user_query: str,
        top_k: int = 3,
    ) -> list[dict[str, Any]]:
        """Fire archived L4 nodes or cue-only Anchors ONLY when a specific trigger keyword matches."""
        if not session_id or not user_query:
            return []
        q_kws = set(extract_specific_keywords(user_query, max_kw=12))
        if not q_kws:
            return []

        hits: list[tuple[int, dict[str, Any]]] = []
        with self._lock:
            conn = self._connect()
            try:
                # 1. Cue-dependent Anchors (always_on=0)
                a_rows = conn.execute(
                    "SELECT * FROM memory_anchors WHERE session_id = ? AND active = 1 AND always_on = 0",
                    (session_id,),
                ).fetchall()
                for r in a_rows:
                    anc = self._row_to_anchor(r)
                    akws = {k.lower() for k in anc["keywords"]}
                    overlap = q_kws & akws
                    if overlap:
                        hits.append((len(overlap) * 3, {"kind": "anchor", "id": anc["id"], "matched": sorted(overlap), "text": f"{anc['title']}: {anc['content']}"}))

                # 2. Archived L4 Vault nodes (parent_id IS NOT NULL)
                n_rows = conn.execute(
                    "SELECT * FROM memory_nodes WHERE session_id = ? AND parent_id IS NOT NULL ORDER BY created_at DESC LIMIT 80",
                    (session_id,),
                ).fetchall()
                for r in n_rows:
                    node = self._row_to_node(r)
                    nkws = {k.lower() for k in node["keywords"]}
                    overlap = q_kws & nkws
                    if overlap:
                        hits.append(
                            (
                                len(overlap) * 2,
                                {
                                    "kind": f"L{node['level']}_archive",
                                    "id": node["id"],
                                    "matched": sorted(overlap),
                                    "msg_range": f"#{node['start_msg_idx']}-#{node['end_msg_idx']}",
                                    "text": node["summary"],
                                },
                            )
                        )
            finally:
                conn.close()

        hits.sort(key=lambda x: x[0], reverse=True)
        return [h[1] for h in hits[:top_k]]

    def render_prompt_memory_block(
        self,
        session_id: str,
        latest_user_query: str = "",
    ) -> str:
        """Render <PINNED_ANCHORS> + <MEMORY_PYRAMID> (L3->L2->L1) + <TRIGGERED_MEMORIES> for System Prompt."""
        if not session_id:
            return ""
        anchors = self.list_anchors(session_id, always_on_only=True)
        l3_nodes = self.list_active_nodes(session_id, level=3)
        l2_nodes = self.list_active_nodes(session_id, level=2)
        l1_nodes = self.list_active_nodes(session_id, level=1)
        triggered = self.match_keyword_triggers(session_id, latest_user_query, top_k=3)

        if not (anchors or l3_nodes or l2_nodes or l1_nodes or triggered):
            return ""

        blocks: list[str] = []
        if anchors:
            lines = ["<PINNED_ANCHORS> (หมุดเหตุการณ์สำคัญและข้อตกลงถาวร — หากผู้ใช้เปลี่ยนใจ/แก้ไขใหม่ในแชทสด L0 ให้ยึดคำสั่งล่าสุดและเรียก unpin_memory_anchor ถอดหมุดเก่าออก):"]
            for a in anchors:
                kw_s = f" [kw: {', '.join(a['keywords'][:4])}]" if a["keywords"] else ""
                lines.append(f"- ★ [{a['id']}] {a['content']}{kw_s}")
            lines.append("</PINNED_ANCHORS>")
            blocks.append("\n".join(lines))

        if l3_nodes or l2_nodes or l1_nodes:
            lines = [
                "<MEMORY_PYRAMID> (ความจำต่อเนื่องจากอดีต -> ปัจจุบัน — กฎลำดับความจริง [STRICT_RECENCY_PRECEDENCE]: หากข้อมูลในแชทสด L0 หรือการ์ดที่มีเลข msg # สูงกว่า ขัดแย้ง/แก้ไขข้อมูลเก่าใน L1/L2/L3 ให้ยึดข้อมูลที่ใหม่กว่าเป็นความจริงเดียวและถือว่าข้อมูลเก่าถูกยกเลิกทันที; ห้ามตอบทวนสรุปหรือรันงาน DONE ซ้ำ; เรียก recall_chat_history เพื่อดูต้นฉบับ L4 หรือ curate_memory_pyramid เพื่อจัดกลุ่มเอง):"
            ]
            for n in l3_nodes:
                lines.append(f"- [L3 ภาพรวม | {n['id']} | msg #{n['start_msg_idx']}-#{n['end_msg_idx']}] {n['summary']}")
            _dec_map = {
                "adopted": "เลือกใช้จริง",
                "rejected": "ปัดตก/ห้ามนำมาปน",
                "idea_only": "ไอเดียเปรียบเทียบ",
                "active": "กำลังคุย",
            }
            for n in l2_nodes:
                t_s = f" | แนวคิด: {n['topic']}" if n.get("topic") else ""
                d_s = _dec_map.get(n.get("decision", "adopted"), "เลือกใช้จริง")
                lines.append(f"- [L2 บทสรุป | {n['id']}{t_s} | {d_s} | msg #{n['start_msg_idx']}-#{n['end_msg_idx']}] {n['summary']}")
            for n in l1_nodes:
                t_s = f" | แนวคิด: {n['topic']}" if n.get("topic") else ""
                d_s = _dec_map.get(n.get("decision", "active" if n["status"] == "active" else "adopted"), "เลือกใช้จริง")
                kw_s = f" (kw: {', '.join(n['keywords'][:4])})" if n["keywords"] else ""
                lines.append(f"- [L1 รายตอน | {n['id']}{t_s} | {d_s} | msg #{n['start_msg_idx']}-#{n['end_msg_idx']}]{kw_s} {n['summary']}")
            lines.append("</MEMORY_PYRAMID>")
            blocks.append("\n".join(lines))

        if triggered:
            lines = ["<TRIGGERED_MEMORIES> (ความจำเก่าในคลัง L4 ที่ตรงกับคีย์เวิร์ดในคำถามล่าสุด — ใช้อ้างอิงเสริมเท่านั้น):"]
            for t in triggered:
                lines.append(f"- [{t['id']} | kw: {', '.join(t['matched'])}] {t['text']}")
            lines.append("</TRIGGERED_MEMORIES>")
            blocks.append("\n".join(lines))

        return "\n\n".join(blocks)

    def get_node_with_children(self, node_id: str) -> dict[str, Any] | None:
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute("SELECT * FROM memory_nodes WHERE id = ?", (node_id,)).fetchone()
                if not row:
                    return None
                node = self._row_to_node(row)
                c_rows = conn.execute(
                    "SELECT * FROM memory_nodes WHERE parent_id = ? ORDER BY created_at ASC",
                    (node_id,),
                ).fetchall()
                node["children"] = [self._row_to_node(cr) for cr in c_rows]
                return node
            finally:
                conn.close()

    def get_inspector_snapshot(
        self,
        session_id: str,
        l0_count: int = 0,
        raw_total: int = 0,
        token_usage: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Return full JSON snapshot for Web UI Inspector Drawer & /context slash command."""
        l1 = self.list_active_nodes(session_id, level=1)
        l2 = self.list_active_nodes(session_id, level=2)
        l3 = self.list_active_nodes(session_id, level=3)
        anchors = self.list_anchors(session_id, always_on_only=False)
        l4_archived = self.count_archived_nodes(session_id)
        return {
            "session_id": session_id,
            "limits": {
                "l0_keep": L0_DEFAULT_KEEP,
                "l1_max": L1_MAX_ACTIVE,
                "l2_max": L2_MAX_ACTIVE,
                "l3_max": L3_MAX_ACTIVE,
            },
            "counts": {
                "l0_recent": l0_count,
                "l1_active": len(l1),
                "l2_active": len(l2),
                "l3_active": len(l3),
                "l4_archived_nodes": l4_archived,
                "l4_raw_messages": raw_total,
                "anchors": len(anchors),
            },
            "anchors": anchors,
            "l3": l3,
            "l2": l2,
            "l1": l1,
            "token_usage": token_usage or {},
        }

    def ai_close_episode(
        self,
        session_id: str,
        profile_id: str,
        summary: str,
        keywords: list[str] | None = None,
        status: str = "done",
        start_msg_idx: int = 0,
        end_msg_idx: int = 0,
        anchor: str = "",
        summarize_fn: Callable[[str], str] | None = None,
        topic: str = "",
        decision: str = "adopted",
    ) -> dict[str, Any]:
        """AI manually closes a finished topic into a clean semantic L1 Episode card."""
        clean_sum = str(summary or "").strip()[:1800]
        kws = [str(k).strip().lower() for k in (keywords or []) if str(k).strip()] or extract_specific_keywords(clean_sum, max_kw=6)
        st = status if status in ("active", "done") else "done"
        node = self._insert_node(
            session_id=session_id,
            profile_id=profile_id,
            level=1,
            summary=clean_sum,
            status=st,
            keywords=kws,
            start_msg_idx=start_msg_idx,
            end_msg_idx=end_msg_idx,
            prefix="EP",
            topic=topic,
            decision=decision,
        )
        if anchor and str(anchor).strip():
            self.pin_anchor(session_id, profile_id, title=str(anchor).strip()[:48], content=str(anchor).strip(), keywords=kws, always_on=True)
        # Auto-cascade if active L1 exceeds L1_MAX_ACTIVE (6)
        if len(self.list_active_nodes(session_id, level=1)) > L1_MAX_ACTIVE:
            self._cascade_overflow(session_id, profile_id, summarize_fn=summarize_fn)
        return node

