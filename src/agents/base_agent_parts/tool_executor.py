"""Modular mixin part 01 for BaseAgent."""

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


class BaseAgentMixin01:
    @property
    def model_config(self):
        return self.config.models.for_role(self.role)

    def _emit(self, event_type: str, message: str) -> None:
        if self.on_event is not None:
            self.on_event(event_type, message)

    def _execute_tool_with_watchdog(self, tool_name: str, arguments: dict[str, Any], _frame_out: dict[str, Any] | None = None) -> str:
        """Run a tool in a daemon thread with a hard watchdog timeout so it can NEVER hang forever."""
        timeout_s = SHELL_TOOL_TIMEOUT_SECONDS if tool_name == "run_shell" else DEFAULT_TOOL_TIMEOUT_SECONDS
        if tool_name == "run_shell" and isinstance(arguments.get("timeout"), (int, float)):
            timeout_s = max(10.0, min(180.0, float(arguments["timeout"]) + 10.0))

        box: dict[str, Any] = {"done": False, "result": "", "desktop_frame": None}

        _tool_sid = str(self.memory.active_session_meta.get("session_id") or self.memory.active_session_meta.get("id") or "").strip() or None
        _tool_role = self.role

        def _runner() -> None:
            from src.tools.memory_tools import set_memory_tool_context
            from src.tools.desktop_tools import pop_pending_desktop_frame, set_desktop_ctrl
            _prev_ctx = set_memory_tool_context(_tool_sid, _tool_role)
            _prev_dc = set_desktop_ctrl(getattr(self, "_active_ctrl", None))
            try:
                box["result"] = self.registry.execute(self.role, tool_name, arguments)
                box["desktop_frame"] = pop_pending_desktop_frame()
            except Exception as exc:
                box["result"] = f"ERROR: Tool '{tool_name}' failed: {exc}"
            finally:
                set_desktop_ctrl(_prev_dc)
                set_memory_tool_context(_prev_ctx[0], _prev_ctx[1])
                box["done"] = True

        t = threading.Thread(target=_runner, name=f"Tool-{tool_name}", daemon=True)
        t.start()
        t.join(timeout=timeout_s)
        if not box["done"]:
            return (
                f"ERROR: Tool '{tool_name}' timed out after {int(timeout_s)}s. "
                "Try narrowing the path/query or continuing with available information."
            )
        if _frame_out is not None and box.get("desktop_frame"):
            _frame_out["frame"] = box["desktop_frame"]
        return str(box["result"])

    def _run_single_tool(
        self,
        tc: ToolCall,
        step: int,
        ctrl: ExecutionController | None,
    ) -> tuple[ToolCall, str, dict[str, Any]]:
        args_preview = json.dumps(tc.arguments, ensure_ascii=False)
        self._emit("tool_call", f"[{self.role}] -> {tc.name}({args_preview[:140]})")
        if ctrl is not None:
            ctrl.mark_tool_start(tc.id, tc.name, args_preview)

        t0 = time.time()
        self._active_ctrl = ctrl
        _last_df_box: dict[str, Any] = {}
        raw_result = self._execute_tool_with_watchdog(tc.name, tc.arguments, _frame_out=_last_df_box)
        elapsed_ms = int((time.time() - t0) * 1000)

        truncated = truncate_tool_output(
            raw_result,
            max_lines=self.config.limits.max_tool_output_lines,
        )
        is_err = truncated.startswith(("ERROR:", "PERMISSION_DENIED:", "BLOCKED:"))
        status = "error" if is_err else "ok"
        preview = truncated.splitlines()[0][:140] if truncated else ""

        if ctrl is not None:
            ctrl.mark_tool_done(tc.id, tc.name, status, elapsed_ms, preview)
        self._emit("tool_result", f"[{self.role}] <- {tc.name} ({elapsed_ms}ms): {preview}")

        diff_snippet = ""
        if tc.name in ("patch_file", "create_file") and status == "ok":
            tool_obj = self.registry._tools.get(tc.name)
            fs_inst = getattr(tool_obj.handler, "__self__", None) if tool_obj else None
            diff_snippet = str(getattr(fs_inst, "last_diff", "") or "")[:6000]
        trace = {
            "id": tc.id,
            "step": step,
            "name": tc.name,
            "arguments": tc.arguments,
            "output": truncated[:4000],
            "diff": diff_snippet,
            "status": status,
            "elapsed_ms": elapsed_ms,
        }
        if _last_df_box.get("frame"):
            trace["_desktop_frame"] = _last_df_box["frame"]
        return tc, truncated, trace

    def _execute_tool_calls(
        self,
        tool_calls: list[ToolCall],
        step: int,
        ctrl: ExecutionController | None,
    ) -> list[tuple[ToolCall, str, dict[str, Any]]]:
        """Run read-only tools concurrently using non-blocking daemon threads (each guarded by hard watchdog timeout)."""
        if len(tool_calls) <= 1:
            return [self._run_single_tool(tc, step, ctrl) for tc in tool_calls]

        read_safe = {"get_repo_map", "list_directory", "find_files", "search_code", "read_file_range", "list_skills", "load_skill", "list_sessions_history", "search_sessions_history", "read_session_history", "get_system_status", "web_search", "web_fetch", "read_system_logs"}
        par_idx = [i for i, tc in enumerate(tool_calls) if tc.name in read_safe or tc.name.startswith("mcp__")]
        seq_idx = [i for i, tc in enumerate(tool_calls) if i not in par_idx]
        results_map: dict[int, tuple[ToolCall, str, dict[str, Any]]] = {}

        if len(par_idx) > 1:
            self._emit("parallel", f"[{self.role}] Running {len(par_idx)} read-only tools in parallel (watchdog-guarded)...")
            threads: list[threading.Thread] = []
            for idx in par_idx:
                def _worker(i: int = idx) -> None:
                    results_map[i] = self._run_single_tool(tool_calls[i], step, ctrl)
                th = threading.Thread(target=_worker, daemon=True)
                th.start()
                threads.append(th)
            for th in threads:
                th.join(timeout=DEFAULT_TOOL_TIMEOUT_SECONDS + 2.0)
        elif len(par_idx) == 1:
            results_map[par_idx[0]] = self._run_single_tool(tool_calls[par_idx[0]], step, ctrl)

        for idx in seq_idx:
            if ctrl is not None and ctrl.is_stopped():
                break
            results_map[idx] = self._run_single_tool(tool_calls[idx], step, ctrl)

        return [results_map[i] for i in range(len(tool_calls)) if i in results_map]

    def _prune_turn_tool_noise(self, start_len: int) -> None:
        """Keep clean user/assistant conversation + code in L1; immune to start_len shifts after mid-run compaction or Work Scratchpad Rollup."""
        l1 = self.memory.l1_messages
        if not l1:
            return
        # Safe cut: never rely solely on stale start_len if mid-run compaction/rollup shortened l1_messages
        eff_start = min(max(0, start_len), len(l1))
        # Walk back to the last user message if eff_start overshot due to compaction
        if eff_start == len(l1) or any(m.get("role") == "tool" or m.get("tool_calls") for m in l1[:eff_start]):
            last_u = -1
            for idx in range(len(l1) - 1, -1, -1):
                if l1[idx].get("role") == "user":
                    last_u = idx
                    break
            eff_start = max(0, last_u)
        turn_slice = l1[eff_start:]
        self.memory.l1_messages[eff_start:] = [
            m
            for m in turn_slice
            if (m.get("role") == "user" and not m.get("_desktop_frame"))
            or (
                m.get("role") == "assistant"
                and not m.get("tool_calls")
                and str(m.get("content") or "").strip()
            )
        ]

