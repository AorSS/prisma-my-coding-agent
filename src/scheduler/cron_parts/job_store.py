"""Modular mixin part 01 for CronManager."""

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


class CronManagerMixin01:
    @staticmethod
    def _now() -> datetime:
        return datetime.now(timezone.utc).astimezone()

    @classmethod
    def _now_iso(cls) -> str:
        return cls._now().isoformat(timespec="seconds")

    @staticmethod
    def _safe_profile(profile_id: str | None) -> str:
        s = re.sub(r"[^a-zA-Z0-9_-]+", "_", (profile_id or "orchestrator").strip().lower()).strip("_")
        return s or "orchestrator"

    def _jobs_path(self, profile_id: str) -> Path:
        return self.orch.memory.get_agent_dir(self._safe_profile(profile_id)) / "cron_jobs.json"

    def _runs_path(self, profile_id: str) -> Path:
        return self.orch.memory.get_agent_dir(self._safe_profile(profile_id)) / "cron_runs.jsonl"

    @staticmethod
    def _write_json_atomic(path: Path, data: Any) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, path)

    def _load_profile_jobs(self, profile_id: str) -> list[dict[str, Any]]:
        path = self._jobs_path(profile_id)
        if not path.exists():
            return []
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return list(data) if isinstance(data, list) else []
        except Exception:
            return []

    def _save_profile_jobs(self, profile_id: str, jobs: list[dict[str, Any]]) -> None:
        self._write_json_atomic(self._jobs_path(profile_id), jobs)

    def list_jobs(self, profile_id: str | None = None) -> list[dict[str, Any]]:
        """List cron jobs for a specific profile, or across all profiles if profile_id is None."""
        with self._lock:
            if profile_id:
                return self._load_profile_jobs(profile_id)
            out: list[dict[str, Any]] = []
            seen_profiles: set[str] = set()
            for p in self.orch.list_profiles():
                seen_profiles.add(p["name"])
            agents_root = self.orch.memory.agents_dir
            if agents_root.exists():
                for d in sorted(agents_root.iterdir()):
                    if d.is_dir() and (d / "cron_jobs.json").exists():
                        seen_profiles.add(d.name)
            for pid in sorted(seen_profiles):
                out.extend(self._load_profile_jobs(pid))
            return out

    def create_job(
        self,
        profile_id: str,
        name: str,
        prompt: str,
        schedule_type: str = "daily",       # interval | daily | cron
        schedule_value: str = "08:00",      # minutes (interval) | HH:MM (daily) | 5-field cron expr
        weekdays: str = "",                 # optional e.g. "mon,tue,wed,thu,fri"
        enabled: bool = True,
        notify_channel: str = "",           # optional e.g. "telegram"
        notify_chat_id: str = "",           # optional Telegram chat_id
    ) -> dict[str, Any]:
        pid = self._safe_profile(profile_id)
        clean_name = (name or "").strip() or "AI Scheduled Task"
        clean_prompt = (prompt or "").strip()
        if not clean_prompt:
            raise ValueError("กรุณาระบุคำสั่ง (Prompt) ที่ต้องการให้ AI ทำตามเวลา")

        stype = (schedule_type or "daily").strip().lower()
        if stype not in ("interval", "daily", "cron"):
            raise ValueError("schedule_type ต้องเป็น 'interval', 'daily', หรือ 'cron'")

        sval = str(schedule_value or "").strip()
        if stype == "interval":
            try:
                mins = int(sval)
                if mins < 1:
                    raise ValueError()
                sval = str(mins)
            except ValueError:
                raise ValueError("โหมด interval ต้องระบุจำนวนนาทีเป็นตัวเลข >= 1 (เช่น 30, 60)")
        elif stype == "daily":
            if not re.match(r"^\d{1,2}:\d{2}$", sval):
                raise ValueError("โหมด daily ต้องระบุเวลาเป็น HH:MM เช่น 08:00 หรือ 21:30")
            hh, mm = [int(x) for x in sval.split(":")]
            if not (0 <= hh <= 23 and 0 <= mm <= 59):
                raise ValueError("เวลาไม่ถูกต้อง (ชั่วโมง 00-23, นาที 00-59)")
            sval = f"{hh:02d}:{mm:02d}"
        elif stype == "cron":
            if len(sval.split()) != 5:
                raise ValueError("โหมด cron ต้องมี 5 ช่อง เช่น '0 8 * * 1-5' (นาที ชั่วโมง วัน เดือน วันในสัปดาห์)")

        job: dict[str, Any] = {
            "id": f"cron_{secrets.token_hex(3)}",
            "profile_id": pid,
            "name": clean_name[:80],
            "prompt": clean_prompt,
            "schedule_type": stype,
            "schedule_value": sval,
            "weekdays": (weekdays or "").strip().lower(),
            "enabled": bool(enabled),
            "notify_channel": (notify_channel or "").strip().lower(),
            "notify_chat_id": str(notify_chat_id or "").strip(),
            "created_at": self._now_iso(),
            "last_run_at": "",
            "last_run_minute": "",
            "last_run_ts": 0.0,
            "run_count": 0,
            "last_status": "idle",
            "last_reply_preview": "",
        }
        with self._lock:
            jobs = self._load_profile_jobs(pid)
            jobs.append(job)
            self._save_profile_jobs(pid, jobs)
        return job

    def update_job(self, profile_id: str, job_id: str, updates: dict[str, Any]) -> dict[str, Any]:
        pid = self._safe_profile(profile_id)
        with self._lock:
            jobs = self._load_profile_jobs(pid)
            for j in jobs:
                if j["id"] == job_id:
                    for k in ("name", "prompt", "schedule_type", "schedule_value", "weekdays", "enabled", "notify_channel", "notify_chat_id"):
                        if k in updates and updates[k] is not None:
                            j[k] = updates[k]
                    self._save_profile_jobs(pid, jobs)
                    return dict(j)
        raise KeyError(f"ไม่พบ Cron Job '{job_id}' ในโปรไฟล์ @{pid}")

    def delete_job(self, profile_id: str, job_id: str) -> bool:
        pid = self._safe_profile(profile_id)
        with self._lock:
            jobs = self._load_profile_jobs(pid)
            new_jobs = [j for j in jobs if j["id"] != job_id]
            if len(new_jobs) < len(jobs):
                self._save_profile_jobs(pid, new_jobs)
                return True
        return False

    def read_recent_runs(self, profile_id: str, limit: int = 15) -> list[dict[str, Any]]:
        path = self._runs_path(profile_id)
        if not path.exists():
            return []
        lines = [ln for ln in path.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip()]
        out: list[dict[str, Any]] = []
        for ln in lines[-max(1, min(limit, 50)):]:
            try:
                out.append(json.loads(ln))
            except Exception:
                continue
        return list(reversed(out))

    def is_due(self, job: dict[str, Any], now: datetime | None = None) -> bool:
        if not job.get("enabled", True):
            return False
        dt = now or self._now()
        minute_key = dt.strftime("%Y-%m-%d %H:%M")
        if job.get("last_run_minute") == minute_key:
            return False

        stype = job.get("schedule_type", "daily")
        sval = str(job.get("schedule_value", "")).strip()

        if stype == "interval":
            try:
                mins = max(1, int(sval))
            except ValueError:
                return False
            last_ts = float(job.get("last_run_ts") or 0.0)
            if last_ts <= 0.0:
                # First run after interval has elapsed since created_at
                try:
                    created_ts = datetime.fromisoformat(job.get("created_at", "")).timestamp()
                except Exception:
                    created_ts = 0.0
                return (dt.timestamp() - created_ts) >= (mins * 60)
            return (dt.timestamp() - last_ts) >= (mins * 60)

        if stype == "daily":
            wd_raw = str(job.get("weekdays") or "").strip().lower()
            if wd_raw:
                allowed = {WEEKDAY_MAP[w.strip()] for w in wd_raw.split(",") if w.strip() in WEEKDAY_MAP}
                if allowed and dt.weekday() not in allowed:
                    return False
            return dt.strftime("%H:%M") == sval

        if stype == "cron":
            return cron_matches(sval, dt)

        return False

