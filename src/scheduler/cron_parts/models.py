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


def _match_cron_field(field: str, value: int, min_v: int, max_v: int) -> bool:
    """Match a single 5-field cron token (*, */n, a, a-b, a-b/n, comma lists)."""
    field = field.strip()
    if field == "*":
        return True
    for part in field.split(","):
        part = part.strip()
        if not part:
            continue
        step = 1
        if "/" in part:
            base, step_s = part.split("/", 1)
            try:
                step = max(1, int(step_s))
            except ValueError:
                return False
        else:
            base = part
        if base == "*":
            if (value - min_v) % step == 0:
                return True
        elif "-" in base:
            a_s, b_s = base.split("-", 1)
            try:
                a, b = int(a_s), int(b_s)
            except ValueError:
                return False
            if a <= value <= b and (value - a) % step == 0:
                return True
        else:
            try:
                if int(base) == value:
                    return True
            except ValueError:
                return False
    return False


def cron_matches(expr: str, dt: datetime) -> bool:
    """Return True if a standard 5-field cron expression ('min hour dom month dow') matches dt.
    Note: cron dow uses 0 or 7 = Sunday, 1 = Monday .. 6 = Saturday.
    """
    parts = (expr or "").strip().split()
    if len(parts) != 5:
        return False
    cron_dow = (dt.weekday() + 1) % 7  # Python Mon=0..Sun=6 -> Cron Sun=0, Mon=1..Sat=6
    dow_ok = _match_cron_field(parts[4], cron_dow, 0, 7) or (cron_dow == 0 and _match_cron_field(parts[4], 7, 0, 7))
    return (
        _match_cron_field(parts[0], dt.minute, 0, 59)
        and _match_cron_field(parts[1], dt.hour, 0, 23)
        and _match_cron_field(parts[2], dt.day, 1, 31)
        and _match_cron_field(parts[3], dt.month, 1, 12)
        and dow_ok
    )

