"""Real-time Execution Controller: Live Step Progress, SSE Notifications, Pause/Resume/Break, Mid-Run Steering & 3-Way Interactive Approval."""

from __future__ import annotations

import secrets
import threading
import time
from datetime import datetime, timezone
from typing import Any, Callable


class ExecutionController:
    """Thread-safe controller for SSE live streaming, pause/resume/break, mid-run steering, and interactive Allow Once / Allow Always / Deny approvals."""

    def __init__(self, session_id: str = "default", auto_approve_shell: bool = False) -> None:
        self.session_id = session_id
        self._lock = threading.RLock()
        self._cond = threading.Condition(self._lock)
        self._version: int = 0

        self._resume_event = threading.Event()
        self._resume_event.set()
        self._stop_event = threading.Event()

        # Interactive Approval state (Shell + External FS Read/Write)
        self.auto_approve_shell: bool = bool(auto_approve_shell)
        self.auto_approve_kinds: set[str] = {"shell"} if auto_approve_shell else set()
        self._approval_event = threading.Event()
        self._approval_result: bool = False
        self.pending_approval: dict[str, Any] | None = None
        self.on_approval_requested: Callable[[dict[str, Any]], None] | None = None

        self.state: str = "idle"
        self.profile_id: str = "orchestrator"
        self.step: int = 0
        self.max_steps: int = 0
        self.detail: str = ""
        self.started_at: float = 0.0
        self.current_process: str = ''
        self.active_tools: list[dict[str, Any]] = []
        self.timeline: list[dict[str, Any]] = []
        self.steering_queue: list[dict[str, Any]] = []

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")

    def _bump(self) -> None:
        self._version += 1
        self._cond.notify_all()

    def wait_for_change(self, last_version: int, timeout: float = 1.0) -> tuple[int, dict[str, Any]]:
        """Block until controller state changes (for instant 0ms SSE streaming)."""
        with self._cond:
            if self._version == last_version:
                self._cond.wait(timeout=timeout)
            return self._version, self.snapshot()

    def start_run(self, profile_id: str, max_steps: int, detail: str = "Starting...") -> None:
        with self._cond:
            self._stop_event.clear()
            self._resume_event.set()
            self.pending_approval = None
            self.state = "thinking"
            self.profile_id = profile_id
            self.step = 1
            self.max_steps = max_steps
            self.detail = detail
            self.started_at = time.time()
            self.current_process = detail
            self.active_tools = []
            self.timeline = []
            self.steering_queue = []
            self._append_timeline("start", "Started execution", detail)
            self._bump()

    def _append_timeline(
        self,
        phase: str,
        label: str,
        detail: str = "",
        tool_name: str = "",
        status: str = "info",
        elapsed_ms: int = 0,
    ) -> None:
        self.timeline.append(
            {
                "step": self.step,
                "phase": phase,
                "label": label,
                "detail": detail[:240],
                "tool_name": tool_name,
                "status": status,
                "elapsed_ms": elapsed_ms,
                "ts": self._now_iso(),
            }
        )
        if len(self.timeline) > 80:
            self.timeline = self.timeline[-80:]

    def update_phase(self, phase: str, step: int | None = None, detail: str = "") -> None:
        with self._cond:
            if step is not None:
                self.step = step
            if not self._stop_event.is_set() and self._resume_event.is_set():
                self.state = phase
            if detail:
                self.detail = detail
            step_tag = f"Step {self.step}" if not self.max_steps else f"Step {self.step}/{self.max_steps}"
            labels = {
                "thinking": f"{step_tag}: Thinking & analyzing",
                "calling_tools": f"{step_tag}: Calling tools",
                "observing": f"{step_tag}: Processing tool output",
                "processing_steer": f"{step_tag}: Reading follow-up input",
                "awaiting_approval": f"{step_tag}: Awaiting user approval",
                "synthesizing": f"{step_tag}: Composing final response",
            }
            self._append_timeline(phase, labels.get(phase, phase), detail)
            self._bump()

    def mark_tool_start(self, tool_id: str, name: str, args_preview: str) -> None:
        with self._cond:
            self.active_tools.append(
                {
                    "id": tool_id,
                    "name": name,
                    "args_preview": args_preview[:160],
                    "status": "running",
                    "started_at": time.time(),
                    "elapsed_ms": 0,
                }
            )
            self.current_process = f"running_tool:{name}"
            self.detail = f"Running {name}({args_preview[:80]})"
            self._append_timeline("running_tool", f"Running {name}", args_preview[:160], tool_name=name, status="running")
            self._bump()

    def mark_tool_done(self, tool_id: str, name: str, status: str, elapsed_ms: int, preview: str = "") -> None:
        with self._cond:
            for t in self.active_tools:
                if t["id"] == tool_id:
                    t["status"] = status
                    t["elapsed_ms"] = elapsed_ms
                    break
            self._append_timeline(
                "tool_done",
                f"{'OK' if status == 'ok' else 'Error'}: {name} ({elapsed_ms} ms)",
                preview[:180],
                tool_name=name,
                status=status,
                elapsed_ms=elapsed_ms,
            )
            self._bump()

    def clear_active_tools(self) -> None:
        with self._cond:
            self.active_tools = []
            self._bump()

    def finish_run(self, status: str = "idle", detail: str = "Completed") -> None:
        with self._cond:
            self.state = status
            self.current_process = ""
            self.detail = detail
            self.active_tools = []
            self.pending_approval = None
            self._append_timeline(status, detail, "", status="ok" if status == "idle" else status)
            self._bump()

    # --- Interactive Approval (Shell + External FS Read/Write) ---

    def set_auto_approve_shell(self, enabled: bool) -> dict[str, Any]:
        with self._cond:
            self.auto_approve_shell = bool(enabled)
            if self.auto_approve_shell:
                self.auto_approve_kinds.add("shell")
                if self.pending_approval is not None and self.pending_approval.get("kind", "shell") == "shell":
                    self._approval_result = True
                    self.pending_approval = None
                    self._approval_event.set()
            else:
                self.auto_approve_kinds.discard("shell")
            self._bump()
            return self.snapshot()

    def request_approval(
        self,
        kind: str,
        target: str,
        detail: str = "",
        timeout: float = 180.0,
    ) -> bool:
        """Pause cleanly until user clicks Allow Once / Allow Always / Deny on Web UI or TUI."""
        kind_key = (kind or "shell").strip().lower()
        labels = {
            "shell": "Shell command",
            "external_read": "Read external file/folder",
            "external_write": "Write/create external file",
            "desktop_hotkey": "Desktop hotkey",
            "desktop_sensitive": "Sensitive desktop action",
        }
        kind_label = labels.get(kind_key, kind_key)
        with self._cond:
            if (kind_key == "shell" and self.auto_approve_shell) or (kind_key in self.auto_approve_kinds):
                self._append_timeline("auto_approved", f"Auto-approved {kind_label}", target[:140], status="ok")
                self._bump()
                return True
            if self._stop_event.is_set():
                return False
            self._approval_event.clear()
            self._approval_result = False
            self.pending_approval = {
                "id": f"appr_{secrets.token_hex(3)}",
                "kind": kind_key,
                "kind_label": kind_label,
                "command": target,
                "target": target,
                "detail": detail or f"AI requests permission for {kind_label}",
                "created_at": self._now_iso(),
            }
            prev_state = self.state
            self.state = "awaiting_approval"
            self.detail = f"Awaiting approval ({kind_label}): {target[:100]}"
            self._append_timeline("awaiting_approval", f"Awaiting approval: {kind_label}", target[:160], status="paused")
            self._bump()
            appr_snap = dict(self.pending_approval)
            appr_cb = self.on_approval_requested

        if appr_cb is not None:
            try:
                appr_cb(appr_snap)
            except Exception:
                pass

        waited = self._approval_event.wait(timeout=timeout)
        with self._cond:
            approved = bool(waited and self._approval_result and not self._stop_event.is_set())
            self.pending_approval = None
            if not self._stop_event.is_set():
                self.state = prev_state if prev_state != "awaiting_approval" else "calling_tools"
            self._append_timeline(
                "approval_resolved",
                f"Approved {kind_label}" if approved else f"Denied {kind_label}",
                target[:140],
                status="ok" if approved else "error",
            )
            self._bump()
            return approved

    def request_shell_approval(self, command: str, timeout: float = 180.0) -> bool:
        """Backward-compatible wrapper for shell command approval."""
        return self.request_approval("shell", command, detail="AI requests permission to run Shell command", timeout=timeout)

    def resolve_approval(self, approved: bool, allow_always: bool = False) -> dict[str, Any]:
        with self._cond:
            kind_key = (self.pending_approval or {}).get("kind", "shell")
            if approved and allow_always:
                self.auto_approve_kinds.add(kind_key)
                if kind_key == "shell":
                    self.auto_approve_shell = True
            self._approval_result = bool(approved)
            self.pending_approval = None
            self._approval_event.set()
            self._bump()
            return self.snapshot()

    # --- Pause / Resume / Stop (Break) ---

    def pause(self) -> dict[str, Any]:
        with self._cond:
            if self.state not in ("idle", "stopped", "error"):
                self._resume_event.clear()
                self.state = "paused"
                self.detail = "Paused (click Resume or type a follow-up instruction)"
                self._append_timeline("paused", "Paused", self.detail, status="paused")
                self._bump()
            return self.snapshot()

    def resume(self) -> dict[str, Any]:
        with self._cond:
            if self.state == "paused":
                self.state = "thinking"
                self.detail = "Resuming..."
                self._append_timeline("resumed", "Resumed", "", status="info")
            self._resume_event.set()
            self._bump()
            return self.snapshot()

    def stop(self) -> dict[str, Any]:
        with self._cond:
            self._stop_event.set()
            self._resume_event.set()
            self._approval_result = False
            self._approval_event.set()
            self.pending_approval = None
            self.state = "stopped"
            self.detail = "Stopped by user (Break)"
            self._append_timeline("stopped", "Stopped (Break)", "", status="stopped")
            self._bump()
            return self.snapshot()

    def is_stopped(self) -> bool:
        return self._stop_event.is_set()

    def is_paused(self) -> bool:
        return not self._resume_event.is_set() and not self._stop_event.is_set()

    def wait_if_paused(self, poll_interval: float = 0.05) -> bool:
        while not self._resume_event.is_set():
            if self._stop_event.is_set():
                return False
            self._resume_event.wait(timeout=poll_interval)
        return not self._stop_event.is_set()

    # --- Mid-Run Steering / Injection Queue ---

    def inject_steer(self, text: str) -> dict[str, Any]:
        clean = text.strip()
        if not clean:
            raise ValueError("Steering message must not be empty.")
        with self._cond:
            item = {
                "id": f"steer_{secrets.token_hex(3)}",
                "text": clean,
                "created_at": self._now_iso(),
            }
            self.steering_queue.append(item)
            self._append_timeline("followup", "Received user follow-up", clean[:160], status="info")
            self._bump()
            return item

    def edit_steer(self, steer_id: str, new_text: str) -> dict[str, Any]:
        with self._cond:
            for item in self.steering_queue:
                if item["id"] == steer_id:
                    item["text"] = new_text.strip()
                    self._bump()
                    return dict(item)
        raise KeyError(f"Steering item '{steer_id}' not found.")

    def delete_steer(self, steer_id: str) -> bool:
        with self._cond:
            before = len(self.steering_queue)
            self.steering_queue = [i for i in self.steering_queue if i["id"] != steer_id]
            changed = len(self.steering_queue) < before
            if changed:
                self._bump()
            return changed

    def has_steering(self) -> bool:
        with self._lock:
            return len(self.steering_queue) > 0

    def drain_steering(self) -> list[dict[str, Any]]:
        with self._cond:
            drained = list(self.steering_queue)
            self.steering_queue = []
            self._bump()
            return drained

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            elapsed_ms = (
                int((time.time() - self.started_at) * 1000)
                if self.started_at and self.state not in ("idle", "stopped")
                else 0
            )
            return {
                "version": self._version,
                "session_id": self.session_id,
                "state": self.state,
                "is_running": self.state not in ("idle", "stopped", "error"),
                "is_paused": self.is_paused(),
                "is_stopped": self.is_stopped(),
                "auto_approve_shell": self.auto_approve_shell,
                "auto_approve_kinds": sorted(self.auto_approve_kinds),
                "pending_approval": dict(self.pending_approval) if self.pending_approval else None,
                "profile_id": self.profile_id,
                "step": self.step,
                "max_steps": self.max_steps,
                "detail": self.detail,
                "elapsed_ms": elapsed_ms,
                "active_tools": [dict(t) for t in self.active_tools],
                "timeline": list(self.timeline[-30:]),
                "steering_queue": [dict(s) for s in self.steering_queue],
            }
