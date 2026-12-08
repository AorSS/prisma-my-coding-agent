"""Modular mixin part 02 for CronManager."""

from __future__ import annotations

import json
import os
import re
import secrets
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
WEEKDAY_MAP = {
    "mon": 0, "monday": 0, "จ": 0,
    "tue": 1, "tuesday": 1, "อ": 1,
    "wed": 2, "wednesday": 2, "พ": 2,
    "thu": 3, "thursday": 3, "พฤ": 3,
    "fri": 4, "friday": 4, "ศ": 4,
    "sat": 5, "saturday": 5, "ส": 5,
    "sun": 6, "sunday": 6, "อา": 6,
}

from src.scheduler.cron_parts.models import _match_cron_field, cron_matches


class CronManagerMixin02:
    def run_job_now(self, profile_id: str, job_id: str) -> dict[str, Any]:
        """Invoke the profile's full isolated AI brain (Memory + Tools + Skills) to execute this cron job."""
        from src.agents.base_agent import BaseAgent
        from src.memory.memory_manager import MemoryManager

        pid = self._safe_profile(profile_id)
        target_job: dict[str, Any] | None = None
        with self._lock:
            for j in self._load_profile_jobs(pid):
                if j["id"] == job_id:
                    target_job = dict(j)
                    break
        if target_job is None:
            raise KeyError(f"ไม่พบ Cron Job '{job_id}' ในโปรไฟล์ @{pid}")

        run_key = f"{pid}:{job_id}"
        with self._lock:
            if run_key in self._running_jobs:
                return {"ok": False, "error": "Cron job นี้กำลังรันอยู่แล้ว"}
            self._running_jobs.add(run_key)

        t0 = time.time()
        now_dt = self._now()
        status = "ok"
        reply = ""
        tools_used: list[str] = []
        err_msg = ""

        try:
            self.orch._emit("cron", f"[Cron @{pid}] กำลังปลุกสมอง AI รันงาน: {target_job['name']}")
            # Load dedicated cron session for this profile
            cron_sess = self.orch.session_manager.find_or_create_channel_session(channel="cron", profile_id=pid)
            prof_cfg = self.orch.get_profile_config(pid)
            prof_sm = self.orch.get_profile_skill_manager(pid)
            prof_llm = self.orch.get_profile_llm_client(pid)
            sub_mem = MemoryManager(
                role=pid,
                config=prof_cfg,
                profiles_dir=self.orch.profiles_dir,
                workspace_memory_dir=self.orch.memory_dir,
                summarize_fn=self.orch.get_profile_summarize_fn(pid) if hasattr(self.orch, "get_profile_summarize_fn") else self.orch._summarize_fn,
                skill_manager=prof_sm,
            )
            sub_mem.l1_messages = list(cron_sess.get("l1_messages", []))[-10:]
            sub_mem.active_session_meta = {"id": cron_sess["id"], "title": cron_sess.get("title", ""), "channel": "cron"}

            sub_agent = BaseAgent(
                role=pid,
                config=prof_cfg,
                llm_client=prof_llm,
                memory_manager=sub_mem,
                tool_registry=self.orch.registry,
                delegation_depth=0,
                on_event=self.orch.on_event,
            )
            cron_prompt = f"[AI Cron Job: {target_job['name']} @ {now_dt.strftime('%Y-%m-%d %H:%M')}]\n{target_job['prompt']}"
            reply = sub_agent.run(cron_prompt)
            tools_used = [t.get("name", "") for t in (sub_agent.last_tool_traces or []) if t.get("name")]

            self.orch.session_manager.save_session(
                l1_messages=sub_mem.l1_messages,
                profile_id=pid,
                channel="cron",
                session_id=cron_sess["id"],
            )
            threading.Thread(
                target=self.orch.run_post_answer_self_evolution,
                kwargs={"user_prompt": target_job["prompt"], "final_reply": reply, "tool_traces": list(sub_agent.last_tool_traces), "profile_id": pid},
                name=f"CronEvolve-{pid}",
                daemon=True,
            ).start()

            # Optional Telegram push notification
            n_chan = target_job.get("notify_channel") or ""
            n_chat = target_job.get("notify_chat_id") or ""
            if n_chan and n_chat and hasattr(self.orch, "bot_bridge"):
                cfg = self.orch.bot_bridge.channels.get(n_chan)
                if cfg and cfg.type == "telegram" and cfg.enabled:
                    tok = cfg.resolved_token()
                    header = f"⏰ **[{target_job['name']} · @{pid}]**\n\n"
                    self.orch.bot_bridge._send_telegram_text(tok, n_chat, header + reply, parse_mode="HTML")
        except Exception as exc:
            status = "error"
            err_msg = str(exc)
            reply = f"ERROR: {exc}"
        finally:
            elapsed_ms = int((time.time() - t0) * 1000)
            with self._lock:
                self._running_jobs.discard(run_key)
                jobs = self._load_profile_jobs(pid)
                for j in jobs:
                    if j["id"] == job_id:
                        j["last_run_at"] = now_dt.isoformat(timespec="seconds")
                        j["last_run_minute"] = now_dt.strftime("%Y-%m-%d %H:%M")
                        j["last_run_ts"] = now_dt.timestamp()
                        j["run_count"] = int(j.get("run_count", 0)) + 1
                        j["last_status"] = status
                        j["last_reply_preview"] = reply[:260]
                        break
                self._save_profile_jobs(pid, jobs)

                # Append to profile's isolated cron_runs.jsonl
                run_rec = {
                    "ts": now_dt.isoformat(timespec="seconds"),
                    "job_id": job_id,
                    "job_name": target_job["name"],
                    "profile_id": pid,
                    "status": status,
                    "elapsed_ms": elapsed_ms,
                    "tools_used": tools_used,
                    "reply": reply[:2500],
                    "error": err_msg,
                }
                rpath = self._runs_path(pid)
                rpath.parent.mkdir(parents=True, exist_ok=True)
                with rpath.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(run_rec, ensure_ascii=False) + "\n")

            self.orch._emit("cron_done", f"[Cron @{pid}] '{target_job['name']}' เสร็จสิ้น ({status}, {elapsed_ms}ms)")

        return {
            "ok": status == "ok",
            "job_id": job_id,
            "profile_id": pid,
            "status": status,
            "elapsed_ms": elapsed_ms,
            "tools_used": tools_used,
            "reply": reply,
        }

    def tick(self, now: datetime | None = None) -> list[str]:
        """Check all profiles' cron jobs once and spawn due jobs in daemon threads. Returns list of triggered job IDs."""
        dt = now or self._now()
        triggered: list[str] = []
        for job in self.list_jobs():
            if self.is_due(job, now=dt):
                pid = job["profile_id"]
                jid = job["id"]
                triggered.append(jid)
                threading.Thread(
                    target=self.run_job_now,
                    args=(pid, jid),
                    name=f"CronRun-{pid}-{jid}",
                    daemon=True,
                ).start()
        return triggered

    def start(self, poll_seconds: float = 15.0) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_ev.clear()

        def _loop() -> None:
            while not self._stop_ev.is_set():
                try:
                    self.tick()
                except Exception:
                    pass
                self._stop_ev.wait(poll_seconds)

        self._thread = threading.Thread(target=_loop, name="AI-CronScheduler", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_ev.set()

