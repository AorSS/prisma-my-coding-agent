"""Modular mixin part 08 for Orchestrator."""

from __future__ import annotations

import re
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
from src.agents.agent_bus import AgentBus
from src.scheduler.cron_manager import CronManager
from src.agents.base_agent import BaseAgent
from src.agents.execution_controller import ExecutionController
from src.channels.bot_bridge import BotBridgeManager
from src.channels.tunnel_manager import TunnelProxyManager
from src.autostart_manager import AutostartManager
from src.config_loader import AppConfig, RoleModelConfig, deep_merge_dicts, load_config, load_config_from_dict, load_yaml_dict
from src.llm_client import LLMClient
from src.mcp.mcp_client import MCPManager
from src.memory.memory_manager import MemoryManager
from src.memory.resource_guard import ResourceGuard
from src.memory.session_manager import SessionManager
from src.memory.room_manager import RoomManager
from src.memory.knowledge_graph import KnowledgeGraphManager
from src.memory.structured_logs import StructuredLogManager, digest_error_output
from src.memory.virtual_ram import VirtualRAMManager
from src.skills.skill_manager import SkillManager
from src.tools.delegate_tool import DelegateTool
from src.tools.fs_tools import FileSystemTools
from src.tools.memory_tools import MemoryTools
from src.tools.registry import ToolRegistry, build_default_registry
from src.tools.stage_tools import default_stage_state, register_stage_tools
from src.tools.search_tools import SearchTools
from src.tools.self_manage_tools import SelfManageTools
from src.tools.shell_tools import ShellTools
from src.tools.skill_tools import SkillTools
from src.tools.checkpoint_tools import CheckpointManager
from src.tools.todo_tools import TodoEngine
from src.tools.web_tools import WebTools
ROLE_DISPLAY_NAME = {
    "architect": "Architect",
    "coder": "Coder",
    "qa_reviewer": "QA",
    "orchestrator": "Orchestrator",
}

from src.agents.orchestrator_parts.models import parse_qa_verdict


