"""Modular mixin part 03 for MemoryPyramidManager."""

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
- ข้ามคำรับคำหรือคำสั้นๆ ที่ไม่มีสาระสำคัญ (เช่น ครับ, ค่ะ, โอเค, อ๋อ, เข้าใจแล้ว) และเก็บเฉพาะเป้าหมาย ข้อสรุป ไฟล์/ตัวเลขสำคัญ และงานที่ยังค้างอยู่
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


class MemoryPyramidManagerMixin03:
    def compact_slice_into_pyramid(
        self,
        session_id: str,
        profile_id: str,
        old_messages: list[dict[str, Any]],
        start_msg_idx: int,
        end_msg_idx: int,
        summarize_fn: Callable[[str], str] | None = None,
    ) -> dict[str, Any]:
        """v106 Single-Shot Unified Compaction: compacts L0->L1 and any overflowing L1->L2 / L2->L3 in STRICTLY 1 LLM request max!"""
        if not session_id or not old_messages:
            return {"created_l1": None, "cascaded_l2": [], "cascaded_l3": []}

        fresh_msgs = [
            m
            for m in old_messages
            if not m.get("_is_rolling_summary")
            and not str(m.get("content") or "").lstrip().startswith("## Compressed Context Summary")
        ]
        if not fresh_msgs:
            return {"created_l1": None, "cascaded_l2": [], "cascaded_l3": []}

        raw_lines: list[str] = []
        for m in fresh_msgs:
            if m.get("role") not in ("user", "assistant"):
                continue
            c_txt = str(m.get("content") or "")[:900]
            rc_txt = str(m.get("_work_receipt") or "").strip()
            if rc_txt:
                c_txt = f"{c_txt} [Tools: {rc_txt[:280]}]".strip()
            raw_lines.append(f"[{m.get('role', 'user')}] {c_txt}")
        raw_blob = "\n".join(raw_lines)
        fb_kws = extract_specific_keywords(raw_blob, max_kw=6)
        fb_sum = _fallback_episode_summary(fresh_msgs)

        # Pre-calculate BEFORE calling LLM whether L1->L2 and/or L2->L3 will cascade
        active_l1_before = self.list_active_nodes(session_id, level=1)
        active_l2_before = self.list_active_nodes(session_id, level=2)
        existing_l3_before = self.list_active_nodes(session_id, level=3)

        need_l2 = len(active_l1_before) >= L1_MAX_ACTIVE
        l1_batch = active_l1_before[:L1_MERGE_BATCH] if need_l2 else []
        need_l3 = need_l2 and (len(active_l2_before) >= L2_MAX_ACTIVE)
        l2_batch = active_l2_before[:L2_MERGE_BATCH] if need_l3 else []

        # Build ONE single unified prompt covering L1 (+ L2 if needed + L3 if needed)
        prompt_sections = [
            L1_SUMMARY_PROMPT,
            f"---\n[ส่วนที่ 1: บทสนทนาช่วงข้อความ #{start_msg_idx}-#{end_msg_idx} สำหรับสร้าง episodes (L1)]:\n{raw_blob[:10000]}",
        ]
        if need_l2:
            l1_txt = "\n".join(
                f"- [{n['id']} | topic={n.get('topic') or '-'} | decision={n.get('decision') or 'adopted'} | msg #{n['start_msg_idx']}-#{n['end_msg_idx']}] {n['summary']}"
                for n in l1_batch
            )
            prompt_sections.append(
                "---\n[ส่วนที่ 2: การ์ด L1 เก่าที่ต้องรวบขึ้น L2 พร้อมกันใน JSON เดียวนี้ "
                "(ให้เพิ่มคีย์ \"l2_chapter\": {\"topic\": \"...\", \"decision\": \"adopted|active|rejected|idea_only\", \"summary\": \"...\", \"keywords\": [...]}) "
                "— ห้ามนำแนวคิด rejected มาปนเป็นแนวคิดใช้งานจริง]:\n" + l1_txt
            )
        if need_l3:
            l3_parts = [f"[ภาพรวมเดิม {ov['id']}]: {ov['summary']}" for ov in existing_l3_before] + [
                f"[{n['id']} | msg #{n['start_msg_idx']}-#{n['end_msg_idx']}]: {n['summary']}" for n in l2_batch
            ]
            prompt_sections.append(
                "---\n[ส่วนที่ 3: ภาพรวมเดิม + บท L2 เก่าที่ต้องรวบเข้า L3 พร้อมกันใน JSON เดียวนี้ "
                "(ให้เพิ่มคีย์ \"l3_overview\": {\"summary\": \"ภาพรวมใหญ่ไม่เกิน 6 ประโยค\", \"keywords\": [...]})]:\n"
                + "\n".join(l3_parts)
            )

        raw_llm_resp = ""
        if summarize_fn is not None:
            try:
                raw_llm_resp = str(summarize_fn("\n\n".join(prompt_sections)) or "")
            except Exception:
                raw_llm_resp = ""

        # Parse ONE JSON response for all requested tiers
        parsed_obj: dict[str, Any] = {}
        if raw_llm_resp:
            s_clean = raw_llm_resp.strip()
            if s_clean.startswith("```"):
                s_clean = re.sub(r"^```(?:json)?\s*", "", s_clean)
                s_clean = re.sub(r"\s*```$", "", s_clean)
            m_obj = re.search(r"\{[\s\S]*\}", s_clean)
            if m_obj:
                try:
                    cand = json.loads(m_obj.group(0))
                    if isinstance(cand, dict):
                        parsed_obj = cand
                except Exception:
                    parsed_obj = {}

        episodes_parsed = _parse_l1_episodes_json(raw_llm_resp, fb_sum, fb_kws) if raw_llm_resp else [
            {"topic": "", "decision": "adopted", "summary": fb_sum, "status": "done", "keywords": fb_kws, "anchor": ""}
        ]

        l1_node = None
        for ep in episodes_parsed:
            l1_node = self._insert_node(
                session_id=session_id,
                profile_id=profile_id,
                level=1,
                summary=ep["summary"],
                status=ep["status"],
                keywords=ep["keywords"],
                start_msg_idx=start_msg_idx,
                end_msg_idx=end_msg_idx,
                prefix="EP",
                topic=ep.get("topic", ""),
                decision=ep.get("decision", "adopted"),
            )
            if ep.get("anchor"):
                self.pin_anchor(
                    session_id=session_id,
                    profile_id=profile_id,
                    title=ep["anchor"][:48],
                    content=ep["anchor"],
                    keywords=ep["keywords"],
                    always_on=True,
                )

        cascaded_l2: list[dict[str, Any]] = []
        if need_l2 and l1_batch:
            merged_kws = list(dict.fromkeys(k for n in l1_batch for k in n["keywords"]))[:8]
            fb_l2 = " / ".join(n["summary"][:160] for n in l1_batch)
            l2_raw = parsed_obj.get("l2_chapter")
            if isinstance(l2_raw, dict) and str(l2_raw.get("summary") or "").strip():
                l2_p = _parse_json_summary(json.dumps(l2_raw, ensure_ascii=False), fb_l2, merged_kws)
            else:
                l2_p = {"topic": "", "decision": "adopted", "summary": fb_l2, "status": "done", "keywords": merged_kws}
            l2_node = self._insert_node(
                session_id=session_id,
                profile_id=profile_id,
                level=2,
                summary=l2_p["summary"],
                status="done",
                keywords=l2_p["keywords"],
                start_msg_idx=l1_batch[0]["start_msg_idx"],
                end_msg_idx=l1_batch[-1]["end_msg_idx"],
                prefix="CH",
                topic=l2_p.get("topic", ""),
                decision=l2_p.get("decision", "adopted"),
            )
            self._archive_children([n["id"] for n in l1_batch], l2_node["id"])
            cascaded_l2.append(l2_node)

        cascaded_l3: list[dict[str, Any]] = []
        if need_l3 and l2_batch:
            all_prev = existing_l3_before + l2_batch
            merged_kws_l3 = list(dict.fromkeys(k for n in all_prev for k in n["keywords"]))[:8]
            fb_l3 = " | ".join(n["summary"][:180] for n in all_prev)
            l3_raw = parsed_obj.get("l3_overview")
            if isinstance(l3_raw, dict) and str(l3_raw.get("summary") or "").strip():
                l3_p = _parse_json_summary(json.dumps(l3_raw, ensure_ascii=False), fb_l3, merged_kws_l3)
            else:
                l3_p = {"topic": "", "decision": "adopted", "summary": fb_l3, "status": "done", "keywords": merged_kws_l3}
            l3_node = self._insert_node(
                session_id=session_id,
                profile_id=profile_id,
                level=3,
                summary=l3_p["summary"],
                status="done",
                keywords=l3_p["keywords"],
                start_msg_idx=min(n["start_msg_idx"] for n in all_prev),
                end_msg_idx=max(n["end_msg_idx"] for n in all_prev),
                prefix="OV",
            )
            self._archive_children([n["id"] for n in all_prev], l3_node["id"])
            cascaded_l3.append(l3_node)

        # Safety bound without any extra LLM calls if 2 episodes were emitted simultaneously
        if len(self.list_active_nodes(session_id, level=1)) > L1_MAX_ACTIVE or len(self.list_active_nodes(session_id, level=2)) > L2_MAX_ACTIVE:
            self._cascade_overflow(session_id, profile_id, summarize_fn=None)

        return {"created_l1": l1_node, "cascaded_l2": cascaded_l2, "cascaded_l3": cascaded_l3}

