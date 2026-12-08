"""Modular mixin part 03 for CronManager."""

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


class CronManagerMixin03:
    def manage_cron_tool(
        self,
        action: str = "list",
        profile_id: str = "",
        job_id: str = "",
        name: str = "",
        prompt: str = "",
        schedule_type: str = "daily",
        schedule_value: str = "08:00",
        weekdays: str = "",
        enabled: bool = True,
        notify_channel: str = "",
        notify_chat_id: str = "",
    ) -> str:
        """Unified AI self-management tool for creating, listing, running, toggling, and deleting per-profile AI Cron Jobs."""
        act = (action or "list").strip().lower()
        pid = self._safe_profile(profile_id or getattr(self.orch, "active_profile", "orchestrator"))

        if act == "list":
            jobs = self.list_jobs(profile_id=pid if profile_id else None)
            if not jobs:
                return f"ยังไม่มี Cron Job ในโปรไฟล์ @{pid}"
            lines = [f"รายการ AI Cron Job ({'@' + pid if profile_id else 'ทุกโปรไฟล์'}):"]
            for j in jobs:
                st = "เปิด" if j.get("enabled") else "ปิด"
                sched = f"{j['schedule_type']}={j['schedule_value']}" + (f" ({j['weekdays']})" if j.get("weekdays") else "")
                lines.append(
                    f"- `{j['id']}` [@{j['profile_id']}] **{j['name']}** ({st} · {sched} · รันแล้ว {j.get('run_count', 0)} ครั้ง)\n"
                    f"  Prompt: {j['prompt'][:120]}"
                )
            return "\n".join(lines)

        if act == "create":
            job = self.create_job(
                profile_id=pid,
                name=name or "AI Cron Task",
                prompt=prompt,
                schedule_type=schedule_type,
                schedule_value=schedule_value,
                weekdays=weekdays,
                enabled=enabled,
                notify_channel=notify_channel,
                notify_chat_id=notify_chat_id,
            )
            return f"OK: สร้าง AI Cron Job `{job['id']}` ('{job['name']}') ให้โปรไฟล์ @{pid} แล้ว ({job['schedule_type']}={job['schedule_value']})"

        if act in ("enable", "disable"):
            if not job_id:
                return "ERROR: กรุณาระบุ job_id"
            j = self.update_job(pid, job_id, {"enabled": act == "enable"})
            return f"OK: {'เปิดใช้งาน' if j['enabled'] else 'ปิดใช้งาน'} Cron Job `{job_id}` ของ @{pid} แล้ว"

        if act == "delete":
            if not job_id:
                return "ERROR: กรุณาระบุ job_id"
            ok = self.delete_job(pid, job_id)
            return f"OK: ลบ Cron Job `{job_id}` แล้ว" if ok else f"ERROR: ไม่พบ Cron Job `{job_id}`"

        if act == "run":
            if not job_id:
                return "ERROR: กรุณาระบุ job_id"
            res = self.run_job_now(pid, job_id)
            return f"OK: รัน Cron Job `{job_id}` เสร็จสิ้น ({res['status']}, {res['elapsed_ms']}ms)\n\n{res['reply'][:1000]}"

        if act == "history":
            runs = self.read_recent_runs(pid, limit=8)
            if not runs:
                return f"ยังไม่มีประวัติการรัน Cron Job ของ @{pid}"
            return "\n".join(
                f"- [{r['ts']}] `{r['job_id']}` {r['job_name']} ({r['status']}, {r['elapsed_ms']}ms): {r['reply'][:140]}"
                for r in runs
            )

        return f"ERROR: ไม่รองรับ action '{action}' (ใช้ได้: list, create, enable, disable, delete, run, history)"

