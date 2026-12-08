"""Filesystem tools with discovery (list_directory, find_files), per-file thread locking, and interactive external-path approval."""

from __future__ import annotations

import difflib
import fnmatch
import os
import shutil
import urllib.request
from urllib.parse import urlparse
import threading
import time
from pathlib import Path
from typing import Callable

MAX_READ_LINES = 600
DEFAULT_SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", ".pytest_cache"}


class FileSystemTools:
    """File discovery, reading, and surgical patching tools with per-file locks and interactive permission gating."""

    def __init__(
        self,
        workspace_root: str | Path,
        on_diff: Callable[[str, str], None] | None = None,
        on_before_write: Callable[[str, bool], None] | None = None,
        allow_external_read: bool = True,
        allow_external_write: bool = False,
        confirm_external_fn: Callable[[str, str], bool] | None = None,
        get_default_create_dir_fn: Callable[[], Path] | None = None,
    ) -> None:
        self.workspace_root = Path(workspace_root).resolve()
        self.on_diff = on_diff
        self.on_before_write = on_before_write
        self.allow_external_read = allow_external_read
        self.allow_external_write = allow_external_write
        self.confirm_external_fn = confirm_external_fn
        self.get_default_create_dir_fn = get_default_create_dir_fn
        self.last_diff: str = ""
        self._locks_guard = threading.Lock()
        self._file_locks: dict[str, threading.Lock] = {}

    def _get_file_lock(self, target: Path) -> threading.Lock:
        key = str(target)
        with self._locks_guard:
            if key not in self._file_locks:
                self._file_locks[key] = threading.Lock()
            return self._file_locks[key]

    def _is_prisma_app_root(self) -> bool:
        return (self.workspace_root / "run.py").is_file() and (self.workspace_root / "src").is_dir()

    def _should_route_to_profile_workspace(self, rel_path: str) -> bool:
        """Route bare/non-codebase relative paths to the active profile's isolated workspace/ when running inside Prisma's own root."""
        if self.get_default_create_dir_fn is None or not self._is_prisma_app_root():
            return False
        raw_str = (rel_path or "").strip()
        if not raw_str or raw_str.startswith(("~", "/", "\\")):
            return False
        raw = Path(raw_str)
        if raw.is_absolute() or ".." in raw.parts:
            return False
        # Keep explicit existing top-level project directories (src/, tests/, docs/, workspace_memory/, etc.) targeting workspace_root
        if len(raw.parts) >= 2 and (self.workspace_root / raw.parts[0]).is_dir():
            return False
        return True

    def _resolve_profile_create_path(self, rel_path: str) -> tuple[Path, str]:
        if self._should_route_to_profile_workspace(rel_path):
            assert self.get_default_create_dir_fn is not None
            base_dir = Path(self.get_default_create_dir_fn()).resolve()
            base_dir.mkdir(parents=True, exist_ok=True)
            candidate = (base_dir / rel_path).resolve()
            if self._is_within_workspace(candidate):
                return candidate, candidate.relative_to(self.workspace_root).as_posix()
            return candidate, str(candidate)
        return self._resolve_safe_path(rel_path, write=True), rel_path

    def _is_within_workspace(self, candidate: Path) -> bool:
        try:
            candidate.relative_to(self.workspace_root)
            return True
        except ValueError:
            return False

    def _resolve_safe_path(self, rel_path: str, *, write: bool = False) -> Path:
        raw = Path(rel_path or ".").expanduser()
        candidate = raw.resolve() if raw.is_absolute() else (self.workspace_root / raw).resolve()
        if self._is_within_workspace(candidate):
            if not candidate.exists() and self._should_route_to_profile_workspace(rel_path) and self.get_default_create_dir_fn is not None:
                alt = (Path(self.get_default_create_dir_fn()).resolve() / raw).resolve()
                if alt.exists() and self._is_within_workspace(alt):
                    return alt
            return candidate

        if not write:
            if self.allow_external_read:
                return candidate
            if self.confirm_external_fn and self.confirm_external_fn("external_read", str(candidate)):
                return candidate
            raise ValueError(
                f"Access denied: '{rel_path}' is outside workspace '{self.workspace_root}' and external read was not approved."
            )

        if self.allow_external_write:
            return candidate
        if self.confirm_external_fn and self.confirm_external_fn("external_write", str(candidate)):
            return candidate
        raise ValueError(
            f"Access denied: '{rel_path}' escapes workspace root '{self.workspace_root}'. "
            "Approve external write or enable security.allow_external_write in config.yaml."
        )

    def list_directory(
        self,
        path: str = ".",
        recursive: bool = False,
        max_depth: int = 2,
        max_entries: int = 150,
    ) -> str:
        """List files and folders cleanly inside workspace or an approved external directory."""
        try:
            target = self._resolve_safe_path(path or ".", write=False)
            if not target.exists():
                return f"ERROR: Directory not found: {path}"
            if not target.is_dir():
                return f"ERROR: Path is not a directory: {path}"

            depth_limit = max(1, min(int(max_depth or 2), 5))
            entry_limit = max(10, min(int(max_entries or 150), 500))
            lines: list[str] = [f"# Directory: {target}"]
            count = 0
            truncated = False

            def _walk(cur: Path, depth: int, prefix: str) -> None:
                nonlocal count, truncated
                if truncated:
                    return
                try:
                    entries = sorted(cur.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
                except PermissionError:
                    lines.append(f"{prefix}[Permission denied]")
                    return
                for item in entries:
                    if item.is_dir() and item.name in DEFAULT_SKIP_DIRS and cur != target:
                        continue
                    count += 1
                    if count > entry_limit:
                        truncated = True
                        return
                    if item.is_dir():
                        lines.append(f"{prefix}📁 {item.name}/")
                        if recursive and depth < depth_limit and item.name not in DEFAULT_SKIP_DIRS:
                            _walk(item, depth + 1, prefix + "  ")
                    else:
                        try:
                            sz = item.stat().st_size
                            sz_str = f"{sz:,} B" if sz < 1024 else f"{sz / 1024:.1f} KB"
                        except OSError:
                            sz_str = "?"
                        lines.append(f"{prefix}📄 {item.name} ({sz_str})")

            _walk(target, 1, "")
            if count == 0:
                lines.append("(empty directory)")
            if truncated:
                lines.append(f"... [TRUNCATED: showing first {entry_limit} entries]")
            return "\n".join(lines)
        except Exception as exc:
            return f"ERROR: Failed to list directory '{path}': {exc}"

    def find_files(
        self,
        pattern: str = "*",
        path: str = ".",
        max_results: int = 100,
    ) -> str:
        """Find files and directories matching a glob or substring pattern (case-insensitive)."""
        try:
            target = self._resolve_safe_path(path or ".", write=False)
            if not target.exists():
                return f"ERROR: Directory not found: {path}"
            if not target.is_dir():
                return f"ERROR: Path is not a directory: {path}"

            raw_pat = (pattern or "*").strip()
            has_glob = any(ch in raw_pat for ch in ("*", "?", "["))
            pat_low = raw_pat.lower()
            limit = max(1, min(int(max_results or 100), 300))

            matches: list[str] = []
            truncated = False

            deadline = time.monotonic() + 5.0
            scanned = 0
            for cur_root, dirs, files in os.walk(target):
                if time.monotonic() > deadline or scanned > 5000:
                    truncated = True
                    break
                scanned += len(files) + len(dirs)
                dirs[:] = sorted(d for d in dirs if d not in DEFAULT_SKIP_DIRS)
                cur_path = Path(cur_root)
                for dname in dirs:
                    dlow = dname.lower()
                    if (fnmatch.fnmatch(dlow, pat_low) if has_glob else pat_low in dlow):
                        rel = (cur_path / dname).relative_to(target).as_posix()
                        matches.append(f"📁 {rel}/")
                        if len(matches) >= limit:
                            truncated = True
                            break
                if truncated:
                    break
                for fname in sorted(files):
                    flow = fname.lower()
                    if (fnmatch.fnmatch(flow, pat_low) if has_glob else pat_low in flow):
                        rel = (cur_path / fname).relative_to(target).as_posix()
                        matches.append(f"📄 {rel}")
                        if len(matches) >= limit:
                            truncated = True
                            break
                if truncated:
                    break

            if not matches:
                return f"No files or folders matching '{pattern}' found under '{target}'."
            header = f"# Matches for '{pattern}' in {target} ({len(matches)} found)"
            if truncated:
                matches.append(f"... [LIMIT REACHED: showing first {limit} matches]")
            return header + "\n" + "\n".join(matches)
        except Exception as exc:
            return f"ERROR: Failed to find files '{pattern}' in '{path}': {exc}"

    def read_file_range(self, path: str, start_line: int = 1, end_line: int = 400) -> str:
        """Read specific line range (1-indexed, inclusive) with line numbers (max 200 lines)."""
        try:
            target = self._resolve_safe_path(path, write=False)
            if not target.exists():
                return f"ERROR: File not found: {path}"
            if not target.is_file():
                return f"ERROR: Path is not a file: {path}"

            start = max(1, int(start_line))
            end = int(end_line)
            if end < start:
                return f"ERROR: end_line ({end}) must be >= start_line ({start})."

            if (end - start + 1) > MAX_READ_LINES:
                return (
                    f"ERROR: Requested {end - start + 1} lines, which exceeds the limit of "
                    f"{MAX_READ_LINES} lines per call. Narrow your range using repo_map.md or search_code."
                )

            lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
            total = len(lines)
            if total == 0:
                return f"[{path}] (empty file, 0 lines)"
            if start > total:
                return f"ERROR: start_line ({start}) exceeds file length ({total} lines)."

            actual_end = min(end, total)
            width = len(str(actual_end))
            numbered = [
                f"{idx:>{width}} | {lines[idx - 1]}"
                for idx in range(start, actual_end + 1)
            ]
            header = f"# File: {path} (Lines {start}-{actual_end} of {total})"
            return header + "\n" + "\n".join(numbered)
        except Exception as exc:
            return f"ERROR: Failed to read '{path}': {exc}"

    def patch_file(self, path: str, search_block: str, replace_block: str) -> str:
        """Apply exact 1-match search/replace patch safely under a per-file lock."""
        try:
            target = self._resolve_safe_path(path, write=True)
            with self._get_file_lock(target):
                if not target.exists():
                    return f"ERROR: File not found: {path}. Use create_file to create new files."
                if not search_block:
                    return "ERROR: search_block must not be empty."

                original = target.read_text(encoding="utf-8")
                occurrences = original.count(search_block)
                if occurrences == 0:
                    return (
                        f"ERROR: search_block was NOT found verbatim in '{path}'. "
                        "Use read_file_range to inspect exact indentation and context lines before patching."
                    )
                if occurrences > 1:
                    return (
                        f"ERROR: search_block matched {occurrences} locations in '{path}'. "
                        "Provide more surrounding context lines so that search_block matches exactly 1 location."
                    )

                updated = original.replace(search_block, replace_block, 1)
                if self.on_before_write is not None and self._is_within_workspace(target):
                    self.on_before_write(path, False)
                target.write_text(updated, encoding="utf-8")

            diff_lines = list(
                difflib.unified_diff(
                    original.splitlines(keepends=True),
                    updated.splitlines(keepends=True),
                    fromfile=f"a/{path}",
                    tofile=f"b/{path}",
                )
            )
            diff_text = "".join(diff_lines)
            self.last_diff = diff_text
            if self.on_diff and diff_text:
                self.on_diff(path, diff_text)

            added = sum(1 for ln in diff_lines if ln.startswith("+") and not ln.startswith("+++"))
            removed = sum(1 for ln in diff_lines if ln.startswith("-") and not ln.startswith("---"))
            return f"OK: Patched '{path}' (+{added} / -{removed} lines)."
        except Exception as exc:
            return f"ERROR: Failed to patch '{path}': {exc}"

    def create_file(self, path: str, content: str) -> str:
        """Create a new file safely under a per-file lock (routes bare files to active profile's workspace/ inside Prisma root)."""
        try:
            target, display_path = self._resolve_profile_create_path(path)
            with self._get_file_lock(target):
                if target.exists():
                    return (
                        f"ERROR: File '{display_path}' already exists. "
                        "Use patch_file to modify existing files instead of overwriting."
                    )
                target.parent.mkdir(parents=True, exist_ok=True)
                if self.on_before_write is not None and self._is_within_workspace(target):
                    self.on_before_write(display_path, True)
                target.write_text(content, encoding="utf-8")
            line_count = len(content.splitlines())
            return f"OK: Created '{display_path}' ({line_count} lines)."
        except Exception as exc:
            return f"ERROR: Failed to create '{path}': {exc}"

    def import_file(self, source: str, destination: str = "", overwrite: bool = False) -> str:
        """Import a file or folder from any local path or http(s) URL into the workspace."""
        src_str = (source or "").strip()
        if not src_str:
            return "ERROR: source path or URL must not be empty."
        try:
            if src_str.startswith(("http://", "https://")):
                parsed = urlparse(src_str)
                fname = Path(parsed.path).name or "imported_file.dat"
                dest_rel = destination.strip() or f"workspace_memory/uploads/{fname}"
                target = self._resolve_safe_path(dest_rel, write=True)
                if target.exists() and not overwrite:
                    return f"ERROR: Destination '{dest_rel}' already exists. Pass overwrite=True to replace."
                target.parent.mkdir(parents=True, exist_ok=True)
                req = urllib.request.Request(src_str, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=30) as resp:
                    data = resp.read()
                target.write_bytes(data)
                return f"OK: Imported URL '{src_str}' -> '{dest_rel}' ({len(data):,} bytes)."

            src_path = self._resolve_safe_path(src_str, write=False)
            if not src_path.exists():
                return f"ERROR: Source not found: {src_str}"
            dest_rel = destination.strip() or src_path.name
            target = self._resolve_safe_path(dest_rel, write=True)
            if target.exists() and not overwrite:
                return f"ERROR: Destination '{dest_rel}' already exists. Pass overwrite=True to replace."
            target.parent.mkdir(parents=True, exist_ok=True)
            if src_path.is_dir():
                if target.exists():
                    shutil.rmtree(target)
                shutil.copytree(src_path, target)
                return f"OK: Imported directory '{src_path}' -> '{dest_rel}'."
            shutil.copy2(src_path, target)
            return f"OK: Imported file '{src_path}' -> '{dest_rel}' ({target.stat().st_size:,} bytes)."
        except Exception as exc:
            return f"ERROR: Failed to import '{source}': {exc}"

    def move_or_copy_path(self, source: str, destination: str, copy: bool = False) -> str:
        """Move/rename or copy a file or folder cleanly."""
        try:
            src = self._resolve_safe_path(source, write=not copy)
            dst = self._resolve_safe_path(destination, write=True)
            if not src.exists():
                return f"ERROR: Source not found: {source}"
            dst.parent.mkdir(parents=True, exist_ok=True)
            if copy:
                if src.is_dir():
                    shutil.copytree(src, dst, dirs_exist_ok=True)
                else:
                    shutil.copy2(src, dst)
                return f"OK: Copied '{source}' -> '{destination}'."
            shutil.move(str(src), str(dst))
            return f"OK: Moved '{source}' -> '{destination}'."
        except Exception as exc:
            return f"ERROR: Failed to {'copy' if copy else 'move'} '{source}': {exc}"

    def delete_path(self, path: str) -> str:
        """Delete a file or directory safely."""
        try:
            target = self._resolve_safe_path(path, write=True)
            if not target.exists():
                return f"ERROR: Path not found: {path}"
            if target == self.workspace_root:
                return "ERROR: Refusing to delete workspace root."
            low_name = target.name.lower()
            low_str = str(target).lower().replace("\\", "/")
            if low_name == "workspace_memory" or low_name.endswith((".db", ".db-wal", ".db-shm", ".sqlite", ".sqlite3")) or "/workspace_memory/prisma.db" in low_str:
                return "BLOCKED (Database Protection): ห้ามลบไฟล์ฐานข้อมูลระบบ (*.db / *.sqlite) หรือโฟลเดอร์ workspace_memory เพื่อป้องกันระบบเสียหาย"
            if target.is_dir():
                shutil.rmtree(target)
                return f"OK: Deleted directory '{path}'."
            target.unlink()
            return f"OK: Deleted file '{path}'."
        except Exception as exc:
            return f"ERROR: Failed to delete '{path}': {exc}"
