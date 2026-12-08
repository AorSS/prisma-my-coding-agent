"""Modular mixin part 01 for CloudAutoUpdater."""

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


class CloudAutoUpdaterMixin01:
    def _default_config(self) -> dict[str, Any]:
        return {
            "source": "gdrive",  # "gdrive" | "github" | "off"
            "gdrive_folder": DEFAULT_GDRIVE_FOLDER_ID,
            "gdrive_api_key": "",
            "github_repo": "",
            "github_token": "",
            "github_branch": "main",
            "auto_check": True,
            "auto_apply": False,
            "check_interval_min": 30,
        }

    def _load_config(self) -> dict[str, Any]:
        cfg = self._default_config()
        if self.config_file.exists():
            try:
                saved = json.loads(self.config_file.read_text(encoding="utf-8"))
                if isinstance(saved, dict):
                    for k in cfg:
                        if k in saved and saved[k] is not None:
                            cfg[k] = saved[k]
            except Exception:
                pass
        return cfg

    def _save_config(self) -> None:
        self.config_file.parent.mkdir(parents=True, exist_ok=True)
        self.config_file.write_text(
            json.dumps(self.config, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    def update_config(self, updates: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            if "source" in updates:
                src = str(updates["source"] or "gdrive").strip().lower()
                if src in ("gdrive", "github", "off"):
                    self.config["source"] = src
            if "gdrive_folder" in updates:
                self.config["gdrive_folder"] = extract_gdrive_folder_id(str(updates["gdrive_folder"] or ""))
            if "gdrive_api_key" in updates and updates["gdrive_api_key"] is not None:
                val = str(updates["gdrive_api_key"]).strip()
                if val != "__KEEP__":
                    self.config["gdrive_api_key"] = val
            if "github_repo" in updates:
                self.config["github_repo"] = normalize_github_repo(str(updates["github_repo"] or ""))
            if "github_token" in updates and updates["github_token"] is not None:
                val = str(updates["github_token"]).strip()
                if val != "__KEEP__":
                    self.config["github_token"] = val
            if "github_branch" in updates:
                self.config["github_branch"] = str(updates["github_branch"] or "main").strip() or "main"
            if "auto_check" in updates:
                self.config["auto_check"] = bool(updates["auto_check"])
            if "auto_apply" in updates:
                self.config["auto_apply"] = bool(updates["auto_apply"])
            if "check_interval_min" in updates:
                try:
                    self.config["check_interval_min"] = max(5, min(1440, int(updates["check_interval_min"])))
                except Exception:
                    pass
            self._save_config()
        return self.get_status()

    def _mask_secret(self, s: str) -> str:
        s = str(s or "")
        if not s:
            return ""
        if len(s) <= 8:
            return "*" * len(s)
        return s[:4] + "..." + s[-4:]

    def get_status(self) -> dict[str, Any]:
        cur_ver_str = str(self.current_version_fn() or "v0")
        cur_num = parse_version_num(cur_ver_str)
        latest = dict(self.latest_found) if self.latest_found else None
        has_update = bool(latest and int(latest.get("version_num") or 0) > cur_num)
        return {
            "current_version": cur_ver_str,
            "current_version_num": cur_num,
            "has_update": has_update,
            "latest": latest,
            "is_checking": self.is_checking,
            "is_updating": self.is_updating,
            "last_check_at": self.last_check_at,
            "last_error": self.last_error,
            "config": {
                "source": self.config["source"],
                "gdrive_folder": self.config["gdrive_folder"],
                "has_gdrive_api_key": bool(self.config["gdrive_api_key"]),
                "gdrive_api_key_masked": self._mask_secret(self.config["gdrive_api_key"]),
                "github_repo": self.config["github_repo"],
                "has_github_token": bool(self.config["github_token"]),
                "github_token_masked": self._mask_secret(self.config["github_token"]),
                "github_branch": self.config["github_branch"],
                "auto_check": bool(self.config["auto_check"]),
                "auto_apply": bool(self.config["auto_apply"]),
                "check_interval_min": int(self.config["check_interval_min"]),
            },
        }

    def _http_get_text(self, url: str, headers: dict[str, str] | None = None, timeout: int = 20) -> str:
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) PrismaAutoUpdater/1.0",
                **(headers or {}),
            },
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8", errors="replace")

    def _parse_gdrive_embedded_html(self, html_text: str) -> list[dict[str, str]]:
        """Extract (id, name) pairs from Google Drive embeddedfolderview HTML."""
        results: list[dict[str, str]] = []
        seen: set[str] = set()
        # Pattern 1: <div class="flip-entry" id="entry-FILE_ID" ...> ... <div class="flip-entry-title">FILENAME</div>
        entry_re = re.compile(
            r'id=["\']entry-([a-zA-Z0-9_-]{10,})["\'][\s\S]{0,1200}?class=["\']flip-entry-title["\'][^>]*>([^<]+)<',
            re.IGNORECASE,
        )
        for m in entry_re.finditer(html_text):
            fid = m.group(1).strip()
            name = _html_lib.unescape(m.group(2)).strip()
            if fid and name and fid not in seen:
                seen.add(fid)
                results.append({"id": fid, "name": name})

        if results:
            return results

        # Pattern 2: fallback /file/d/<ID>/... with nearby .zip filename
        link_re = re.compile(r'/file/d/([a-zA-Z0-9_-]{10,})/[^"\']*["\'][^>]*>([^<]*\.zip[^<]*)<', re.IGNORECASE)
        for m in link_re.finditer(html_text):
            fid = m.group(1).strip()
            name = _html_lib.unescape(m.group(2)).strip()
            if fid and name and fid not in seen:
                seen.add(fid)
                results.append({"id": fid, "name": name})
        return results

    def _check_gdrive(self) -> dict[str, Any]:
        folder_id = extract_gdrive_folder_id(self.config.get("gdrive_folder", ""))
        if not folder_id:
            raise ValueError("ยังไม่ได้ระบุ Google Drive Folder ID หรือลิงก์โฟลเดอร์")

        api_key = str(self.config.get("gdrive_api_key") or "").strip()
        files: list[dict[str, Any]] = []

        if api_key:
            q = urllib.parse.quote(f"'{folder_id}' in parents and trashed=false")
            api_url = (
                f"https://www.googleapis.com/drive/v3/files?q={q}"
                f"&fields=files(id,name,size,modifiedTime)&orderBy=modifiedTime%20desc&pageSize=40"
                f"&key={urllib.parse.quote(api_key)}"
            )
            raw = self._http_get_text(api_url)
            data = json.loads(raw)
            files = data.get("files") or []
        else:
            emb_url = f"https://drive.google.com/embeddedfolderview?id={urllib.parse.quote(folder_id)}#list"
            emb_html = self._http_get_text(emb_url)
            files = self._parse_gdrive_embedded_html(emb_html)

        zip_candidates: list[dict[str, Any]] = []
        for f in files:
            name = str(f.get("name") or "").strip()
            fid = str(f.get("id") or "").strip()
            if not fid or not name.lower().endswith(".zip"):
                continue
            vnum = parse_version_num(name)
            zip_candidates.append(
                {
                    "id": fid,
                    "name": name,
                    "version": extract_version_label(name),
                    "version_num": vnum,
                    "size_bytes": int(f.get("size") or 0),
                    "download_url": f"https://drive.google.com/uc?export=download&id={fid}",
                    "view_url": f"https://drive.google.com/file/d/{fid}/view",
                    "source": "gdrive",
                }
            )

        if not zip_candidates:
            raise FileNotFoundError(
                f"ไม่พบไฟล์ .zip ในโฟลเดอร์ Google Drive ({folder_id}) — ตรวจสอบว่าเปิดแชร์โฟลเดอร์เป็น 'ทุกคนที่มีลิงก์' แล้ว"
            )

        zip_candidates.sort(key=lambda x: (x["version_num"], x["name"]), reverse=True)
        return zip_candidates[0]

    def _download_gdrive_file(self, file_id: str, dest_zip: Path) -> None:
        cj = http.cookiejar.CookieJar()
        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
        opener.addheaders = [("User-Agent", "Mozilla/5.0 (X11; Linux x86_64) PrismaAutoUpdater/1.0")]

        urls = [
            f"https://drive.usercontent.google.com/download?id={urllib.parse.quote(file_id)}&export=download&confirm=t",
            f"https://drive.google.com/uc?export=download&confirm=t&id={urllib.parse.quote(file_id)}",
        ]
        for url in urls:
            try:
                with opener.open(url, timeout=60) as resp:
                    data = resp.read()
                if data[:2] == b"PK":
                    dest_zip.write_bytes(data)
                    return
                # Handle Google Drive HTML virus-scan warning form if returned
                text = data.decode("utf-8", errors="replace")
                m_act = re.search(r'action=["\']([^"\']+)["\']', text)
                hidden = dict(re.findall(r'name=["\']([^"\']+)["\']\s+value=["\']([^"\']*)["\']', text))
                if m_act and hidden:
                    qs = urllib.parse.urlencode(hidden)
                    next_url = _html_lib.unescape(m_act.group(1))
                    sep = "&" if "?" in next_url else "?"
                    with opener.open(f"{next_url}{sep}{qs}", timeout=60) as resp2:
                        data2 = resp2.read()
                    if data2[:2] == b"PK":
                        dest_zip.write_bytes(data2)
                        return
            except Exception:
                continue
        raise RuntimeError("ไม่สามารถดาวน์โหลดไฟล์ ZIP จาก Google Drive ได้ (ตรวจสอบสิทธิ์การแชร์ไฟล์)")

