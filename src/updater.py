"""Safe In-Place Self-Updater (v305 — Manifest-Based Safe Sync & Migration):
Imports a new version ZIP or folder, updates application code, safely removes obsolete/moved
system files (with automatic backup + empty-directory pruning), and 100% preserves user
config.yaml, workspace_memory, profiles, skills, .env, and custom root scripts."""

from __future__ import annotations

import base64
import json
import os
import re
import shutil
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Strictly code-only paths eligible for update & manifest sync from a new release package
UPDATABLE_DIRS = ("src", "tests", "scripts", "docs", "requirements", "deploy")
UPDATABLE_ROOT_FILES = (
    "run.py",
    "tunnel_hub.py",
    "requirements.txt",
    "start_mac_linux.sh",
    "start_windows.bat",
    "Start_Prisma_Mac.command",
    "Start_Prisma_Linux.desktop",
    "README.md",
    "CHANGELOG.md",
    "LICENSE",
    "pyproject.toml",
    "config.example.yaml",
    ".gitignore",
    ".dockerignore",
    ".editorconfig",
)

# Strictly protected user data — NEVER overwritten or deleted by updates
PROTECTED_PATHS = (
    "config.yaml",
    "workspace_memory",
    "profiles",
    "skills",
    ".env",
)

# Manifest file recording system-managed files installed by the updater
MANIFEST_REL_PATH = "workspace_memory/.prisma_update_manifest.json"

# Pre-v305 legacy system files in project root that were moved into docs/, deploy/, requirements/, scripts/launchers/
LEGACY_MIGRATED_FILES = (
    # Moved to docs/
    "ARCHITECTURE.md",
    "CONTRIBUTING.md",
    "MASTER_BLUEPRINT.md",
    "PROJECT_INDEX.md",
    "SECURITY.md",
    "TOOLS_REFERENCE.md",
    "USER_MANUAL.md",
    # Moved to deploy/
    "Dockerfile",
    "docker-compose.yml",
    "Makefile",
    ".env.example",
    # Moved to requirements/
    "requirements-dev.txt",
    "requirements-optional.txt",
    "requirements-webrtc.txt",
    # Moved to scripts/launchers/
    "start_tui.sh",
    "start_tui_windows.bat",
    "start_tui.bat",
    "start_tunnel_hub.sh",
    "start_tunnel_hub.bat",
)

_IGNORED_CACHE_PARTS = frozenset({"__pycache__", ".pytest_cache", ".git", ".venv", "venv", "node_modules"})
_IGNORED_SUFFIXES = frozenset({".pyc", ".pyo"})
_IGNORED_NAMES = frozenset({".DS_Store", "Thumbs.db"})
_EXECUTABLE_SUFFIXES = (".sh", ".command", ".desktop")
_EXECUTABLE_REL_FILES = frozenset({"scripts/bootstrap.py"})


def _find_release_root(extracted_dir: Path) -> Path:
    """Locate the actual project root inside an extracted ZIP or folder (handles nested my-coding-agent/)."""
    if (extracted_dir / "src").is_dir() and (extracted_dir / "run.py").is_file():
        return extracted_dir
    for child in sorted(extracted_dir.iterdir()):
        if child.is_dir() and (child / "src").is_dir() and (child / "run.py").is_file():
            return child
    raise ValueError("ไม่พบโครงสร้างโปรแกรม my-coding-agent (ต้องมีโฟลเดอร์ src/ และไฟล์ run.py)")


def _copy_if_changed(src_file: Path, dst_file: Path) -> bool:
    """Copy src_file -> dst_file only when content differs. Returns True if updated."""
    dst_file.parent.mkdir(parents=True, exist_ok=True)
    src_bytes = src_file.read_bytes()
    if dst_file.exists() and dst_file.read_bytes() == src_bytes:
        return False
    dst_file.write_bytes(src_bytes)
    try:
        shutil.copymode(src_file, dst_file)
    except Exception:
        pass
    return True


def _is_protected_rel(rel: str) -> bool:
    """Return True if a relative POSIX path belongs to protected user data or unsafe traversal."""
    norm = rel.replace("\\", "/").lstrip("/")
    if not norm or norm.startswith("..") or "/../" in f"/{norm}/":
        return True
    parts = norm.split("/")
    top = parts[0]
    if top in _IGNORED_CACHE_PARTS:
        return True
    if top == "profiles":
        # Allow internal helper profiles only; user profiles are 100% protected
        return not (len(parts) >= 2 and parts[1] == "_internal")
    return top in PROTECTED_PATHS


