"""Modular mixin part 02 for BaseAgent."""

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
ACTION_FIRST_DIRECTIVE: str = (
    "<!-- ACTION-FIRST & ANTI-PREAMBLE RULE (v122 — Claude Code Style) -->\n"
    "กฎการเรียกเครื่องมือ (สำคัญมาก):\n"
    "1. ห้ามตอบรับ เกริ่นนำ ขอเวลา หรือสัญญาว่าจะทำ (เช่น 'รับทราบครับ ขอเวลาสำรวจสักครู่', 'เดี๋ยวเช็กให้') แล้วจบเทิร์นโดยไม่แนบ tool_calls เด็ดขาด — หากต้องใช้เครื่องมือ ให้เรียก tool_calls ทันทีในรอบแรกเลย\n"
    "2. แยกสิทธิ์ Read vs Write ชัดเจน: เครื่องมือสายอ่าน/สำรวจ (list_directory, find_files, read_file_range, search_code, get_repo_map, web_search ฯลฯ) ให้ลงมือเรียกทันทีโดยไม่ต้องขออนุญาตก่อน แม้ผู้ใช้จะสั่งว่า 'ยังไม่ต้องแก้' หรือ 'ต้องถามก่อนแก้' (กฎห้ามแก้หมายถึงห้ามแก้/ลบไฟล์ ไม่ใช่ห้ามอ่าน)\n"
    "3. เฉพาะการแก้ไข/ลบไฟล์ หรือรันคำสั่งที่มีผลเปลี่ยนแปลงระบบเท่านั้น ที่ต้องรอคำสั่งหรือการอนุมัติจากผู้ใช้\n"
    "4. วินัยการแก้ปัญหาเมื่อ Build/รันคำสั่งพัง (ห้ามวนลูปซ้ำเดิม): หากคำสั่ง build/compile/test พังด้วย error เดิม 2 รอบ ห้ามรันคำสั่งเดิมซ้ำอีก ให้หยุดวิเคราะห์ต้นเหตุจริงและเปลี่ยนแนวทาง (เช่น Path มีภาษาไทย/อักขระพิเศษให้ย้ายไป build ใน /tmp, แคช/โฟลเดอร์ android เก่าค้างให้ลบสร้างใหม่, ปิด incremental build, หรือโหลด Skill ที่เกี่ยวข้อง) หากลองเปลี่ยนแนวทางแล้วยังไม่ผ่านให้สรุป Error จริงให้ผู้ใช้ทันที\n"
    "5. ห้ามเดาหรือมโนข้อมูลจริงเด็ดขาด (Anti-Hallucination): สำหรับคำถามเรื่องสภาพอากาศ อุณหภูมิ ตำบล/อำเภอ/จังหวัด สถานที่ ราคา ข่าว หรือข้อเท็จจริงภายนอกที่เปลี่ยนแปลงได้ ต้องเรียก `get_weather` หรือ `web_search` เพื่อดึงข้อมูลจริงก่อนตอบเสมอ ห้ามเดาตัวเลขหรือปฏิเสธว่าไม่มีสถานที่นั้นโดยไม่ได้ค้นหาก่อน"
)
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

from src.agents.base_agent_parts.models import normalize_flow_mode, _extract_output_error_signature, _parse_loose_tool_args, _extract_leaked_text_tool_calls


