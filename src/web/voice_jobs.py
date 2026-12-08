"""Parallel Non-Blocking Background Job Manager for Prisma Voice Commander (v140)."""

from __future__ import annotations

import secrets
import threading
from datetime import datetime, timezone
from typing import Any


class VoiceJobManager:
    """Dispatches independent parallel background Prisma tasks from Voice Mode without blocking speech."""

    def __init__(self, max_history: int = 40) -> None:
        self._lock = threading.RLock()
        self._jobs: list[dict[str, Any]] = []
        self._by_id: dict[str, dict[str, Any]] = {}
        self._max_history = max(10, int(max_history))

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(timezone.utc).astimezone().isoformat()

    def dispatch_job(
        self,
        ctx: Any,
        title: str,
        task: str,
        profile_id: str | None = None,
        parent_session_id: str = "",
        allow_parallel: bool = False,
    ) -> dict[str, Any]:
        """Create an isolated background session & worker thread and return immediately.

        When `parent_session_id` is provided and `allow_parallel` is False, guards against
        stacking a conflicting second edit job while an earlier job in the same room is still active.
        """
        clean_task = str(task or "").strip()
        if not clean_task:
            return {"ok": False, "error": "Task instruction is required"}
        clean_title = str(title or "").strip() or (clean_task[:42] + ("…" if len(clean_task) > 42 else ""))
        prof = str(profile_id or ctx.orchestrator.active_profile or "prisma").strip().lower() or "prisma"
        parent_sid = str(parent_session_id or "").strip()

        if parent_sid and not allow_parallel:
            with self._lock:
                active_same_room = [
                    self._enrich_job(ctx, r)
                    for r in self._jobs
                    if r.get("parent_session_id") == parent_sid and r.get("status") in ("running", "awaiting_approval")
                ]
            if active_same_room:
                active_summary = [
                    {"job_id": j["job_id"], "title": j["title"], "status": j["status"]}
                    for j in active_same_room
                ]
                first = active_same_room[0]
                return {
                    "ok": False,
                    "busy": True,
                    "active_jobs": active_summary,
                    "error": (
                        f"A background job is already running in this room: '{first['title']}' (ID {first['job_id']}, status {first['status']}). "
                        "Wait for it to finish or check status with check_voice_jobs to avoid file conflicts."
                    ),
                }

        # Attach parent room's Project Prompt (.md) if available so background worker follows exact project rules
        worker_task = clean_task
        if parent_sid:
            from src.memory.room_prompt import read_room_prompt
            rp = read_room_prompt(ctx.orchestrator.memory_dir, parent_sid, prof)
            if rp.get("content"):
                worker_task = (
                    f"<ROOM_PROJECT_PROMPT file=\"{rp['rel_path']}\">\n"
                    f"{str(rp['content'])[:4000]}\n"
                    f"</ROOM_PROJECT_PROMPT>\n\n{clean_task}"
                )

        job_id = f"vj_{secrets.token_hex(4)}"

        sess = ctx.orchestrator.session_manager.create_session(
            title=f"🎙️ {clean_title}",
            profile_id=prof,
            channel="voice_job",
            activate=False,
        )
        job_sid = str(sess.get("id") or f"vjs_{job_id}")

        record: dict[str, Any] = {
            "job_id": job_id,
            "title": clean_title,
            "task": clean_task,
            "profile_id": prof,
            "session_id": job_sid,
            "parent_session_id": parent_sid,
            "status": "running",
            "created_at": self._now_iso(),
            "finished_at": "",
            "result": "",
            "error": "",
        }
        with self._lock:
            self._jobs.insert(0, record)
            self._by_id[job_id] = record
            if len(self._jobs) > self._max_history:
                old = self._jobs.pop()
                self._by_id.pop(old["job_id"], None)

        def _worker() -> None:
            try:
                res = ctx.execute_chat(
                    worker_task,
                    role=prof,
                    channel="voice_job",
                    session_id=job_sid,
                )
                reply = str((res or {}).get("reply") or "").strip()
                err = str((res or {}).get("error") or "").strip()
                with self._lock:
                    record["finished_at"] = self._now_iso()
                    if err and not reply:
                        record["status"] = "error"
                        record["error"] = err
                    else:
                        record["status"] = "completed"
                        record["result"] = reply or "Completed successfully"
            except Exception as exc:
                with self._lock:
                    record["finished_at"] = self._now_iso()
                    record["status"] = "error"
                    record["error"] = str(exc)

        th = threading.Thread(target=_worker, name=f"Prisma-VoiceJob-{job_id}", daemon=True)
        th.start()
        return {
            "ok": True,
            "job_id": job_id,
            "title": clean_title,
            "profile_id": prof,
            "session_id": job_sid,
            "status": "running",
            "message": f"Dispatched job '{clean_title}' (ID {job_id}) to @{prof} in background",
        }

    def _enrich_job(self, ctx: Any, rec: dict[str, Any]) -> dict[str, Any]:
        snap = dict(rec)
        snap["pending_approval"] = None
        if snap.get("status") == "running":
            try:
                ctrl = ctx.get_controller(snap["session_id"])
                pa = getattr(ctrl, "pending_approval", None)
                if pa:
                    snap["status"] = "awaiting_approval"
                    snap["pending_approval"] = dict(pa) if isinstance(pa, dict) else {"command": str(pa)}
            except Exception:
                pass
        return snap

    def list_jobs(self, ctx: Any, limit: int = 20) -> list[dict[str, Any]]:
        with self._lock:
            items = list(self._jobs[: max(1, int(limit))])
        return [self._enrich_job(ctx, rec) for rec in items]

    def get_job(self, ctx: Any, job_id: str) -> dict[str, Any] | None:
        with self._lock:
            rec = self._by_id.get(str(job_id or "").strip())
        return self._enrich_job(ctx, rec) if rec else None

    def approve_job(
        self,
        ctx: Any,
        job_id: str,
        approved: bool = True,
        allow_always: bool = False,
    ) -> dict[str, Any]:
        with self._lock:
            rec = self._by_id.get(str(job_id or "").strip())
        if not rec:
            return {"ok": False, "error": f"Job ID '{job_id}' not found"}
        try:
            ctrl = ctx.get_controller(rec["session_id"])
            res = ctrl.resolve_approval(approved=bool(approved), allow_always=bool(allow_always))
            return {
                "ok": True,
                "job_id": rec["job_id"],
                "title": rec["title"],
                "approved": bool(approved),
                "detail": res,
            }
        except Exception as exc:
            return {"ok": False, "job_id": rec["job_id"], "error": str(exc)}