def _load_manifest(target_root: Path) -> list[str]:
    """Load the previously recorded list of system-managed files (if present)."""
    mf = target_root / MANIFEST_REL_PATH
    if not mf.is_file():
        return []
    try:
        data = json.loads(mf.read_text(encoding="utf-8"))
        files = data.get("files", [])
        if isinstance(files, list):
            return [str(x).replace("\\", "/") for x in files if isinstance(x, str) and x.strip()]
    except Exception:
        pass
    return []


def _save_manifest(target_root: Path, version: str, managed_files: list[str]) -> None:
    """Persist the current set of system-managed files for future sync/cleanup."""
    mf = target_root / MANIFEST_REL_PATH
    mf.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": 1,
        "version": version,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "files": sorted(set(managed_files)),
    }
    mf.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _plan_obsolete_deletions(
    target_root: Path,
    release_root: Path,
    new_managed_set: set[str],
    prev_manifest_files: list[str],
) -> list[str]:
    """Compute obsolete system-managed files that should be safely backed up and removed.

    Uses three safe sources:
    1. Previous update manifest diff (files installed by an earlier release that no longer exist in the new release).
    2. Code-directory sync within UPDATABLE_DIRS that are present in the new release package.
    3. Legacy root migration list (pre-v305 system files moved into docs/, deploy/, requirements/, scripts/launchers/).

    User data (PROTECTED_PATHS) and custom user root scripts (e.g. my_ngrok_tunnel.sh) are NEVER included.
    """
    obsolete: set[str] = set()

    # 1. Manifest diff (handles renames, moves, and removed root/code files across versions)
    for rel in prev_manifest_files:
        if rel in new_managed_set or _is_protected_rel(rel):
            continue
        if (target_root / rel).is_file():
            obsolete.add(rel)

    # 2. Code-directory mirror sync for directories actually included in this release package
    for dname in UPDATABLE_DIRS:
        src_d = release_root / dname
        dst_d = target_root / dname
        if not src_d.is_dir() or not dst_d.is_dir():
            continue
        # Only mirror-sync if the release actually ships files inside this directory
        prefix = f"{dname}/"
        if not any(p.startswith(prefix) for p in new_managed_set):
            continue
        for f in sorted(dst_d.rglob("*")):
            if not f.is_file():
                continue
            if any(part in _IGNORED_CACHE_PARTS for part in f.parts):
                continue
            if f.suffix in _IGNORED_SUFFIXES or f.name in _IGNORED_NAMES:
                continue
            rel = f.relative_to(target_root).as_posix()
            if rel not in new_managed_set and not _is_protected_rel(rel):
                obsolete.add(rel)

    # 3. Legacy pre-v305 root file cleanup (only when the new release uses the organized layout)
    has_organized_layout = (
        any((release_root / d).is_dir() for d in ("docs", "deploy", "requirements"))
        or (release_root / "scripts" / "launchers").is_dir()
    )
    if has_organized_layout:
        for legacy_rel in LEGACY_MIGRATED_FILES:
            if legacy_rel in new_managed_set or _is_protected_rel(legacy_rel):
                continue
            if (target_root / legacy_rel).is_file():
                obsolete.add(legacy_rel)

    return sorted(obsolete)


def _prune_empty_dirs(target_root: Path, deleted_files: list[str]) -> list[str]:
    """Remove empty directories left behind inside UPDATABLE_DIRS after obsolete file cleanup."""
    pruned: list[str] = []
    updatable_roots = {target_root / d for d in UPDATABLE_DIRS}
    candidate_dirs: set[Path] = set()
    for rel in deleted_files:
        p = (target_root / rel).parent
        while p != target_root and p.is_relative_to(target_root):
            if p in updatable_roots:
                break
            if any(p.is_relative_to(ur) for ur in updatable_roots):
                candidate_dirs.add(p)
            p = p.parent

    # Deepest directories first
    for d in sorted(candidate_dirs, key=lambda x: len(x.parts), reverse=True):
        if not d.is_dir():
            continue
        try:
            # Ignore __pycache__ if it is the only leftover, or remove only truly empty dirs
            entries = list(d.iterdir())
            if not entries:
                d.rmdir()
                pruned.append(d.relative_to(target_root).as_posix())
        except OSError:
            pass
    return pruned


