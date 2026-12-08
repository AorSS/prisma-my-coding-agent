"""Modular mixin part 02 for CloudAutoUpdater."""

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

from src.cloud_updater_parts.models import parse_version_num, extract_version_label, extract_gdrive_folder_id, normalize_github_repo


class CloudAutoUpdaterMixin02:
    def _check_github(self) -> dict[str, Any]:
        repo = normalize_github_repo(self.config.get("github_repo", ""))
        if not repo or "/" not in repo:
            raise ValueError("ยังไม่ได้ระบุ GitHub Repository (รูปแบบ เช่น username/my-coding-agent)")
        token = str(self.config.get("github_token") or "").strip()
        headers = {"Accept": "application/vnd.github+json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"

        rel: dict[str, Any] | None = None
        try:
            raw = self._http_get_text(f"https://api.github.com/repos/{repo}/releases/latest", headers=headers)
            rel = json.loads(raw)
        except urllib.error.HTTPError as he:
            if he.code != 404:
                raise
            raw_list = self._http_get_text(f"https://api.github.com/repos/{repo}/releases?per_page=5", headers=headers)
            arr = json.loads(raw_list)
            if isinstance(arr, list) and arr:
                rel = arr[0]

        if not rel:
            # Fallback to latest tag zipball
            tags = json.loads(self._http_get_text(f"https://api.github.com/repos/{repo}/tags?per_page=5", headers=headers))
            if not tags:
                raise FileNotFoundError(f"ไม่พบ Release หรือ Tag ใน GitHub repo '{repo}'")
            tag_name = str(tags[0].get("name") or "")
            vnum = parse_version_num(tag_name)
            return {
                "id": tag_name,
                "name": f"{repo.split('/')[-1]}-{tag_name}.zip",
                "version": extract_version_label(tag_name),
                "version_num": vnum,
                "size_bytes": 0,
                "download_url": str(tags[0].get("zipball_url") or ""),
                "view_url": f"https://github.com/{repo}/releases/tag/{tag_name}",
                "source": "github",
            }

        tag_name = str(rel.get("tag_name") or rel.get("name") or "")
        vnum = parse_version_num(tag_name)
        dl_url = ""
        asset_name = f"{repo.split('/')[-1]}-{tag_name}.zip"
        size_b = 0
        for a in (rel.get("assets") or []):
            aname = str(a.get("name") or "")
            if aname.lower().endswith(".zip"):
                dl_url = str(a.get("browser_download_url") or a.get("url") or "")
                asset_name = aname
                size_b = int(a.get("size") or 0)
                break
        if not dl_url:
            dl_url = str(rel.get("zipball_url") or "")

        return {
            "id": tag_name,
            "name": asset_name,
            "version": extract_version_label(tag_name),
            "version_num": vnum,
            "size_bytes": size_b,
            "download_url": dl_url,
            "view_url": str(rel.get("html_url") or f"https://github.com/{repo}/releases"),
            "source": "github",
        }

    def _download_github_file(self, url: str, dest_zip: Path) -> None:
        token = str(self.config.get("github_token") or "").strip()
        headers = {
            "User-Agent": "PrismaAutoUpdater/1.0",
            "Accept": "application/octet-stream, application/zip, */*",
        }
        if token:
            headers["Authorization"] = f"Bearer {token}"
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = resp.read()
        if data[:2] != b"PK":
            raise RuntimeError("ไฟล์ที่ดาวน์โหลดจาก GitHub ไม่ใช่ไฟล์ .zip ที่สมบูรณ์")
        dest_zip.write_bytes(data)

    def check_now(self) -> dict[str, Any]:
        with self._lock:
            self.is_checking = True
            self.last_error = ""
            src = str(self.config.get("source") or "gdrive")
        try:
            if src == "off":
                self.latest_found = None
                self.last_check_at = time.strftime("%Y-%m-%dT%H:%M:%S")
                return self.get_status()
            if src == "github":
                cand = self._check_github()
            else:
                cand = self._check_gdrive()
            self.latest_found = cand
            self.last_check_at = time.strftime("%Y-%m-%dT%H:%M:%S")
            cur_num = parse_version_num(str(self.current_version_fn() or "v0"))
            if cand and int(cand.get("version_num") or 0) > cur_num and int(cand["version_num"]) > self._notified_ver:
                self._notified_ver = int(cand["version_num"])
                if self.on_update_found:
                    try:
                        self.on_update_found(cand)
                    except Exception:
                        pass
            return self.get_status()
        except Exception as exc:
            self.last_error = str(exc)
            self.last_check_at = time.strftime("%Y-%m-%dT%H:%M:%S")
            return self.get_status()
        finally:
            self.is_checking = False

    def apply_cloud_update(self, auto_restart: bool = True) -> dict[str, Any]:
        if self.is_updating:
            raise RuntimeError("กำลังอัปเดตระบบอยู่ กรุณารอสักครู่")
        self.is_updating = True
        try:
            st = self.check_now()
            if st.get("last_error"):
                raise RuntimeError(st["last_error"])
            latest = st.get("latest")
            if not latest:
                raise RuntimeError("ไม่พบแพ็กเกจอัปเดตจากแหล่งที่ตั้งค่าไว้")

            with tempfile.TemporaryDirectory(prefix="prisma_cloud_upd_") as td:
                zip_path = Path(td) / "cloud_release.zip"
                if latest.get("source") == "github":
                    self._download_github_file(str(latest["download_url"]), zip_path)
                else:
                    self._download_gdrive_file(str(latest["id"]), zip_path)

                res = apply_safe_update(project_root=self.project_root, source_path=zip_path, dry_run=False)
                res["cloud_release"] = latest
                if auto_restart and (res.get("updated_count", 0) > 0 or res.get("deleted_count", 0) > 0) and self.on_request_restart:
                    self.on_request_restart(1.2)
                    res["restarting"] = True
                return res
        finally:
            self.is_updating = False

    def apply_now(self, auto_restart: bool = True) -> dict[str, Any]:
        """Alias for apply_cloud_update() for backward compatibility."""
        return self.apply_cloud_update(auto_restart=auto_restart)

    def start_background_loop(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_evt.clear()

        def _worker() -> None:
            # Initial check 20s after boot
            if self._stop_evt.wait(20.0):
                return
            while not self._stop_evt.is_set():
                try:
                    if self.config.get("source") != "off" and self.config.get("auto_check"):
                        st = self.check_now()
                        if st.get("has_update") and self.config.get("auto_apply") and not self.is_updating:
                            self.apply_cloud_update(auto_restart=True)
                except Exception:
                    pass
                interval_s = max(300.0, float(int(self.config.get("check_interval_min") or 30) * 60))
                if self._stop_evt.wait(interval_s):
                    break

        self._thread = threading.Thread(target=_worker, name="PrismaCloudAutoUpdater", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_evt.set()

