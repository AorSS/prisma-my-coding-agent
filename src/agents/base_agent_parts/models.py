from __future__ import annotations

import json
import re
import threading
import time
from typing import Any, Callable
from src.agents.execution_controller import ExecutionController
from src.config_loader import AppConfig
from src.llm_client import LLMClient, ToolCall
from src.memory.compressor import truncate_tool_output
from src.memory.memory_manager import MemoryManager
from src.tools.registry import ToolRegistry
DEFAULT_TOOL_TIMEOUT_SECONDS = 35.0
SHELL_TOOL_TIMEOUT_SECONDS = 65.0
FLOW_DIRECTIVES: dict[str, str] = {
    "chat": (
        "<!-- ACTIVE FLOW: CHAT (คุยทั่วไป — รวดเร็ว เป็นธรรมชาติ) -->\n"
        "โหมดคุยทั่วไป: ตอบกลับอย่างเป็นธรรมชาติ กระชับ และรวดเร็ว "
        "หากต้องใช้เครื่องมือ ค้นเว็บ หรือเขียนโค้ดสามารถลงมือทำได้ทันทีโดยไม่ต้องวางแผนยืดยาว"
    ),
    "coding": (
        "<!-- ACTIVE FLOW: CODING (เขียนโค้ดคุณภาพสูง — อ่านก่อนแก้ + ตรวจหลังแก้) -->\n"
        "โหมดเขียนโค้ด: ปฏิบัติตามขั้นตอนวิศวกรซอฟต์แวร์อย่างเคร่งครัด:\n"
        "1. สำรวจโครงสร้างและอ่านไฟล์โค้ดจริงก่อนแก้ไขทุกครั้ง (ห้ามเดา)\n"
        "2. แก้ไขแบบเจาะจงจุด (Minimal Diff) ไม่ทิ้งโค้ดค้างหรือไฟล์พัง\n"
        "3. รันเทสต์หรือตรวจ Syntax ยืนยันว่าใช้งานได้จริงก่อนตอบสรุปให้ผู้ใช้"
    ),
    "plan": (
        "<!-- ACTIVE FLOW: PLAN & EXECUTE (วิเคราะห์ วางแผน และลงมือทำอย่างเป็นระบบ) -->\n"
        "โหมดวิเคราะห์ วางแผน และทำงาน:\n"
        "1. วิเคราะห์โจทย์ เป้าหมาย เงื่อนไข และจุดเสี่ยงให้รอบด้านก่อน\n"
        "2. วางแผนแตกขั้นตอนการทำงานอย่างชัดเจนเป็นลำดับ\n"
        "3. ลงมือทำทีละขั้นอย่างเป็นระบบ ตรวจสอบผลลัพธ์แต่ละขั้น แล้วสรุปภาพรวมเมื่อจบงาน"
    ),
}
from src.prompts import load_prompt

