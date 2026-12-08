"""Structured Planning & Todo State Machine (roadmap.md, todo_list.json, task_plan.md)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

VALID_STATUSES = {"pending", "in_progress", "verifying", "in_review", "blocked", "done"}

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "pending": {"in_progress", "blocked"},
    "in_progress": {"verifying", "in_review", "blocked"},
    "verifying": {"done", "in_progress", "blocked"},
    "in_review": {"done", "in_progress", "blocked"},
    "blocked": {"pending", "in_progress"},
    "done": set(),
}

STATUS_BADGE = {
    "pending": "[ ] pending",
    "in_progress": "[~] in_progress",
    "verifying": "[?] verifying",
    "in_review": "[?] in_review",
    "blocked": "[!] blocked",
    "done": "[x] done",
}


class TodoEngine:
    """Manages roadmap.md, todo_list.json (source of truth), and auto-rendered task_plan.md."""

    def __init__(
        self,
        workspace_memory_dir: str | Path,
        max_concurrent_in_progress: int = 1,
        max_verifier_retries: int = 3,
        on_task_done: Callable[[str, str, str], None] | None = None,
        on_plan_created: Callable[[str, str], bool] | None = None,
    ) -> None:
        self.memory_dir = Path(workspace_memory_dir).resolve()
        self.memory_dir.mkdir(parents=True, exist_ok=True)
        self.roadmap_path = self.memory_dir / "roadmap.md"
        self.todo_json_path = self.memory_dir / "todo_list.json"
        self.task_plan_path = self.memory_dir / "task_plan.md"
        self.session_summary_path = self.memory_dir / "session_summary.md"

        self.max_concurrent_in_progress = max_concurrent_in_progress
        self.max_verifier_retries = max_verifier_retries
        self.on_task_done = on_task_done
        self.on_plan_created = on_plan_created

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")

    def load_data(self) -> dict[str, Any]:
        if not self.todo_json_path.exists():
            return {
                "project_goal": "",
                "updated_at": self._now_iso(),
                "tasks": [],
            }
        return json.loads(self.todo_json_path.read_text(encoding="utf-8"))

    def _save_and_render(self, data: dict[str, Any]) -> None:
        data["updated_at"] = self._now_iso()
        self.todo_json_path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        self.render_task_plan(data)

    def render_task_plan(self, data: dict[str, Any] | None = None) -> str:
        """Auto-render workspace_memory/task_plan.md from todo_list.json."""
        if data is None:
            data = self.load_data()

        tasks = data.get("tasks", [])
        done_count = sum(1 for t in tasks if t.get("status") == "done")
        total = len(tasks)
        goal = data.get("project_goal") or "(Not set)"

        lines = [
            "# Task Plan (Auto-Rendered from todo_list.json)",
            "",
            f"- **Project Goal:** {goal}",
            f"- **Progress:** {done_count}/{total} completed",
            f"- **Updated At:** {data.get('updated_at', '')}",
            "",
            "| ID | Phase | Task | Assigned | Status | Depends On | Retries | Notes |",
            "|---|---|---|---|---|---|---:|---|",
        ]

        for t in tasks:
            deps = ", ".join(t.get("depends_on") or []) or "-"
            badge = STATUS_BADGE.get(t.get("status", "pending"), t.get("status", ""))
            notes = str(t.get("notes", "")).replace("|", "\\|").replace("\n", " ")
            title = str(t.get("title", "")).replace("|", "\\|")
            phase = str(t.get("phase", "-")).replace("|", "\\|")
            lines.append(
                f"| {t['id']} | {phase} | {title} | {t.get('assigned_to', 'coder')} | "
                f"{badge} | {deps} | {t.get('retry_count', 0)} | {notes} |"
            )

        rendered = "\n".join(lines) + "\n"
        self.task_plan_path.write_text(rendered, encoding="utf-8")
        return rendered

    def create_roadmap(self, content: str, project_goal: str = "") -> str:
        """Write or update workspace_memory/roadmap.md."""
        try:
            self.roadmap_path.write_text(content.strip() + "\n", encoding="utf-8")
            if project_goal:
                data = self.load_data()
                data["project_goal"] = project_goal
                self._save_and_render(data)
            return f"OK: Saved roadmap to workspace_memory/roadmap.md ({len(content.splitlines())} lines)."
        except Exception as exc:
            return f"ERROR: Failed to create roadmap: {exc}"

    def add_tasks(self, tasks: list[dict[str, Any]], project_goal: str = "") -> str:
        """Add validated subtasks to todo_list.json and auto-render task_plan.md."""
        try:
            if not isinstance(tasks, list) or not tasks:
                return "ERROR: tasks must be a non-empty list of task objects."

            data = self.load_data()
            if project_goal:
                data["project_goal"] = project_goal

            existing_ids = {t["id"] for t in data["tasks"]}
            incoming_ids: set[str] = set()
            normalized: list[dict[str, Any]] = []

            for raw in tasks:
                tid = str(raw.get("id", "")).strip()
                title = str(raw.get("title", "")).strip()
                if not tid or not title:
                    return "ERROR: Every task must include non-empty 'id' and 'title'."
                if tid in existing_ids or tid in incoming_ids:
                    return f"ERROR: Duplicate task id '{tid}'."
                incoming_ids.add(tid)

                status = str(raw.get("status", "pending")).strip()
                if status not in VALID_STATUSES:
                    return f"ERROR: Invalid status '{status}' for task '{tid}'."

                deps = list(raw.get("depends_on") or [])
                normalized.append(
                    {
                        "id": tid,
                        "phase": str(raw.get("phase", "Phase 1")),
                        "title": title,
                        "description": str(raw.get("description", "")),
                        "assigned_to": str(raw.get("assigned_to", "coder")),
                        "status": status,
                        "depends_on": deps,
                        "retry_count": int(raw.get("retry_count", 0)),
                        "notes": str(raw.get("notes", "")),
                    }
                )

            all_known_ids = existing_ids | incoming_ids
            for t in normalized:
                for dep in t["depends_on"]:
                    if dep not in all_known_ids:
                        return f"ERROR: Task '{t['id']}' depends on unknown task '{dep}'."
                    if dep == t["id"]:
                        return f"ERROR: Task '{t['id']}' cannot depend on itself."

            # Enforce max concurrent in_progress
            combined_tasks = data["tasks"] + normalized
            in_prog_count = sum(1 for t in combined_tasks if t["status"] == "in_progress")
            if in_prog_count > self.max_concurrent_in_progress:
                return (
                    f"ERROR: Cannot have more than {self.max_concurrent_in_progress} "
                    "in_progress task(s) concurrently."
                )

            data["tasks"] = combined_tasks
            self._save_and_render(data)

            # Optional Human-in-the-Loop approval gate
            if self.on_plan_created is not None:
                roadmap_text = (
                    self.roadmap_path.read_text(encoding="utf-8")
                    if self.roadmap_path.exists()
                    else ""
                )
                task_plan_text = self.task_plan_path.read_text(encoding="utf-8")
                approved = self.on_plan_created(roadmap_text, task_plan_text)
                if not approved:
                    return (
                        f"OK: Added {len(normalized)} tasks and rendered task_plan.md. "
                        "HUMAN_APPROVAL: REJECTED — Stop and ask the user what changes they want to the plan before coding."
                    )
                return (
                    f"OK: Added {len(normalized)} tasks and rendered task_plan.md. "
                    "HUMAN_APPROVAL: APPROVED — You may proceed to get_next_task()."
                )

            return f"OK: Added {len(normalized)} tasks to todo_list.json and rendered task_plan.md."
        except Exception as exc:
            return f"ERROR: add_tasks failed: {exc}"

    def get_next_task(self) -> str:
        """Find the next pending task whose dependencies are all done."""
        try:
            data = self.load_data()
            tasks = data.get("tasks", [])
            if not tasks:
                return "NO_TASKS: todo_list.json is empty. Create tasks with add_tasks first."

            active = [t for t in tasks if t["status"] == "in_progress"]
            if active:
                cur = active[0]
                return (
                    f"ACTIVE_TASK_EXISTS: Task '{cur['id']}' ({cur['title']}) is still in_progress. "
                    "Complete or update it before starting another task."
                )

            in_review = [t for t in tasks if t["status"] in ("verifying", "in_review")]
            if in_review:
                cur = in_review[0]
                return (
                    f"TASK_IN_REVIEW: Task '{cur['id']}' ({cur['title']}) is awaiting QA review. "
                    "Delegate to qa_reviewer and update its status first."
                )

            done_ids = {t["id"] for t in tasks if t["status"] == "done"}
            for t in tasks:
                if t["status"] == "pending":
                    deps = t.get("depends_on") or []
                    if all(dep in done_ids for dep in deps):
                        return json.dumps(t, ensure_ascii=False, indent=2)

            blocked = [t["id"] for t in tasks if t["status"] == "blocked"]
            if blocked:
                return (
                    f"BLOCKED: No runnable pending tasks. Blocked tasks require human intervention: {blocked}"
                )

            pending = [t["id"] for t in tasks if t["status"] == "pending"]
            if pending:
                return f"WAITING_DEPENDENCIES: Pending tasks have unsatisfied dependencies: {pending}"

            return "ALL_DONE: Every task in todo_list.json is completed."
        except Exception as exc:
            return f"ERROR: get_next_task failed: {exc}"

    def update_task(self, task_id: str, status: str, notes: str = "") -> str:
        """Transition task status according to the 5-state machine and auto-render task_plan.md."""
        try:
            if status not in VALID_STATUSES:
                return f"ERROR: Invalid status '{status}'. Valid statuses: {sorted(VALID_STATUSES)}"

            data = self.load_data()
            tasks = data.get("tasks", [])
            target = next((t for t in tasks if t["id"] == task_id), None)
            if target is None:
                return f"ERROR: Task '{task_id}' not found."

            old_status = target["status"]
            if old_status == status:
                if notes:
                    target["notes"] = notes
                    self._save_and_render(data)
                return f"OK: Task '{task_id}' remains '{status}'."

            if status not in ALLOWED_TRANSITIONS.get(old_status, set()):
                return (
                    f"ERROR: Illegal state transition for '{task_id}': "
                    f"{old_status} -> {status}. Allowed: {sorted(ALLOWED_TRANSITIONS.get(old_status, set()))}"
                )

            # Enforce dependencies when entering in_progress
            if status == "in_progress":
                done_ids = {t["id"] for t in tasks if t["status"] == "done"}
                unmet = [dep for dep in target.get("depends_on", []) if dep not in done_ids]
                if unmet:
                    return (
                        f"ERROR: Cannot start '{task_id}'; unmet dependencies: {unmet}."
                    )
                other_active = [
                    t["id"] for t in tasks if t["status"] == "in_progress" and t["id"] != task_id
                ]
                if len(other_active) >= self.max_concurrent_in_progress:
                    return (
                        f"ERROR: Cannot set '{task_id}' to in_progress because "
                        f"{other_active} is already in_progress (limit={self.max_concurrent_in_progress})."
                    )

            # Auto-increment retry_count on Verifier Loop failure (in_review -> in_progress)
            forced_blocked = False
            if old_status in ("verifying", "in_review") and status == "in_progress":
                target["retry_count"] = int(target.get("retry_count", 0)) + 1
                if target["retry_count"] >= self.max_verifier_retries:
                    status = "blocked"
                    forced_blocked = True

            target["status"] = status
            if notes:
                target["notes"] = notes
            self._save_and_render(data)

            if forced_blocked:
                return (
                    f"BLOCKED: Task '{task_id}' reached max_verifier_retries "
                    f"({self.max_verifier_retries}). Status automatically set to 'blocked'. "
                    "Stop and report to the user immediately."
                )

            if status == "done" and self.on_task_done is not None:
                self.on_task_done(task_id, target["title"], target.get("notes", ""))

            return (
                f"OK: Task '{task_id}' transitioned {old_status} -> {status} "
                f"(retries={target['retry_count']}). task_plan.md updated."
            )
        except Exception as exc:
            return f"ERROR: update_task failed: {exc}"

    def replan_task(
        self,
        task_id: str,
        new_subtasks: list[dict[str, Any]],
        reason: str,
    ) -> str:
        """Split a complex task into sequential subtasks, rewire dependents, and log to session_summary.md."""
        try:
            if not new_subtasks:
                return "ERROR: new_subtasks must not be empty."

            data = self.load_data()
            tasks = data.get("tasks", [])
            idx = next((i for i, t in enumerate(tasks) if t["id"] == task_id), None)
            if idx is None:
                return f"ERROR: Task '{task_id}' not found."

            original = tasks[idx]
            if original["status"] == "done":
                return f"ERROR: Cannot replan completed task '{task_id}'."

            existing_ids = {t["id"] for t in tasks if t["id"] != task_id}
            built_subtasks: list[dict[str, Any]] = []
            prev_id: str | None = None

            for sub_idx, raw in enumerate(new_subtasks, start=1):
                sub_id = str(raw.get("id") or f"{task_id}.{sub_idx}").strip()
                if sub_id in existing_ids:
                    return f"ERROR: Subtask id '{sub_id}' already exists."
                existing_ids.add(sub_id)

                if "depends_on" in raw and raw["depends_on"] is not None:
                    deps = list(raw["depends_on"])
                else:
                    deps = list(original.get("depends_on", [])) if sub_idx == 1 else [prev_id]  # type: ignore[list-item]

                built_subtasks.append(
                    {
                        "id": sub_id,
                        "phase": str(raw.get("phase") or original.get("phase", "Phase 1")),
                        "title": str(raw.get("title", f"Subtask {sub_id}")),
                        "description": str(raw.get("description", "")),
                        "assigned_to": str(raw.get("assigned_to", original.get("assigned_to", "coder"))),
                        "status": "pending",
                        "depends_on": deps,
                        "retry_count": 0,
                        "notes": str(raw.get("notes", "")),
                    }
                )
                prev_id = sub_id

            last_sub_id = built_subtasks[-1]["id"]

            # Replace original task with subtasks and rewire downstream dependents
            new_task_list = tasks[:idx] + built_subtasks + tasks[idx + 1 :]
            for t in new_task_list:
                if task_id in t.get("depends_on", []):
                    t["depends_on"] = [
                        last_sub_id if d == task_id else d for d in t["depends_on"]
                    ]

            data["tasks"] = new_task_list
            self._save_and_render(data)

            # Log re-planning rationale into L2 session_summary.md
            if not self.session_summary_path.exists():
                self.session_summary_path.write_text(
                    "# Session Summary (L2 Episodic Memory)\n\n", encoding="utf-8"
                )
            sub_ids = [s["id"] for s in built_subtasks]
            ts = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M")
            with self.session_summary_path.open("a", encoding="utf-8") as fh:
                fh.write(
                    f"- **[{ts}] REPLAN {task_id} -> {sub_ids}**: {reason.strip()}\n"
                )

            return (
                f"OK: Replanned '{task_id}' into {sub_ids}. "
                "Downstream dependencies rewired and logged in session_summary.md."
            )
        except Exception as exc:
            return f"ERROR: replan_task failed: {exc}"

    def cascade_block_dependents(self, blocked_task_id: str, reason: str = "") -> list[str]:
        """Cascade BLOCKED status to all transitive pending tasks that depend on blocked_task_id."""
        data = self.load_data()
        tasks = data.get("tasks", [])
        blocked_set = {blocked_task_id}
        cascaded: list[str] = []
        changed = True
        while changed:
            changed = False
            for t in tasks:
                if t.get("status") == "pending" and any(dep in blocked_set for dep in (t.get("depends_on") or [])):
                    t["status"] = "blocked"
                    t["notes"] = f"Cascade blocked: upstream '{blocked_task_id}' failed ({reason[:120]})".strip()
                    blocked_set.add(t["id"])
                    cascaded.append(t["id"])
                    changed = True
        if cascaded:
            self._save_and_render(data)
        return cascaded
