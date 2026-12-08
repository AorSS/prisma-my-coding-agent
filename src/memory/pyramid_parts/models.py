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


def _now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def extract_specific_keywords(text: str, max_kw: int = 8) -> list[str]:
    """Extract specific technical/domain keywords while filtering out generic Thai/English stop-words."""
    low = str(text or "").lower()
    # Capture file paths, identifiers, ports, domains, and meaningful Thai/EN terms
    raw_tokens = re.findall(r"[a-z0-9_./:-]{3,}|[\u0e00-\u0e7f]{3,}", low)
    seen: set[str] = set()
    out: list[str] = []
    for tok in raw_tokens:
        tok = tok.strip(".,:;!?()[]{}\"'`")
        if len(tok) < 3 or tok in STOP_WORDS or tok.isdigit() and len(tok) < 4:
            continue
        if tok not in seen:
            seen.add(tok)
            out.append(tok)
        if len(out) >= max_kw:
            break
    return out


def _parse_json_summary(raw_text: str, fallback_text: str, fallback_kws: list[str]) -> dict[str, Any]:
    """Safely parse LLM JSON output with deterministic fallback."""
    s = str(raw_text or "").strip()
    if s.startswith("```"):
        s = re.sub(r"^```(?:json)?\s*", "", s)
        s = re.sub(r"\s*```$", "", s)
    m = re.search(r"\{[\s\S]*\}", s)
    if m:
        try:
            obj = json.loads(m.group(0))
            if isinstance(obj, dict) and str(obj.get("summary") or "").strip():
                kws = obj.get("keywords") or []
                if isinstance(kws, str):
                    kws = [k.strip() for k in kws.split(",") if k.strip()]
                clean_kws = [
                    str(k).strip().lower()
                    for k in kws
                    if str(k).strip() and str(k).strip().lower() not in STOP_WORDS
                ][:10]
                status = str(obj.get("status") or "done").strip().lower()
                if status not in ("active", "done"):
                    status = "done"
                dec = str(obj.get("decision") or ("active" if status == "active" else "adopted")).strip().lower()
                if dec not in ("active", "adopted", "rejected", "idea_only"):
                    dec = "active" if status == "active" else "adopted"
                return {
                    "topic": str(obj.get("topic") or "").strip()[:90],
                    "decision": dec,
                    "summary": str(obj.get("summary") or "").strip()[:1800],
                    "status": status,
                    "keywords": clean_kws or fallback_kws,
                    "anchor": str(obj.get("anchor") or "").strip()[:240],
                }
        except Exception:
            pass
    # Fallback: use raw text if non-empty and not an error, else deterministic fallback
    cleaned = s.strip()[:1200] if s and len(s) > 12 else fallback_text
    return {
        "summary": cleaned,
        "status": "done",
        "keywords": fallback_kws,
        "anchor": "",
    }


def _parse_l1_episodes_json(raw_text: str, fallback_text: str, fallback_kws: list[str]) -> list[dict[str, Any]]:
    """Parse multi-topic episodes[] JSON from L1 compressor, falling back cleanly to single episode."""
    s = str(raw_text or "").strip()
    if s.startswith("```"):
        s = re.sub(r"^```(?:json)?\s*", "", s)
        s = re.sub(r"\s*```$", "", s)
    m = re.search(r"\{[\s\S]*\}", s)
    if m:
        try:
            obj = json.loads(m.group(0))
            if isinstance(obj, dict) and isinstance(obj.get("episodes"), list):
                out: list[dict[str, Any]] = []
                for ep in obj["episodes"][:2]:
                    if isinstance(ep, dict) and str(ep.get("summary") or "").strip():
                        kws = ep.get("keywords") or []
                        if isinstance(kws, str):
                            kws = [k.strip() for k in kws.split(",") if k.strip()]
                        clean_kws = [str(k).strip().lower() for k in kws if str(k).strip() and str(k).strip().lower() not in STOP_WORDS][:10]
                        st = str(ep.get("status") or "done").strip().lower()
                        dec = str(ep.get("decision") or ("active" if st == "active" else "adopted")).strip().lower()
                        if dec not in ("active", "adopted", "rejected", "idea_only"):
                            dec = "active" if st == "active" else "adopted"
                        out.append({
                            "topic": str(ep.get("topic") or "").strip()[:90],
                            "decision": dec,
                            "summary": str(ep.get("summary") or "").strip()[:1800],
                            "status": st if st in ("active", "done") else "done",
                            "keywords": clean_kws or fallback_kws,
                            "anchor": str(ep.get("anchor") or "").strip()[:240],
                        })
                if out:
                    return out
        except Exception:
            pass
    return [_parse_json_summary(raw_text, fallback_text, fallback_kws)]


def _fallback_episode_summary(msgs: list[dict[str, Any]]) -> str:
    parts: list[str] = []
    for m in msgs[-6:]:
        role = m.get("role", "")
        if role not in ("user", "assistant"):
            continue
        c = str(m.get("content") or "").strip().replace("\n", " ")[:180]
        if c:
            parts.append(f"[{role}] {c}")
    return " | ".join(parts) if parts else f"สรุปบทสนทนา {len(msgs)} ข้อความ"

