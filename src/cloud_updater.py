"""Cloud Auto-Updater for Prisma (Google Drive Folder & GitHub Releases).

Supports:
1. Google Drive shared folder (zero-setup via embeddedfolderview HTML or Drive API v3 with optional key)
2. GitHub Releases / Tags (ready for future Git workflow, with optional PAT for private repos)
3. Safe in-place update via src.updater.apply_safe_update (100% preserves config, memory, profiles, skills)
"""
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

from src.cloud_updater_parts.models import parse_version_num, extract_gdrive_folder_id, normalize_github_repo
from src.cloud_updater_parts.gdrive_and_config import CloudAutoUpdaterMixin01
from src.cloud_updater_parts.github_and_apply import CloudAutoUpdaterMixin02


class CloudAutoUpdater(CloudAutoUpdaterMixin01, CloudAutoUpdaterMixin02):
    """Manages Cloud Auto-Update configuration, version checking, downloading, and applying."""

    def __init__(
        self,
        project_root: str | Path,
        current_version_fn: Callable[[], str],
        on_update_found: Callable[[dict[str, Any]], None] | None = None,
        on_request_restart: Callable[[float], None] | None = None,
    ):
        self.project_root = Path(project_root).resolve()
        self.config_file = self.project_root / "workspace_memory" / "cloud_updater.json"
        self.current_version_fn = current_version_fn
        self.on_update_found = on_update_found
        self.on_request_restart = on_request_restart
        self._lock = threading.Lock()
        self._stop_evt = threading.Event()
        self._thread: threading.Thread | None = None

        self.is_checking = False
        self.is_updating = False
        self.last_check_at = ""
        self.last_error = ""
        self.latest_found: dict[str, Any] | None = None
        self._notified_ver = 0
        self.config = self._load_config()

