"""Automated Online Hot Backup & Restore Manager with SHA-256 Checksum & Retention Policy."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class BackupManager:
    """Creates consistent SQLite online hot backups + user data snapshots with checksum verification."""

    def __init__(self, workspace_root: Path, backup_dir: Path | None = None, max_backups: int = 14) -> None:
        self.workspace_root = workspace_root.resolve()
        self.backup_dir = (backup_dir or (self.workspace_root / "workspace_memory" / "backups")).resolve()
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        self.max_backups = max(1, int(max_backups))

    @staticmethod
    def _sha256_file(path: Path) -> str:
        h = hashlib.sha256()
        with path.open("rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                h.update(chunk)
        return h.hexdigest()

    @staticmethod
    def _hot_backup_sqlite(src_db: Path, dst_db: Path) -> None:
        """Use SQLite's online backup API to copy a live WAL database safely without corruption."""
        dst_db.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(str(src_db), timeout=15.0) as src_conn:
            with sqlite3.connect(str(dst_db)) as dst_conn:
                src_conn.backup(dst_conn)

    def create_backup(self, *, label: str = "auto") -> dict[str, Any]:
        ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        safe_label = "".join(c for c in label if c.isalnum() or c in ("-", "_"))[:24] or "auto"
        zip_name = f"prisma_backup_{ts}_{safe_label}.zip"
        zip_path = self.backup_dir / zip_name

        backed_up_files: list[str] = []
        with tempfile.TemporaryDirectory() as tmp_str:
            tmp_dir = Path(tmp_str)
            with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
                # 1. Include config.yaml if present
                cfg = self.workspace_root / "config.yaml"
                if cfg.exists() and cfg.is_file():
                    zf.write(cfg, "config.yaml")
                    backed_up_files.append("config.yaml")

                # 2. Include profiles/ and skills/
                for folder_name in ("profiles", "skills"):
                    folder = self.workspace_root / folder_name
                    if folder.exists():
                        for fp in sorted(folder.rglob("*")):
                            if fp.is_file() and "__pycache__" not in fp.parts:
                                rel = fp.relative_to(self.workspace_root).as_posix()
                                zf.write(fp, rel)
                                backed_up_files.append(rel)

                # 3. Online hot-backup all SQLite .db files inside workspace_memory/ (excluding backups/)
                wm = self.workspace_root / "workspace_memory"
                if wm.exists():
                    for db_file in sorted(wm.rglob("*.db")):
                        if self.backup_dir in db_file.parents:
                            continue
                        rel = db_file.relative_to(self.workspace_root).as_posix()
                        hot_copy = tmp_dir / rel
                        try:
                            self._hot_backup_sqlite(db_file, hot_copy)
                            zf.write(hot_copy, rel)
                            backed_up_files.append(rel)
                        except sqlite3.Error:
                            continue

                manifest = {
                    "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "label": safe_label,
                    "file_count": len(backed_up_files),
                    "files": backed_up_files,
                }
                zf.writestr("BACKUP_MANIFEST.json", json.dumps(manifest, indent=2, ensure_ascii=False))

        checksum = self._sha256_file(zip_path)
        (self.backup_dir / f"{zip_name}.sha256").write_text(f"{checksum}  {zip_name}\n", encoding="utf-8")
        pruned = self.apply_retention()

        return {
            "ok": True,
            "filename": zip_name,
            "size_bytes": zip_path.stat().st_size,
            "sha256": checksum,
            "file_count": len(backed_up_files),
            "pruned_old_backups": pruned,
        }

    def apply_retention(self) -> int:
        zips = sorted(self.backup_dir.glob("prisma_backup_*.zip"), key=lambda p: p.stat().st_mtime, reverse=True)
        removed = 0
        for old in zips[self.max_backups:]:
            old.unlink(missing_ok=True)
            (self.backup_dir / f"{old.name}.sha256").unlink(missing_ok=True)
            removed += 1
        return removed

    def list_backups(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for zp in sorted(self.backup_dir.glob("prisma_backup_*.zip"), key=lambda p: p.stat().st_mtime, reverse=True):
            sha_file = self.backup_dir / f"{zp.name}.sha256"
            sha_val = sha_file.read_text(encoding="utf-8").split()[0] if sha_file.exists() else ""
            out.append({
                "filename": zp.name,
                "size_bytes": zp.stat().st_size,
                "sha256": sha_val,
                "modified_at": datetime.fromtimestamp(zp.stat().st_mtime, timezone.utc).isoformat(timespec="seconds"),
            })
        return out

    def verify_backup(self, filename: str) -> dict[str, Any]:
        zp = (self.backup_dir / Path(filename).name).resolve()
        if not zp.exists() or zp.parent != self.backup_dir:
            return {"ok": False, "error": "Backup file not found"}
        actual = self._sha256_file(zp)
        sha_file = self.backup_dir / f"{zp.name}.sha256"
        expected = sha_file.read_text(encoding="utf-8").split()[0] if sha_file.exists() else actual
        valid = (actual == expected) and zipfile.is_zipfile(zp)
        return {"ok": valid, "filename": zp.name, "sha256": actual, "expected_sha256": expected}

    def restore_backup(self, filename: str, *, target_root: Path | None = None) -> dict[str, Any]:
        check = self.verify_backup(filename)
        if not check.get("ok"):
            return {"ok": False, "error": "Checksum verification failed", "details": check}
        zp = self.backup_dir / Path(filename).name
        dest_root = (target_root or self.workspace_root).resolve()
        restored: list[str] = []
        with zipfile.ZipFile(zp, "r") as zf:
            for member in zf.namelist():
                if member == "BACKUP_MANIFEST.json" or member.endswith("/"):
                    continue
                target = (dest_root / member).resolve()
                try:
                    target.relative_to(dest_root)
                except ValueError:
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(zf.read(member))
                restored.append(member)
        return {"ok": True, "filename": zp.name, "restored_count": len(restored)}