class OrchestratorMixin08:
    def _execute_single_task_cycle(self, task: dict[str, Any], initial_state: str) -> tuple[str, str]:
        tid = task["id"]
        title = task["title"]
        retries = int(task.get("retry_count", 0))
        self._emit("loop", f"[Todo Loop] Task {tid}: {title} (state={initial_state}, retries={retries})")

        # LOOP 2: Inner Scout, Checkpoint & Patch
        ckpt_id = ""
        if initial_state == "in_progress":
            if retries == 0:
                self.virtual_ram.init_subtask_ram(tid)
                ckpt_res = self.checkpoint_manager.create_checkpoint(label=f"Before {tid}: {title[:40]}")
                self.structured_logs.log_audit("checkpoint", "loop2", ckpt_res, {"task_id": tid})
                self._emit("checkpoint", f"[Loop 2] {ckpt_res}")
            retry_hint = (
                "\n[Layer 6 Error Digest — รอบแก้บั๊ก]: อ่าน blackboard/test_report.md เพื่อแก้เฉพาะ Root Error ล่าสุด"
                if retries > 0
                else ""
            )
            coder_instruction = (
                f"[LOOP 2: Scout -> Patch] Task {tid}: {title}\n"
                f"รายละเอียด: {task.get('description', '')}\n"
                f"หมายเหตุล่าสุด: {task.get('notes', '')}{retry_hint}\n"
                "1. ใช้ Level 1/2/3 Map (get_repo_map -> read_file_range) ก่อนแก้เสมอ (Zero-Assumption Policy)\n"
                "2. แก้โค้ดแบบ minimal diff ด้วย patch_file/create_file ตาม blackboard/current_spec.md"
            )
            coder_summary = self.delegate_tool.delegate_task("coder", coder_instruction, current_depth=0)
            short_note = coder_summary.strip().splitlines()[0][:180] if coder_summary.strip() else "Patch applied"
            with self._todo_lock:
                self.todo_engine.update_task(tid, "verifying", short_note)
            self.structured_logs.log_audit("state_transition", "loop2", f"{tid}: in_progress -> verifying", {"task_id": tid})

        # LOOP 3: Automated Verification & Self-Heal (with Layer 6 Error Digest & Circuit Breaker Rollback)
        qa_instruction = (
            f"[LOOP 3: Verify] ตรวจสอบงาน Task {tid}: {title}\n"
            f"รายละเอียด: {task.get('description', '')}\n"
            "รันคำสั่งเทสต์/Syntax/Linter ผ่าน run_shell หากไม่ผ่านให้บันทึก Error ลง blackboard/test_report.md "
            "และปิดท้ายรายงานด้วย 'VERDICT: PASS' หรือ 'VERDICT: FAIL'"
        )
        qa_report = self.delegate_tool.delegate_task("qa_reviewer", qa_instruction, current_depth=0)
        passed = parse_qa_verdict(qa_report)
        digest = self.structured_logs.log_verification(tid, passed, qa_report)

        if passed:
            qa_note = qa_report.strip().splitlines()[0][:180] if qa_report.strip() else "QA PASS"
            self.knowledge_graph.upsert_node(entity=f"Task {tid}: {title}", kind="task_summary", content=qa_note, source_message_id=f"task:{tid}:done")
            self.virtual_ram.hard_flush(tid)
            with self._todo_lock:
                self.todo_engine.update_task(tid, "done", f"PASS: {qa_note}")
            return "done", qa_note

        # Feed concise Layer 6 Error Digest into blackboard/test_report.md for next retry
        self.memory_tools.update_blackboard("test_report.md", f"# Layer 6 Error Digest ({tid})\n\n```\n{digest}\n```")
        fail_note = digest.splitlines()[0][:180] if digest else "QA FAIL"
        with self._todo_lock:
            transition_res = self.todo_engine.update_task(tid, "in_progress", f"FAIL: {fail_note}")
        if transition_res.startswith("BLOCKED:"):
            # Circuit Breaker: Auto-Rollback -> L3 Blocker Node -> Hard-Flush L2 VRAM -> Cascade BLOCKED
            rb_res = self.checkpoint_manager.rollback_checkpoint()
            self.knowledge_graph.upsert_node(entity=f"Blocker {tid}: {title}", kind="blocker", content=fail_note, source_message_id=f"task:{tid}:blocked")
            self.virtual_ram.hard_flush(tid)
            with self._todo_lock:
                cascaded = self.todo_engine.cascade_block_dependents(tid, fail_note)
            self.structured_logs.log_audit("circuit_breaker_rollback", "loop3", f"{rb_res} | cascaded={cascaded}", {"task_id": tid, "cascaded": cascaded})
            self._emit("loop", f"[Loop 3 Circuit Breaker] {transition_res} | {rb_res} | cascaded={cascaded}")
            return "blocked", f"{transition_res} | {rb_res}"
        self.virtual_ram.write_scratchpad(f"Retry {retries + 1} Error Digest:\n{digest}", section="retry_hypothesis")
        return "retry", fail_note

    def _pick_runnable_batch(self, max_batch: int) -> tuple[list[tuple[dict[str, Any], str]], str]:
        with self._todo_lock:
            data = self.todo_engine.load_data()
            tasks = data.get("tasks", [])
            if not tasks:
                return [], "NO_TASKS"

            resumable: list[tuple[dict[str, Any], str]] = []
            for t in tasks:
                if t.get("status") in ("in_progress", "verifying", "in_review"):
                    resumable.append((t, t["status"]))
            if resumable:
                return resumable[:max_batch], "RUN"

            done_ids = {t["id"] for t in tasks if t.get("status") == "done"}
            runnable_pending = [
                t
                for t in tasks
                if t.get("status") == "pending"
                and all(dep in done_ids for dep in (t.get("depends_on") or []))
            ]

            if runnable_pending:
                chosen = runnable_pending[:max_batch]
                prev_limit = self.todo_engine.max_concurrent_in_progress
                if max_batch > prev_limit:
                    self.todo_engine.max_concurrent_in_progress = max_batch
                started: list[tuple[dict[str, Any], str]] = []
                try:
                    for t in chosen:
                        res = self.todo_engine.update_task(t["id"], "in_progress", "Started by loop")
                        if res.startswith("OK:"):
                            started.append((t, "in_progress"))
                finally:
                    self.todo_engine.max_concurrent_in_progress = prev_limit
                return started, "RUN"

            if any(t.get("status") == "blocked" for t in tasks):
                return [], "BLOCKED"
            if any(t.get("status") == "pending" for t in tasks):
                return [], "WAITING_DEPENDENCIES"
            return [], "ALL_DONE"

    def run_todo_loop(self, auto_approve: bool = False, parallel: bool = False) -> dict[str, Any]:
        data = self.todo_engine.load_data()
        tasks = data.get("tasks", [])
        if not tasks:
            return {
                "status": "NO_TASKS",
                "completed_tasks": [],
                "blocked_task": None,
                "message": "ยังไม่มีรายการงานใน todo_list.json — ใช้ /plan <เป้าหมาย> ก่อนเริ่มรันครับ",
            }

        if not auto_approve and self.approve_plan_fn is not None:
            roadmap_text = self.get_roadmap()
            task_plan_text = (
                self.todo_engine.task_plan_path.read_text(encoding="utf-8")
                if self.todo_engine.task_plan_path.exists()
                else self.todo_engine.render_task_plan()
            )
            if not self.approve_plan_fn(roadmap_text, task_plan_text):
                return {
                    "status": "CANCELLED",
                    "completed_tasks": [],
                    "blocked_task": None,
                    "message": "ยกเลิกการรัน Todo Loop ตามคำสั่งผู้ใช้",
                }

        batch_limit = max(1, self.config.resources.max_parallel_tasks) if parallel else 1
        completed_ids: list[str] = []
        max_iterations = max(20, len(tasks) * (self.config.limits.max_verifier_retries + 2))

        for _ in range(max_iterations):
            batch, status = self._pick_runnable_batch(batch_limit)
            if not batch:
                if status == "ALL_DONE":
                    return {
                        "status": "ALL_DONE",
                        "completed_tasks": completed_ids,
                        "blocked_task": None,
                        "message": f"ทำงานครบทุก Task ในแผนเรียบร้อยแล้ว (รอบนี้เสร็จ {len(completed_ids)} งาน)",
                    }
                if status == "BLOCKED":
                    blocked_ids = [
                        t["id"]
                        for t in self.todo_engine.load_data().get("tasks", [])
                        if t.get("status") == "blocked"
                    ]
                    return {
                        "status": "BLOCKED",
                        "completed_tasks": completed_ids,
                        "blocked_task": blocked_ids[0] if blocked_ids else None,
                        "message": f"หยุดทำงานอัตโนมัติเพราะมีงานติดสถานะ blocked: {blocked_ids}",
                    }
                return {
                    "status": status,
                    "completed_tasks": completed_ids,
                    "blocked_task": None,
                    "message": f"หยุดลูปในสถานะ: {status}",
                }

            if len(batch) > 1:
                self._emit("parallel", f"[Parallel DAG] Running {len(batch)} independent tasks concurrently: {[t['id'] for t, _ in batch]}")
                with ThreadPoolExecutor(max_workers=len(batch)) as pool:
                    futures = [
                        (t["id"], pool.submit(self._execute_single_task_cycle, t, st))
                        for t, st in batch
                    ]
                    outcomes = [(tid, fut.result()) for tid, fut in futures]
            else:
                t, st = batch[0]
                outcomes = [(t["id"], self._execute_single_task_cycle(t, st))]

            any_done = False
            for tid, (outcome, detail) in outcomes:
                if outcome == "done":
                    completed_ids.append(tid)
                    any_done = True
                elif outcome == "blocked":
                    self._emit("loop", f"[Silent Autonomy] Task {tid} blocked & rolled back — bypassing to independent runnable tasks...")

            if any_done:
                self.refresh_repo_map()

        return {
            "status": "MAX_ITERATIONS_REACHED",
            "completed_tasks": completed_ids,
            "blocked_task": None,
            "message": "หยุดการทำงานเพราะถึงจำนวนรอบสูงสุดของ Auto-Loop Safety Guard",
        }

