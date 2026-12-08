from __future__ import annotations

import html as _html_lib
import http.cookiejar
import json
import re
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable
from src.updater import apply_safe_update
DEFAULT_GDRIVE_FOLDER_ID = "1so45BF_3DovBf_hiXDW6E2IHZePbotlQ"


_SEMVER_RE = re.compile(
    r"(?:^|[^a-zA-Z0-9])v?(\d{1,3})\.(\d{1,3})\.(\d{1,3})(?:[-.]?(alpha|a|beta|b|rc)[-.]?(\d{1,3})?)?(?=[^a-zA-Z0-9]|$)",
    re.IGNORECASE,
)


def parse_version_num(ver_str: str) -> int:
    """Extract comparable numeric rank for both SemVer (e.g. 'v1.0.0-alpha.1') and legacy ('v196', '307')."""
    if not ver_str:
        return 0
    s = str(ver_str).strip()
    sm = _SEMVER_RE.search(s)
    if sm:
        major, minor, patch = int(sm.group(1)), int(sm.group(2)), int(sm.group(3))
        pre_tag = (sm.group(4) or "").lower()
        pre_num = min(int(sm.group(5) or 0), 99)
        stage_rank = 4
        if pre_tag in ("alpha", "a"):
            stage_rank = 1
        elif pre_tag in ("beta", "b"):
            stage_rank = 2
        elif pre_tag == "rc":
            stage_rank = 3
        return 1_000_000_000 + major * 10_000_000 + minor * 100_000 + patch * 1_000 + stage_rank * 100 + pre_num
    m = re.search(r"(?:^|[^a-zA-Z0-9])v(\d{1,6})(?:[^0-9]|$)", s, re.IGNORECASE)
    if m:
        return int(m.group(1))
    m2 = re.search(r"(\d{1,6})", s)
    return int(m2.group(1)) if m2 else 0


def extract_version_label(ver_str: str) -> str:
    """Extract clean display version label such as 'v1.0.0-alpha.1' or legacy 'v196'."""
    s = str(ver_str or "").strip()
    if not s:
        return ""
    sm = _SEMVER_RE.search(s)
    if sm:
        major, minor, patch = int(sm.group(1)), int(sm.group(2)), int(sm.group(3))
        pre_tag = (sm.group(4) or "").lower()
        pre_num = sm.group(5)
        base = f"v{major}.{minor}.{patch}"
        if pre_tag:
            norm = {"a": "alpha", "b": "beta"}.get(pre_tag, pre_tag)
            return f"{base}-{norm}.{int(pre_num)}" if pre_num is not None else f"{base}-{norm}"
        return base
    vnum = parse_version_num(s)
    return f"v{vnum}" if vnum > 0 else s


def extract_gdrive_folder_id(raw: str) -> str:
    """Normalize a Google Drive folder URL or raw ID into a folder ID."""
    s = str(raw or "").strip()
    if not s:
        return ""
    m = re.search(r"/folders/([a-zA-Z0-9_-]{10,})", s)
    if m:
        return m.group(1)
    m2 = re.search(r"[?&]id=([a-zA-Z0-9_-]{10,})", s)
    if m2:
        return m2.group(1)
    if re.fullmatch(r"[a-zA-Z0-9_-]{10,}", s):
        return s
    return s


def normalize_github_repo(raw: str) -> str:
    """Normalize 'https://github.com/owner/repo' or 'owner/repo' -> 'owner/repo'."""
    s = str(raw or "").strip().rstrip("/")
    if not s:
        return ""
    s = re.sub(r"\.git$", "", s)
    m = re.search(r"github\.com[:/]([^/]+/[^/]+)$", s, re.IGNORECASE)
    if m:
        return m.group(1)
    return s

