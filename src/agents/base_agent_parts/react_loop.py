"""Modular mixin part 03 for BaseAgent."""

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


class BaseAgentMixin03:
    def run(
        self,
        user_input: str,
        controller: ExecutionController | None = None,
        append_user_message: bool = True,
        mode: str | None = None,
        depth: str | None = None,
        defer_finish: bool = False,
    ) -> str:
        """Simple, Rock-Solid Standard Agent Loop: Think -> Call Tool (with watchdog) -> Observe -> Finish cleanly."""
        ctrl = controller or self.controller
        # 0 = Unlimited turns (progress-driven until done, guarded by Smart Anti-Loop Detector!)
        configured_cap = int(getattr(self.config.limits, "max_agent_turns", 0) or 0)
        unlimited = configured_cap <= 0
        max_turns = 0 if unlimited else max(1, configured_cap)

        self.last_tool_traces = []
        self.last_run_had_errors = False
        self.last_run_was_steered = False
        self.last_run_stopped = False

        if ctrl is not None:
            ctrl.start_run(profile_id=self.role, max_steps=max_turns, detail="กำลังวิเคราะห์คำสั่ง...")

        start_len = len(self.memory.l1_messages)
        recent_call_sigs: list[str] = []
        empty_nudges = 0
        leaked_call_nudges = 0
        promise_nudged = False
        fact_search_nudged = False
        consecutive_loop_hits = 0
        consecutive_error_turns = 0
        failure_sig_counts: dict[str, int] = {}
        pivot_nudged_sigs: set[str] = set()
        force_finalize = False
        work_scratchpad = ""

        if append_user_message:
            self.memory.add_message({"role": "user", "content": user_input})

        scope = "hermes" if self.role == "orchestrator" else "full"
        tool_schemas = self.registry.get_schemas_for_role(self.role, tool_scope=scope)
        active_loaded_skills: dict[str, str] = {}
        from src.tools.memory_tools import set_memory_tool_context
        _run_sid = str(self.memory.active_session_meta.get("session_id") or self.memory.active_session_meta.get("id") or "").strip() or None
        _prev_mem_ctx = set_memory_tool_context(_run_sid, self.role)
        try:
            turn = 0
            while True:
                turn += 1
                if not unlimited and turn > max_turns:
                    break
                if ctrl is not None:
                    if not ctrl.wait_if_paused() or ctrl.is_stopped():
                        self.last_run_stopped = True
                        self._prune_turn_tool_noise(start_len)
                        ctrl.finish_run("stopped", "หยุดการทำงานตามคำสั่งผู้ใช้")
                        return self._format_stopped_reply()
                    ctrl.update_phase("thinking", step=turn, detail=f"กำลังคิดและดำเนินการ (รอบที่ {turn})")

                messages, did_compact = self.memory.build_messages_for_llm()
                flow_key = normalize_flow_mode(mode)
                flow_note = FLOW_DIRECTIVES.get(flow_key, "")
                if tool_schemas:
                    flow_note = (flow_note + "\n\n" + ACTION_FIRST_DIRECTIVE).strip()
                if flow_note:
                    if messages and messages[0].get("role") == "system":
                        messages = [dict(messages[0], content=messages[0]["content"] + "\n\n" + flow_note)] + messages[1:]
                    else:
                        messages = [{"role": "system", "content": flow_note}] + messages
                # Inner Work Loop: Pin Active Mission Anchor on long multi-step runs (turn >= 5) so 7-day loops never drift!
                if turn >= 5 and str(user_input or "").strip():
                    mission_note = f"<ACTIVE_MISSION> เป้าหมายหลักของงานรอบนี้: {str(user_input).strip()[:280]} </ACTIVE_MISSION>"
                    if messages and messages[0].get("role") == "system":
                        messages = [dict(messages[0], content=messages[0]["content"] + "\n\n" + mission_note)] + messages[1:]
                # v157 Token-Driven Work Scratchpad Rollup: strictly obeys user's configured compact_threshold_ratio (e.g. 80% of max_request_tokens)
                # instead of compressing prematurely every 8 turns, and updates compression_stats telemetry so UI shows live in-loop savings!
                if turn >= 8 and len(self.last_tool_traces) >= 6:
                    _usage_now = self.memory.get_token_usage()
                    _before_tk = int(_usage_now.get("current_tokens") or 0)
                    _thr_tk = int(_usage_now.get("threshold_tokens") or int((_usage_now.get("max_request_tokens") or 24000) * 0.80))
                    _hit_threshold = _before_tk >= _thr_tk
                    # Only trigger when hitting the configured token threshold, OR as a high-count safety valve every 24 turns when >= 36 tool msgs pile up
                    _safety_valve = (turn % 24 == 0) and (len(self.memory.l1_messages) >= 36)
                    if _hit_threshold or _safety_valve:
                        try:
                            work_scratchpad, did_rollup = self._rollup_work_scratchpad(work_scratchpad, keep_recent_tool_msgs=8)
                            if did_rollup:
                                _after_tk = int(self.memory.get_token_usage().get("current_tokens") or 0)
                                _saved_tk = max(0, _before_tk - _after_tk)
                                if isinstance(getattr(self.memory, "compression_stats", None), dict):
                                    self.memory.compression_stats["total_compressions"] = int(self.memory.compression_stats.get("total_compressions") or 0) + 1
                                    self.memory.compression_stats["last_saved_tokens"] = _saved_tk
                                    self.memory.compression_stats["last_reason"] = "work_loop_threshold" if _hit_threshold else "work_loop_safety_valve"
                                messages, _ = self.memory.build_messages_for_llm()
                                self._emit("compact", f"[{self.role}] Work Scratchpad Rollup at step {turn}: saved ~{_saved_tk} tokens (threshold={_thr_tk}).")
                                _sid_sp = str(self.memory.active_session_meta.get("session_id") or self.memory.active_session_meta.get("id") or "").strip()
                                _pyr_sp = getattr(self.memory, "pyramid", None)
                                if _sid_sp and _pyr_sp is not None and work_scratchpad:
                                    _pyr_sp.record_work_file(_sid_sp, "live_work_scratchpad", status="in_loop_memory", note=work_scratchpad[:360])
                        except Exception:
                            pass
                if work_scratchpad:
                    sp_block = f"<WORK_SCRATCHPAD> (สถานะความคืบหน้างานหลังบ้านที่ทำไปแล้วในรอบนี้ — Log เต็มเก็บไว้ครบใน execution.log):\n{work_scratchpad}\n</WORK_SCRATCHPAD>"
                    if messages and messages[0].get("role") == "system":
                        messages = [dict(messages[0], content=messages[0]["content"] + "\n\n" + sp_block)] + messages[1:]
                    else:
                        messages = [{"role": "system", "content": sp_block}] + messages
                if active_loaded_skills and work_scratchpad:
                    sk_parts = [f"### Skill: {k}\n{v}" for k, v in list(active_loaded_skills.items())[-3:]]
                    sk_block = "<ACTIVE_LOADED_SKILLS> (คำสั่งสกิลที่โหลดไว้ในงานนี้ — คงไว้ไม่ให้หายหลัง Rollup):\n" + "\n\n".join(sk_parts) + "\n</ACTIVE_LOADED_SKILLS>"
                    if messages and messages[0].get("role") == "system":
                        messages = [dict(messages[0], content=messages[0]["content"] + "\n\n" + sk_block)] + messages[1:]
                if turn >= 1 and hasattr(self.memory, "pyramid"):
                    _sid_wl = str(self.memory.active_session_meta.get("session_id") or self.memory.active_session_meta.get("id") or "").strip()
                    if _sid_wl:
                        try:
                            _wl_block = self.memory.pyramid.render_work_ledger_block(_sid_wl, max_files=8, max_failed=5)
                            if _wl_block:
                                if messages and messages[0].get("role") == "system":
                                    messages = [dict(messages[0], content=messages[0]["content"] + "\n\n" + _wl_block)] + messages[1:]
                                else:
                                    messages = [{"role": "system", "content": _wl_block}] + messages
                        except Exception:
                            pass
                if did_compact:
                    cstats = getattr(self.memory, "compression_stats", {})
                    saved_tok = cstats.get("last_saved_tokens", 0)
                    self._emit("compact", f"[{self.role}] Auto-Compressed L1 (saved ~{saved_tok} tokens)")

                # Force a clean final summary only when stuck in a confirmed loop or on an explicit configured last turn
                is_final_forced = force_finalize or (not unlimited and turn >= max_turns)
                turn_tools = None if is_final_forced else tool_schemas

                # CRITICAL GUARD (v66): Gemini & OpenAI-Proxy strictly reject HTTP 400
                # ("Requests ending with a model turn are not supported.") if the final message has role=='assistant'!
                if messages and messages[-1].get("role") == "assistant":
                    messages = list(messages) + [{"role": "user", "content": (user_input or "ดำเนินการต่อและสรุปคำตอบให้ครบถ้วนครับ")}]

                try:
                    response = self._chat_with_retry(messages, turn_tools, turn, ctrl)
                except Exception as exc:
                    if turn == 1 and not self.last_tool_traces:
                        if ctrl is not None:
                            ctrl.finish_run("error", f"เชื่อมต่อโมเดลไม่สำเร็จ: {str(exc)[:120]}")
                        raise
                    self._prune_turn_tool_noise(start_len)
                    tools_ran = ", ".join(t["name"] for t in self.last_tool_traces)
                    err_reply = (
                        f"Executed {tools_ran} tool call(s), but an API error occurred on turn {turn}: `{exc}`"
                    )
                    err_msg: dict[str, Any] = {"role": "assistant", "content": err_reply}
                    if self.last_tool_traces:
                        err_msg["_tool_traces"] = list(self.last_tool_traces)
                    self.memory.add_message(err_msg)
                    if ctrl is not None:
                        ctrl.finish_run("error", f"สะดุดในรอบที่ {turn}: {str(exc)[:100]}")
                    return err_reply

                if ctrl is not None and ctrl.is_stopped():
                    self.last_run_stopped = True
                    self._prune_turn_tool_noise(start_len)
                    ctrl.finish_run("stopped", "หยุดการทำงานตามคำสั่งผู้ใช้")
                    return self._format_stopped_reply(response.content)

                # v118 CRITICAL GUARD: Recover Gemini/proxy leaked raw text tool calls (`call:default_api:...{...}`)
                # so the agent executes them seamlessly instead of dumping raw syntax to chat and stopping!
                if not response.tool_calls and not is_final_forced and str(response.content or "").strip():
                    _valid_tnames = {
                        str((s.get("function") or {}).get("name") or s.get("name") or "")
                        for s in (tool_schemas or [])
                    } - {""}
                    _rec_calls, _clean_txt, _saw_leak = _extract_leaked_text_tool_calls(response.content, _valid_tnames)
                    if _rec_calls:
                        response.tool_calls = _rec_calls
                        response.content = _clean_txt
                        self._emit("tool_recover", f"[{self.role}] กู้คืนการเรียกเครื่องมือจากข้อความที่หลุดมา ({', '.join(c.name for c in _rec_calls)})")
                    elif _saw_leak and leaked_call_nudges < 2:
                        leaked_call_nudges += 1
                        self.memory.add_message(
                            {
                                "role": "user",
                                "content": "ระบบตรวจพบว่าคุณพิมพ์รูปแบบ `call:default_api:...` ออกมาเป็นข้อความธรรมดาแทนการเรียกเครื่องมือจริง กรุณาเรียกเครื่องมือผ่าน Function Calling ปกติหรือดำเนินการต่อให้เสร็จแล้วสรุปคำตอบให้ผู้ใช้ครับ",
                            }
                        )
                        continue

                assistant_msg = response.to_assistant_message()

                # CASE 1: Tool calls requested
                if response.tool_calls and not is_final_forced:
                    self.memory.add_message(assistant_msg)
                    if ctrl is not None:
                        names = ", ".join(tc.name for tc in response.tool_calls)
                        ctrl.update_phase("calling_tools", step=turn, detail=f"Calling tools: {names}")

                    filtered_calls: list[ToolCall] = []
                    loop_guard_hits: list[tuple[ToolCall, str, dict[str, Any]]] = []
                    for tc in response.tool_calls:
                        sig = f"{tc.name}:{json.dumps(tc.arguments, sort_keys=True, ensure_ascii=False)}"
                        if recent_call_sigs and recent_call_sigs[-1] == sig:
                            consecutive_loop_hits += 1
                            msg = f"[LOOP_GUARD] คุณเรียก '{tc.name}' ซ้ำเดิมแล้ว กรุณาสรุปคำตอบให้ผู้ใช้ทันทีจากข้อมูลที่มีอยู่"
                            self._emit("loop_guard", msg)
                            loop_guard_hits.append(
                                (
                                    tc,
                                    msg,
                                    {
                                        "id": tc.id,
                                        "step": turn,
                                        "name": tc.name,
                                        "arguments": tc.arguments,
                                        "output": msg,
                                        "status": "error",
                                        "elapsed_ms": 0,
                                    },
                                )
                            )
                        else:
                            consecutive_loop_hits = 0
                            recent_call_sigs.append(sig)
                            filtered_calls.append(tc)

                    executed = self._execute_tool_calls(filtered_calls, step=turn, ctrl=ctrl) + loop_guard_hits
                    if ctrl is not None:
                        ctrl.clear_active_tools()

                    _sid_rec = str(self.memory.active_session_meta.get("session_id") or self.memory.active_session_meta.get("id") or "").strip()
                    _pyr_rec = getattr(self.memory, "pyramid", None)
                    for tc, truncated_result, trace in executed:
                        if _sid_rec and _pyr_rec is not None:
                            try:
                                _tn = str(tc.name or "")
                                _ta = tc.arguments if isinstance(tc.arguments, dict) else {}
                                if trace.get("status") == "error":
                                    _tgt = str(_ta.get("path") or _ta.get("file_path") or _ta.get("command") or _tn)[:120]
                                    _pyr_rec.record_failed_attempt(_sid_rec, f"{_tn}:{_tgt}", str(truncated_result or "")[:200])
                                elif _tn == "load_skill" and trace.get("status") != "error":
                                    _skn = str(_ta.get("skill_name") or _ta.get("name") or "skill").strip()
                                    if _skn and str(truncated_result or "").strip():
                                        active_loaded_skills[_skn] = str(truncated_result)[:4000]
                                elif _tn in ("patch_file", "create_file", "write_file", "edit_file"):
                                    _fp = str(_ta.get("path") or _ta.get("file_path") or "")
                                    if _fp:
                                        _pyr_rec.record_work_file(_sid_rec, _fp, status="modified", note=f"step {turn}")
                                elif _tn == "read_file_range" and trace.get("status") != "error":
                                    _fp = str(_ta.get("path") or _ta.get("file_path") or "")
                                    if _fp:
                                        _pyr_rec.record_work_file(_sid_rec, _fp, status="inspected", note=f"step {turn}")
                                elif _tn == "run_shell":
                                    _cmd_s = str(_ta.get("command") or "").lower()
                                    if any(k in _cmd_s for k in ("pytest", "unittest", "--test", "npm test", "go test", "cargo test")):
                                        _out_low = str(truncated_result or "").lower()
                                        if "failed" not in _out_low and "error" not in _out_low and ("ok" in _out_low or "passed" in _out_low):
                                            _pyr_rec.mark_recent_files_verified(_sid_rec, note=f"verified at step {turn}")
                            except Exception:
                                pass
                        self.last_tool_traces.append(trace)
                        if trace["status"] == "error":
                            self.last_run_had_errors = True
                        _df_payload = trace.pop("_desktop_frame", None)
                        self.memory.add_message(
                            {
                                "role": "tool",
                                "tool_call_id": tc.id,
                                "name": tc.name,
                                "content": truncated_result,
                            }
                        )
                        if isinstance(_df_payload, dict) and _df_payload.get("b64"):
                            self.memory.add_message(
                                {
                                    "role": "user",
                                    "content": str(_df_payload.get("caption") or "[Desktop Frame]"),
                                    "images": [{"mime_type": "image/jpeg", "data": _df_payload["b64"]}],
                                    "_desktop_frame": True,
                                }
                            )

                    if ctrl is not None:
                        if not ctrl.wait_if_paused() or ctrl.is_stopped():
                            self.last_run_stopped = True
                            self._prune_turn_tool_noise(start_len)
                            ctrl.finish_run("stopped", "หยุดหลังรันเครื่องมือตามคำสั่งผู้ใช้")
                            return self._format_stopped_reply()

                        if ctrl.has_steering():
                            steers = ctrl.drain_steering()
                            self.last_run_was_steered = True
                            ctrl.update_phase("thinking", step=turn, detail="กำลังอ่านข้อความเพิ่มเติมและประมวลผลต่อ...")
                            for s in steers:
                                self.memory.add_message({"role": "user", "content": s["text"]})
                        else:
                            ctrl.update_phase("observing", step=turn, detail="ได้รับผลลัพธ์เครื่องมือแล้ว กำลังดำเนินการต่อ...")

                    # Smart Anti-Loop Detector:
                    # 1. Track consecutive all-error turns
                    if executed and all(tr["status"] == "error" for _, _, tr in executed):
                        consecutive_error_turns += 1
                    else:
                        consecutive_error_turns = 0

                    # 2. Detect A->B->A->B or A->B->C->A->B->C repeating cycles in recent_call_sigs
                    cycle_detected = False
                    if len(recent_call_sigs) >= 6:
                        if recent_call_sigs[-2:] == recent_call_sigs[-4:-2] == recent_call_sigs[-6:-4]:
                            cycle_detected = True
                    if len(recent_call_sigs) >= 9 and not cycle_detected:
                        if recent_call_sigs[-3:] == recent_call_sigs[-6:-3] == recent_call_sigs[-9:-6]:
                            cycle_detected = True

                    if consecutive_loop_hits >= 2 or cycle_detected:
                        self._emit("loop_guard", f"[{self.role}] Confirmed repeating loop at step {turn} — forcing clean final summary.")
                        force_finalize = True
                        self.memory.add_message(
                            {"role": "user", "content": "ตรวจพบการวนลูปซ้ำเดิม กรุณาหยุดเรียกเครื่องมือซ้ำและสรุปผลลัพธ์/ความคืบหน้าทั้งหมดให้ผู้ใช้ทันที"}
                        )
                    elif consecutive_error_turns >= 6:
                        self._emit("loop_guard", f"[{self.role}] 6 consecutive error turns at step {turn} — forcing clean final report.")
                        force_finalize = True
                        self.memory.add_message(
                            {"role": "user", "content": "Multiple consecutive tool errors occurred. Please summarize the root cause and what has been completed so far for the user."}
                        )
                    else:
                        # 3. v150 Output-Level Repeated Failure Detector (catches nohup/tail exit-0 build failure loops!)
                        turn_sigs: set[str] = set()
                        for _tc, _tout, _tr in executed:
                            _fsig = _extract_output_error_signature(str(_tc.name or ""), str(_tout or ""), str(_tr.get("status") or "ok"))
                            if _fsig:
                                turn_sigs.add(_fsig)
                        for _fsig in turn_sigs:
                            failure_sig_counts[_fsig] = failure_sig_counts.get(_fsig, 0) + 1
                            _cnt = failure_sig_counts[_fsig]
                            if _cnt >= 5:
                                self._emit("loop_guard", f"[{self.role}] Same output failure repeated {_cnt}x at step {turn} ({_fsig[:100]}) — forcing clean final report.")
                                force_finalize = True
                                self.memory.add_message(
                                    {
                                        "role": "user",
                                        "content": (
                                            f"🛑 [LOOP BREAKER] ตรวจพบ Error เดิมซ้ำ {_cnt} รอบ (`{_fsig[:140]}`) "
                                            "เพื่อป้องกันการวนลูปและเปลืองโควต้า API ให้หยุดรันเครื่องมือทันที "
                                            "แล้วสรุปต้นเหตุของ Error, สิ่งที่ลองไปแล้ว และแนวทางแก้ไขที่แนะนำให้ผู้ใช้ทราบ"
                                        ),
                                    }
                                )
                                break
                            elif _cnt == 3 and _fsig not in pivot_nudged_sigs:
                                pivot_nudged_sigs.add(_fsig)
                                self._emit("loop_guard", f"[{self.role}] Strategy pivot nudge at step {turn} ({_fsig[:100]}).")
                                self.memory.add_message(
                                    {
                                        "role": "user",
                                        "content": (
                                            f"⚠️ [STRATEGY PIVOT] ตรวจพบ Error เดิมซ้ำ 3 รอบ (`{_fsig[:140]}`): "
                                            "ห้ามรันคำสั่งเดิมซ้ำอีก ให้หยุดวิเคราะห์ต้นเหตุจริงและเปลี่ยนแนวทางทันที "
                                            "(เช่น หากโปรเจกต์อยู่ใน Path ภาษาไทย/มีช่องว่าง ให้คัดลอกไป Build ใน `/tmp`, "
                                            "สร้างโฟลเดอร์ android ใหม่, หรือปิด incremental/VFS watching ใน gradle.properties) "
                                            "หากเปลี่ยนแนวทางแล้วยังไม่ผ่านให้สรุปสาเหตุให้ผู้ใช้ทันที"
                                        ),
                                    }
                                )
                    continue

                # CASE 1.5: Promise-Without-Action Guard (v61, upgraded v121)
                # If on turn 1 with no tool calls, the model only promises to check/inspect/work ("ขอเวลาสำรวจสักครู่", "ขออนุญาตเข้าไปสำรวจ", "เดี๋ยวเช็กให้", "รอแป๊บ"),
                # nudge it ONCE to call the actual tool immediately — including in Telegram / Web chat mode — instead of forcing the user to reply "ทำเลย"!
                _rep_txt = str(response.content or "").strip()
                if (
                    turn <= 3
                    and not promise_nudged
                    and tool_schemas
                    and _rep_txt
                    and len(_rep_txt) < 900
                    and any(
                        kw in _rep_txt.lower()
                        for kw in (
                            "ขออนุญาตใช้เครื่องมือ",
                            "ขอใช้ read_file",
                            "ขอใช้เครื่องมือ",
                            "เดี๋ยว ss",
                            "ลุยใช้",
                            "ขออนุญาตเข้าไป",
                            "ขอเวลาสำรวจ",
                            "ขอเวลาตรวจสอบ",
                            "ขอเวลาเช็ก",
                            "ขอเวลาดู",
                            "รอสักครู่",
                            "รอแป๊บ",
                            "สักครู่ครับ",
                            "สักครู่นะ",
                            "เดี๋ยวเช็ก",
                            "เดี๋ยวดูให้",
                            "เดี๋ยวสำรวจ",
                            "เดี๋ยวตรวจสอบ",
                            "เดี๋ยวซ่อม",
                            "กำลังเข้าไปสำรวจ",
                            "กำลังเข้าไปตรวจ",
                            "กำลังทำงานเบื้องหลัง",
                            "let me check",
                            "i will check",
                            "i'll check",
                            "give me a moment",
                            "one moment",
                        )
                    )
                ):
                    promise_nudged = True
                    self.memory.add_message(assistant_msg, record_raw=False)
                    self.memory.add_message(
                        {
                            "role": "user",
                            "content": "ไม่ต้องตอบรับหรือขอเวลาล่วงหน้าครับ ให้เรียกใช้เครื่องมือ (tool_calls) เพื่อดำเนินการตามคำขอของผู้ใช้ (เช่น สำรวจ/อ่านไฟล์ หรือทำงานที่สั่ง) ทันทีในรอบนี้เลย โดยยึดตามเงื่อนไขที่ผู้ใช้สั่งไว้อย่างเคร่งครัด",
                        },
                        record_raw=False,
                    )
                    if ctrl is not None:
                        ctrl.update_phase("thinking", step=turn, detail="กำลังเรียกเครื่องมือลงมือทำจริง...")
                    continue

                # CASE 1.6: Live Weather / Fact-Search Grounding Guard (v160)
                _u_low = str(user_input or "").lower()
                _avail_tnames = {str((s.get("function") or {}).get("name") or s.get("name") or "") for s in (tool_schemas or [])}
                if (
                    turn == 1
                    and not fact_search_nudged
                    and not self.last_tool_traces
                    and (_avail_tnames & {"get_weather", "web_search"})
                    and any(k in _u_low for k in ("พยากรณ์อากาศ", "สภาพอากาศ", "อุณหภูมิ", "weather", "ไปหาข้อมูล", "หาข้อมูลก่อน", "ค้นหาก่อน", "เสิร์ช", "เช็กข้อมูล"))
                ):
                    fact_search_nudged = True
                    self.memory.add_message(assistant_msg, record_raw=False)
                    self.memory.add_message(
                        {
                            "role": "user",
                            "content": "ห้ามเดาหรือตอบจากความจำเด็ดขาดครับ กรุณาเรียกใช้เครื่องมือ get_weather หรือ web_search เพื่อค้นหาข้อมูลจริงก่อนตอบทันที",
                        },
                        record_raw=False,
                    )
                    if ctrl is not None:
                        ctrl.update_phase("thinking", step=turn, detail="กำลังค้นหาข้อมูลจริงจากอินเทอร์เน็ต...")
                    continue

                # CASE 2: Empty reply after tool execution -> nudge once, then synthesize fallback
                if not str(response.content or "").strip() and self.last_tool_traces:
                    if empty_nudges < 1:
                        empty_nudges += 1
                        self.memory.add_message(
                            {"role": "user", "content": "กรุณาสรุปผลลัพธ์จากการใช้เครื่องมือด้านบนตอบให้ผู้ใช้เลยครับ"}
                        )
                        continue
                    last_out = str(self.last_tool_traces[-1].get("output") or "")[:1200]
                    response.content = f"ดำเนินการเสร็จสิ้นแล้ว ผลลัพธ์ล่าสุดจาก `{self.last_tool_traces[-1]['name']}`:\n\n```\n{last_out}\n```"
                    assistant_msg["content"] = response.content

                # CASE 3: Natural Friend-Like Coalescing before sending final reply:
                # If the user sent follow-up message(s) while we were thinking, suppress the stale draft reply,
                # append the follow-up message(s) naturally, and re-evaluate so we reply ONCE cleanly!
                if ctrl is not None and ctrl.has_steering():
                    steers = ctrl.drain_steering()
                    self.last_run_was_steered = True
                    ctrl.update_phase("thinking", step=turn, detail="กำลังอ่านข้อความเพิ่มเติมและเรียบเรียงคำตอบใหม่...")
                    for s in steers:
                        self.memory.add_message({"role": "user", "content": s["text"]})
                    continue

                # Final synthesis complete — ALWAYS clean up and return!
                self._prune_turn_tool_noise(start_len)
                if not str(assistant_msg.get("content") or "").strip():
                    assistant_msg["content"] = "(โมเดลส่งคำตอบกลับมาเป็นค่าว่าง — กรุณาลองส่งใหม่อีกครั้งหรือตรวจสอบ API/Proxy)"
                if self.last_tool_traces:
                    assistant_msg["_tool_traces"] = list(self.last_tool_traces)
                    rc_parts: list[str] = []
                    for _tr in self.last_tool_traces[:8]:
                        _tn = str(_tr.get("name") or "tool")
                        _args = _tr.get("args") or {}
                        _hint = ""
                        if isinstance(_args, dict):
                            for _k in ("path", "file_path", "command", "query", "filename", "action"):
                                if _args.get(_k):
                                    _hint = f"({str(_args[_k])[:36]})"
                                    break
                        _st = "OK" if _tr.get("status") != "error" else "ERR"
                        rc_parts.append(f"{_tn}{_hint}:{_st}")
                    if len(self.last_tool_traces) > 8:
                        rc_parts.append(f"+{len(self.last_tool_traces) - 8} more")
                    assistant_msg["_work_receipt"] = " -> ".join(rc_parts)
                self.memory.add_message(assistant_msg)
                if ctrl is not None and not defer_finish:
                    ctrl.finish_run("idle", "เสร็จสิ้น")
                return response.content or "(No response content)"

            self._prune_turn_tool_noise(start_len)
            if ctrl is not None and not defer_finish:
                ctrl.finish_run("idle", "เสร็จสิ้น")
            return "ดำเนินการครบขั้นตอนแล้วครับ หากต้องการให้ทำส่วนใดต่อแจ้งได้เลย"
        except Exception:
            if ctrl is not None and ctrl.state not in ("error", "stopped"):
                ctrl.finish_run("error", "An error occurred during execution")
            raise
        finally:
            set_memory_tool_context(_prev_mem_ctx[0], _prev_mem_ctx[1])