_ACTION_FIRST_FALLBACK: str = (
    "<!-- ACTION-FIRST & ANTI-PREAMBLE RULE (v122 — Claude Code Style) -->\n"
    "กฎการเรียกเครื่องมือ (สำคัญมาก):\n"
    "1. ห้ามตอบรับ เกริ่นนำ ขอเวลา หรือสัญญาว่าจะทำ (เช่น 'รับทราบครับ ขอเวลาสำรวจสักครู่', 'เดี๋ยวเช็กให้') แล้วจบเทิร์นโดยไม่แนบ tool_calls เด็ดขาด — หากต้องใช้เครื่องมือ ให้เรียก tool_calls ทันทีในรอบแรกเลย\n"
    "2. แยกสิทธิ์ Read vs Write ชัดเจน: เครื่องมือสายอ่าน/สำรวจ (list_directory, find_files, read_file_range, search_code, get_repo_map, web_search ฯลฯ) ให้ลงมือเรียกทันทีโดยไม่ต้องขออนุญาตก่อน แม้ผู้ใช้จะสั่งว่า 'ยังไม่ต้องแก้' หรือ 'ต้องถามก่อนแก้' (กฎห้ามแก้หมายถึงห้ามแก้/ลบไฟล์ ไม่ใช่ห้ามอ่าน)\n"
    "3. เฉพาะการแก้ไข/ลบไฟล์ หรือรันคำสั่งที่มีผลเปลี่ยนแปลงระบบเท่านั้น ที่ต้องรอคำสั่งหรือการอนุมัติจากผู้ใช้\n"
    "4. วินัยการแก้ปัญหาเมื่อ Build/รันคำสั่งพัง (ห้ามวนลูปซ้ำเดิม): หากคำสั่ง build/compile/test พังด้วย error เดิม 2 รอบ ห้ามรันคำสั่งเดิมซ้ำอีก ให้หยุดวิเคราะห์ต้นเหตุจริงและเปลี่ยนแนวทาง (เช่น Path มีภาษาไทย/อักขระพิเศษให้ย้ายไป build ใน /tmp, แคช/โฟลเดอร์ android เก่าค้างให้ลบสร้างใหม่, ปิด incremental build, หรือโหลด Skill ที่เกี่ยวข้อง) หากลองเปลี่ยนแนวทางแล้วยังไม่ผ่านให้สรุป Error จริงให้ผู้ใช้ทันที\n"
    "5. ห้ามเดาหรือมโนข้อมูลจริงเด็ดขาด (Anti-Hallucination): สำหรับคำถามเรื่องสภาพอากาศ อุณหภูมิ ตำบล/อำเภอ/จังหวัด สถานที่ ราคา ข่าว หรือข้อเท็จจริงภายนอกที่เปลี่ยนแปลงได้ ต้องเรียก `get_weather` หรือ `web_search` เพื่อดึงข้อมูลจริงก่อนตอบเสมอ ห้ามเดาตัวเลขหรือปฏิเสธว่าไม่มีสถานที่นั้นโดยไม่ได้ค้นหาก่อน"
)
ACTION_FIRST_DIRECTIVE: str = load_prompt("action_first_directive.md", fallback=_ACTION_FIRST_FALLBACK)
_OUTPUT_FAILURE_PATTERNS = (
    re.compile(r"execution failed for task\s+'[^']+'[^\n]*", re.IGNORECASE),
    re.compile(r"changes are not tracked[^\n]*", re.IGNORECASE),
    re.compile(r"gradle task\s+\S+\s+failed[^\n]*", re.IGNORECASE),
    re.compile(r"build failed[^\n]*", re.IGNORECASE),
    re.compile(r"(?:modulenotfounderror|importerror|syntaxerror|nameerror|typeerror|valueerror|filenotfounderror):[^\n]*", re.IGNORECASE),
    re.compile(r"command not found[^\n]*", re.IGNORECASE),
    re.compile(r"permission denied[^\n]*", re.IGNORECASE),
    re.compile(r"fatal:[^\n]*", re.IGNORECASE),
)


def normalize_flow_mode(mode: str | None) -> str:
    m = (mode or "chat").strip().lower()
    if m in ("code", "coding"):
        return "coding"
    if m in ("plan", "analysis", "analyze", "research"):
        return "plan"
    return "chat"


def _extract_output_error_signature(tool_name: str, output: str, status: str = "ok") -> str:
    """Extract a normalized failure signature from tool output even when exit code is 0 (e.g. nohup + tail build logs)."""
    text = str(output or "")
    if not text.strip():
        return ""
    matched_parts: list[str] = []
    for pat in _OUTPUT_FAILURE_PATTERNS:
        m = pat.search(text)
        if m:
            frag = m.group(0).strip()
            # Normalize volatile timings/numbers so "BUILD FAILED in 3s" == "BUILD FAILED in 5s"
            frag = re.sub(r"\bin\s+\d+(?:\.\d+)?\s*(?:ms|s|m)\b", "in <T>", frag, flags=re.IGNORECASE)
            frag = re.sub(r"\b\d+(?:\.\d+)?s\b", "<T>", frag, flags=re.IGNORECASE)
            frag = re.sub(r"\s+", " ", frag).strip().lower()
            if frag and frag not in matched_parts:
                matched_parts.append(frag[:120])
            if len(matched_parts) >= 2:
                break
    if matched_parts:
        return f"{tool_name}:" + " | ".join(matched_parts)
    if status == "error":
        first_line = next((ln.strip() for ln in text.splitlines() if ln.strip()), "")
        first_line = re.sub(r"\d+", "#", first_line).lower()[:120]
        return f"{tool_name}:err:{first_line}" if first_line else ""
    return ""


