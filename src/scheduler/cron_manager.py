"""Per-Profile AI Cron Job Scheduler: Invokes each profile's isolated AI brain (Memory + Tools + Skills) on schedule, logs runs, persists cron sessions, and optionally pushes results to Telegram."""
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
from src.scheduler.cron_parts.job_store import CronManagerMixin01
from src.scheduler.cron_parts.scheduler_loop import CronManagerMixin02
from src.scheduler.cron_parts.cron_tool_handler import CronManagerMixin03


class CronManager(CronManagerMixin01, CronManagerMixin02, CronManagerMixin03):
    """Strictly isolated per-profile AI Cron Job scheduler stored in workspace_memory/agents/<profile>/cron_jobs.json."""

    def __init__(self, orchestrator: Any) -> None:
        self.orch = orchestrator
        self._lock = threading.RLock()
        self._stop_ev = threading.Event()
        self._thread: threading.Thread | None = None
        self._running_jobs: set[str] = set()