def apply_safe_update(
    project_root: str | Path,
    source_path: str | Path | None = None,
    zip_base64: str | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Safely update application code from a local folder, local .zip path, or base64-encoded .zip upload.

    Features (v305 Manifest-Based Safe Sync & Migration):
    - Updates changed code files across UPDATABLE_DIRS & UPDATABLE_ROOT_FILES
    - Safely backs up and deletes obsolete/moved system files via manifest diff + code-dir sync + legacy migration
    - Prunes empty directories left behind inside code directories
    - 100% preserves:
      - config.yaml (API keys, proxies, Telegram tokens, models, token limits)
      - workspace_memory/ (all chats, memories, agents, uploads, logs)
      - profiles/ (user profiles & edits)
      - skills/ (user skills)
      - Any custom scripts/files in root (e.g. ngrok/tunnel scripts, .env)
    """
    target_root = Path(project_root).resolve()
    if not (target_root / "src").is_dir():
        raise ValueError(f"Target project root is invalid: {target_root}")

    with tempfile.TemporaryDirectory(prefix="mca_update_") as tmp_str:
        tmp_dir = Path(tmp_str)
        if zip_base64:
            raw_b64 = zip_base64.split(",", 1)[1] if zip_base64.startswith("data:") and "," in zip_base64 else zip_base64
            zip_file = tmp_dir / "upload.zip"
            zip_file.write_bytes(base64.b64decode(raw_b64))
            extract_dir = tmp_dir / "extracted"
            extract_dir.mkdir()
            with zipfile.ZipFile(zip_file, "r") as zf:
                zf.extractall(extract_dir)
            release_root = _find_release_root(extract_dir)
        elif source_path:
            sp = Path(source_path).expanduser().resolve()
            if not sp.exists():
                raise FileNotFoundError(f"ไม่พบไฟล์หรือโฟลเดอร์ต้นทาง: {sp}")
            if sp.is_file() and sp.suffix.lower() == ".zip":
                extract_dir = tmp_dir / "extracted"
                extract_dir.mkdir()
                with zipfile.ZipFile(sp, "r") as zf:
                    zf.extractall(extract_dir)
                release_root = _find_release_root(extract_dir)
            elif sp.is_dir():
                release_root = _find_release_root(sp)
            else:
                raise ValueError("รองรับเฉพาะไฟล์ .zip หรือโฟลเดอร์ของเวอร์ชันใหม่เท่านั้น")
        else:
            raise ValueError("กรุณาระบุไฟล์ .zip หรือพาธโฟลเดอร์ของเวอร์ชันใหม่")

        # Prepare backup directory before mutating any file
        stamp = datetime.now(timezone.utc).astimezone().strftime("%Y%m%d_%H%M%S")
        backup_dir = target_root / "workspace_memory" / "update_backups" / f"backup_{stamp}"
        updated_files: list[str] = []
        unchanged_files: list[str] = []
        deleted_files: list[str] = []
        pruned_dirs: list[str] = []
        skipped_protected: list[str] = [p for p in PROTECTED_PATHS if (target_root / p).exists()]

        candidates: list[tuple[Path, Path, str]] = []
        managed_files: list[str] = []

        for dname in UPDATABLE_DIRS:
            src_d = release_root / dname
            if not src_d.is_dir():
                continue
            for f in sorted(src_d.rglob("*")):
                if not f.is_file():
                    continue
                if any(part in _IGNORED_CACHE_PARTS for part in f.parts):
                    continue
                if f.suffix in _IGNORED_SUFFIXES or f.name in _IGNORED_NAMES:
                    continue
                rel = f.relative_to(release_root).as_posix()
                candidates.append((f, target_root / rel, rel))
                managed_files.append(rel)

        for fname in UPDATABLE_ROOT_FILES:
            src_f = release_root / fname
            if src_f.is_file():
                candidates.append((src_f, target_root / fname, fname))
                managed_files.append(fname)

        # Copy internal helper profiles only (profiles/_internal/) without touching user profiles!
        src_internal_prof = release_root / "profiles" / "_internal"
        if src_internal_prof.is_dir():
            for f in sorted(src_internal_prof.glob("*.md")):
                rel = f.relative_to(release_root).as_posix()
                candidates.append((f, target_root / rel, rel))
                managed_files.append(rel)

        # Add brand-new built-in skills ONLY if they don't already exist on disk (never overwrite/delete user edits)
        src_skills = release_root / "skills"
        if src_skills.is_dir():
            for f in sorted(src_skills.rglob("*")):
                if f.is_file():
                    rel = f.relative_to(release_root).as_posix()
                    dst_f = target_root / rel
                    if not dst_f.exists():
                        candidates.append((f, dst_f, rel))

        # Plan obsolete file cleanup (manifest diff + code-dir mirror + legacy pre-v305 root migration)
        prev_manifest_files = _load_manifest(target_root)
        planned_deletions = _plan_obsolete_deletions(
            target_root=target_root,
            release_root=release_root,
            new_managed_set=set(managed_files),
            prev_manifest_files=prev_manifest_files,
        )

        # Detect new SERVER_VERSION if present
        new_version = ""
        srv_file = release_root / "src" / "web" / "server.py"
        if srv_file.is_file():
            m = re.search(r'SERVER_VERSION\s*=\s*"([^"]+)"', srv_file.read_text(encoding="utf-8", errors="replace"))
            if m:
                new_version = m.group(1)

        if not dry_run:
            backup_dir.mkdir(parents=True, exist_ok=True)
            # Always take a safety snapshot of user config/tunnel/autostart JSONs (never overwritten!)
            for snap_rel in ("config.yaml", "workspace_memory/tunnel_hub.json", "workspace_memory/autostart_config.json"):
                snap_src = target_root / snap_rel
                if snap_src.is_file():
                    snap_dst = backup_dir / "_user_snapshot" / snap_rel
                    snap_dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(snap_src, snap_dst)

            for src_f, dst_f, rel in candidates:
                src_bytes = src_f.read_bytes()
                if dst_f.exists() and dst_f.read_bytes() == src_bytes:
                    unchanged_files.append(rel)
                    continue
                if dst_f.exists():
                    b_target = backup_dir / rel
                    b_target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(dst_f, b_target)
                _copy_if_changed(src_f, dst_f)
                if os.name != "nt" and (rel.endswith(".sh") or rel.endswith(_EXECUTABLE_SUFFIXES) or rel in _EXECUTABLE_REL_FILES):
                    try:
                        os.chmod(dst_f, dst_f.stat().st_mode | 0o111)
                    except OSError:
                        pass
                updated_files.append(rel)

            # Backup & delete obsolete/moved system files safely
            for rel in planned_deletions:
                dst_f = target_root / rel
                if not dst_f.is_file():
                    continue
                b_target = backup_dir / "_deleted" / rel
                b_target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(dst_f, b_target)
                dst_f.unlink()
                deleted_files.append(rel)

            if deleted_files:
                pruned_dirs = _prune_empty_dirs(target_root, deleted_files)

            # Persist updated system-managed manifest
            _save_manifest(target_root, new_version, managed_files)
        else:
            for src_f, dst_f, rel in candidates:
                if dst_f.exists() and dst_f.read_bytes() == src_f.read_bytes():
                    unchanged_files.append(rel)
                else:
                    updated_files.append(rel)
            deleted_files = list(planned_deletions)

        has_changes = bool(updated_files or deleted_files)
        del_part = f", ลบไฟล์เก่าที่ย้าย/เลิกใช้ {len(deleted_files)} ไฟล์" if deleted_files else ""
        dry_del_part = f" และลบไฟล์เก่า {len(deleted_files)} ไฟล์" if deleted_files else ""

        return {
            "ok": True,
            "dry_run": dry_run,
            "new_version": new_version,
            "updated_count": len(updated_files),
            "unchanged_count": len(unchanged_files),
            "deleted_count": len(deleted_files),
            "updated_files": updated_files[:60],
            "deleted_files": deleted_files[:60],
            "pruned_dirs": pruned_dirs[:30],
            "preserved_user_data": skipped_protected,
            "backup_path": str(backup_dir) if (not dry_run and has_changes) else "",
            "manifest_path": MANIFEST_REL_PATH if not dry_run else "",
            "message": (
                f"อัปเดตโค้ดเป็น {new_version or 'เวอร์ชันใหม่'} เรียบร้อย ({len(updated_files)} ไฟล์เปลี่ยน{del_part}, ข้าม {len(unchanged_files)} ไฟล์ที่เหมือนเดิม) — "
                f"เก็บ config.yaml, ความจำ, โปรไฟล์, สกิล และสคริปต์ส่วนตัวของคุณไว้ครบ 100%!"
                if not dry_run
                else f"ตรวจพบ {len(updated_files)} ไฟล์ที่จะอัปเดต{dry_del_part}เป็น {new_version or 'เวอร์ชันใหม่'}"
            ),
        }