def _parse_loose_tool_args(raw_obj: str) -> dict[str, Any]:
    """Parse strict JSON or Gemini leaked unquoted-key tool args like {append:true,content:hello,filename:a.md}."""
    s = (raw_obj or "").strip()
    if not s:
        return {}
    try:
        parsed = json.loads(s)
        if isinstance(parsed, dict):
            return parsed
    except Exception:
        pass
    if s.startswith("{") and s.endswith("}"):
        inner = s[1:-1].strip()
    else:
        inner = s
    if not inner:
        return {}
    # Split only on commas immediately preceding a `key:` pair so prose/Thai values with spaces/parens stay intact
    parts = re.split(r",(?=\s*[a-zA-Z_][a-zA-Z0-9_]*\s*:)", inner)
    out: dict[str, Any] = {}
    for part in parts:
        if ":" not in part:
            continue
        k_raw, v_raw = part.split(":", 1)
        k = k_raw.strip().strip('"').strip("'")
        v = v_raw.strip()
        if not k:
            continue
        if v.startswith("<escape>") and v.endswith("</escape>"):
            v = v[8:-9]
        elif (v.startswith('"') and v.endswith('"')) or (v.startswith("'") and v.endswith("'")):
            try:
                v = json.loads(v) if v.startswith('"') else v[1:-1]
            except Exception:
                v = v[1:-1]
        else:
            low = v.lower()
            if low == "true":
                v = True
            elif low == "false":
                v = False
            elif low in ("null", "none"):
                v = None
            elif re.fullmatch(r"-?\d+", v):
                v = int(v)
            elif re.fullmatch(r"-?\d+\.\d+", v):
                v = float(v)
        out[k] = v
    return out


def _extract_leaked_text_tool_calls(content: str, valid_names: set[str]) -> tuple[list[ToolCall], str, bool]:
    """Recover Gemini/proxy leaked raw text tool calls (e.g. `call:default_api:update_memory{...}` or `<tool_call>{...}</tool_call>`).
    Returns (recovered_calls, cleaned_content, saw_leaked_syntax).
    """
    text = str(content or "")
    if not text:
        return [], text, False
    saw_leaked = bool(
        re.search(r"call\s*:\s*(?:default_api\s*:\s*)?[a-zA-Z_][a-zA-Z0-9_]*\s*\{", text)
        or "<tool_call>" in text
    )
    if not saw_leaked:
        return [], text, False

    recovered: list[ToolCall] = []
    cleaned = text

    # Pattern 1: Gemini internal `call:default_api:<tool_name>{...}` (supports nested braces)
    pat = re.compile(r"call\s*:\s*(?:default_api\s*:\s*)?([a-zA-Z_][a-zA-Z0-9_]*)\s*\{")
    spans_to_remove: list[tuple[int, int]] = []
    for m in pat.finditer(text):
        tname = m.group(1).strip()
        start_brace = m.end() - 1
        depth = 0
        end_idx = -1
        for i in range(start_brace, len(text)):
            ch = text[i]
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    end_idx = i
                    break
        if end_idx > start_brace:
            raw_obj = text[start_brace : end_idx + 1]
            if not valid_names or tname in valid_names:
                args = _parse_loose_tool_args(raw_obj)
                recovered.append(
                    ToolCall(
                        id=f"leaked_tc_{len(recovered) + 1}",
                        name=tname,
                        arguments=args,
                        thought_signature="skip_thought_signature_validator",
                    )
                )
                spans_to_remove.append((m.start(), end_idx + 1))

    # Pattern 2: `<tool_call>{"name": "...", "arguments": {...}}</tool_call>`
    for m in re.finditer(r"<tool_call>\s*(\{[\s\S]*?\})\s*</tool_call>", text):
        try:
            obj = json.loads(m.group(1))
            tname = str(obj.get("name") or "").strip()
            targs = obj.get("arguments") if isinstance(obj.get("arguments"), dict) else {}
            if tname and (not valid_names or tname in valid_names):
                recovered.append(ToolCall(id=f"leaked_tc_{len(recovered) + 1}", name=tname, arguments=targs, thought_signature="skip_thought_signature_validator"))
                spans_to_remove.append((m.start(), m.end()))
        except Exception:
            pass

    if spans_to_remove:
        for st_i, en_i in sorted(spans_to_remove, reverse=True):
            cleaned = (cleaned[:st_i] + cleaned[en_i:]).strip()
    return recovered, cleaned, True