class BaseAgentMixin02:
    def _rollup_work_scratchpad(self, prior_scratchpad: str, keep_recent_tool_msgs: int = 8) -> tuple[str, bool]:
        """v107 Work Scratchpad Rollup: collapse older tool_call/tool pairs from the current long run into 1 concise state card
        while keeping the last ~4 tool turns verbatim and preserving 100% of self.last_tool_traces & Layer 6 logs!
        """
        l1 = self.memory.l1_messages
        # Find the boundary of the current run's tool loop (right after the last user message)
        last_user_idx = -1
        for idx in range(len(l1) - 1, -1, -1):
            if l1[idx].get("role") == "user":
                last_user_idx = idx
                break
        work_start = last_user_idx + 1
        work_slice = l1[work_start:]
        if len(work_slice) <= keep_recent_tool_msgs + 4:
            return prior_scratchpad, False

        # Find a tool-pair-safe cut point inside work_slice (never split assistant(tool_calls) from its tool results)
        cut = len(work_slice) - keep_recent_tool_msgs
        while cut > 0 and work_slice[cut].get("role") == "tool":
            cut -= 1
        if cut > 0 and work_slice[cut - 1].get("role") == "assistant" and work_slice[cut - 1].get("tool_calls"):
            cut -= 1
        if cut < 4:
            return prior_scratchpad, False

        old_work = work_slice[:cut]
        recent_work = work_slice[cut:]

        # Build compact summary lines of the old work slice (v152: preserve tool args + tail error lines so rollup never causes loop amnesia!)
        step_lines: list[str] = []
        for m in old_work:
            role = m.get("role")
            if role == "assistant" and m.get("tool_calls"):
                call_parts: list[str] = []
                for tc in (m.get("tool_calls") or []):
                    fn = tc.get("function") or {}
                    t_name = str(fn.get("name") or tc.get("name") or "tool")
                    raw_args = fn.get("arguments") if "arguments" in fn else tc.get("arguments")
                    arg_obj = {}
                    if isinstance(raw_args, dict):
                        arg_obj = raw_args
                    elif isinstance(raw_args, str) and raw_args.strip():
                        try:
                            parsed_a = json.loads(raw_args)
                            if isinstance(parsed_a, dict):
                                arg_obj = parsed_a
                        except Exception:
                            pass
                    arg_hint = ""
                    for _ak in ("command", "path", "file_path", "query", "url", "action", "name"):
                        if arg_obj.get(_ak):
                            arg_hint = f"{_ak}={str(arg_obj[_ak]).strip()[:140]}"
                            break
                    call_parts.append(f"{t_name}({arg_hint})" if arg_hint else t_name)
                step_lines.append(f"[call] {', '.join(call_parts)}")
            elif role == "tool":
                tname = str(m.get("name") or "tool")
                raw_out = str(m.get("content") or "").strip().replace("\n", " ")
                # Keep BOTH head + tail so Gradle/Python errors at the end of logs are NEVER chopped off
                if len(raw_out) > 360:
                    out_s = f"{raw_out[:120]} ... {raw_out[-240:]}"
                else:
                    out_s = raw_out
                step_lines.append(f"[result:{tname}] {out_s}")
            elif role == "assistant" and str(m.get("content") or "").strip():
                step_lines.append(f"[note] {str(m.get('content')).strip()[:200]}")

        fallback_card = (
            (prior_scratchpad.strip() + "\n" if prior_scratchpad.strip() else "")
            + "\n".join(step_lines[-14:])
        ).strip()
        _budget_tk = self.memory.effective_request_budget()
        _dyn_cap = max(2400, min(6000, int(_budget_tk * 0.09 * 3.2)))
        fallback_card = fallback_card[-_dyn_cap:]

        new_card = fallback_card
        summarize_fn = getattr(self.memory, "summarize_fn", None)
        if callable(summarize_fn):
            try:
                prompt = (
                    "คุณคือระบบสรุปสถานะงานหลังบ้าน (Work Progress Scratchpad) — "
                    "รวบสถานะงานเดิมกับสเต็ปเครื่องมือล่าสุดให้เหลือ 1 การ์ดสถานะกระชับไม่เกิน 12 บรรทัด "
                    "โดยต้องแยกหัวข้อให้ชัดเจนเพื่อป้องกันการลืมและวนทำซ้ำ:\n"
                    "- ทำสำเร็จแล้ว (Done): ไฟล์ที่แก้/คำสั่งที่ผ่าน\n"
                    "- ลองแล้วพัง / ห้ามทำซ้ำ (Dead Ends): ระบุคำสั่ง+Error จริงที่พังแล้วห้ามรันซ้ำ\n"
                    "- ข้อมูลสำคัญที่ค้นพบ (Paths/Ports/Versions)\n"
                    "- ขั้นตอนถัดไป (ต้องเปลี่ยนแนวทางหากของเดิมพัง)\n\n"
                    f"[สถานะเดิม]:\n{prior_scratchpad or '(ยังไม่มี)'}\n\n"
                    f"[สเต็ปงานใหม่ที่จะรวบ]:\n" + "\n".join(step_lines[:40])
                )
                res_s = str(summarize_fn(prompt) or "").strip()
                if res_s and len(res_s) > 10:
                    new_card = res_s[:_dyn_cap]
            except Exception:
                new_card = fallback_card

        # Physically remove old_work from l1_messages (all raw traces remain intact in self.last_tool_traces & Layer 6 logs!)
        self.memory.l1_messages = l1[:work_start] + recent_work
        return new_card, True

    def _chat_with_retry(
        self,
        messages: list[dict[str, Any]],
        tool_schemas: list[dict[str, Any]] | None,
        turn: int,
        ctrl: ExecutionController | None,
    ):
        """Resilient LLM call with 2x fast backoff retry on transient 429/5xx/network errors."""
        backoff_schedule = (4.0, 8.0, 16.0)
        for attempt in range(len(backoff_schedule) + 1):
            if ctrl is not None and ctrl.is_stopped():
                raise RuntimeError("Stopped by user")
            try:
                resp = self.llm_client.chat(
                    model=self.model_config,
                    messages=messages,
                    tools=tool_schemas if tool_schemas else None,
                )
                used_m = getattr(self.llm_client, "last_used_model", "")
                used_p = getattr(self.llm_client, "last_used_provider", "")
                if used_m and (used_m != self.model_config.model or used_p != self.model_config.provider):
                    self._emit("model", f"[{self.role}] Routed via capability loop -> {used_p}:{used_m}")
                return resp
            except Exception as exc:
                err_low = str(exc).lower()
                is_overflow = any(
                    tok in err_low
                    for tok in (
                        "context_length_exceeded",
                        "maximum context length",
                        "token count exceeds",
                        "prompt is too long",
                        "input is too long",
                        "payload size exceeds",
                        "request too large",
                        "exceeds the maximum number of tokens",
                    )
                )
                if is_overflow and attempt < 2:
                    msg = f"Token เกินเพดานโมเดล กำลังบีบอัดบริบทฉุกเฉินแล้วลองใหม่ ({attempt + 1}/2)..."
                    try:
                        self.memory.maybe_auto_compact(force=True)
                        # Emergency slim: if still huge, keep system + last 6 dialog messages safely
                        messages, _ = self.memory.build_messages_for_llm()
                        if len(messages) > 7:
                            sys_m = messages[:1] if messages[0].get("role") == "system" else []
                            tail_m = list(messages[len(sys_m):][-6:])
                            while tail_m and tail_m[0].get("role") == "tool":
                                tail_m.pop(0)
                            messages = sys_m + tail_m
                        self._emit("compact", f"[{self.role}] Emergency context-overflow recovery triggered before retry.")
                    except Exception:
                        pass
                    if ctrl is not None:
                        ctrl.update_phase("thinking", step=turn, detail=msg)
                    time.sleep(1.0)
                    continue
                is_transient = any(
                    tok in err_low
                    for tok in ("429", "rate limit", "500", "502", "503", "504", "timeout", "timed out", "connection", "empty choices", "overloaded", "reset by peer")
                )
                if attempt < len(backoff_schedule) and is_transient:
                    wait_s = backoff_schedule[attempt]
                    msg = f"เชื่อมต่อโมเดลสะดุด กำลังลองใหม่ ({attempt + 1}/{len(backoff_schedule)}) ใน {wait_s:.1f} วิ..."
                    # On 503 (often triggered by oversized payloads on Gemini proxies), emergency-slim L1 context before retrying!
                    if "503" in err_low:
                        try:
                            if self.memory.maybe_auto_compact(force=True):
                                messages, _ = self.memory.build_messages_for_llm()
                                self._emit("compact", f"[{self.role}] Auto-slimmed payload after HTTP 503 before retry.")
                        except Exception:
                            pass
                    self._emit("retry", f"[{self.role}] {msg}")
                    if ctrl is not None:
                        ctrl.update_phase("thinking", step=turn, detail=msg)
                    time.sleep(wait_s)
                    continue
                raise

