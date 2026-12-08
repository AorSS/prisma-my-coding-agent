"""Nuxt/Next-style Zero-Dependency Full-Stack Live Hot-Reload Watcher.

Watches:
1. config.yaml (in-place live config reload)
2. profiles/*.md (live profile reload)
3. skills/*/SKILL.md AND profiles/*/skills/*/SKILL.md (base + per-profile skills)
4. static UI tree recursively (*.html, *.css, *.js, *.json)
5. Python backend files (*.py) with syntax validation before triggering safe auto-restart
"""

from __future__ import annotations

import logging
import os
import threading
from pathlib import Path
from typing import Callable, Iterable

logger = logging.getLogger("prisma.hot_reload")

_UI_EXTENSIONS = {".html", ".css", ".js", ".json"}
_SKIP_DIR_NAMES = {
    "__pycache__",
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "dist",
    "build",
    "workspace_memory",
    ".pytest_cache",
}


class HotReloadWatcher:
    """Polls mtime/size of config.yaml, profiles, skills, static UI tree, and Python backend files."""

    def __init__(
        self,
        config_path: str | Path,
        profiles_dir: str | Path | None = None,
        skills_dir: str | Path | None = None,
        static_dir: str | Path | None = None,
        python_dirs: Iterable[str | Path] | None = None,
        poll_interval: float = 1.5,
        on_config_change: Callable[[], None] | None = None,
        on_profiles_change: Callable[[], None] | None = None,
        on_skills_change: Callable[[], None] | None = None,
        on_ui_change: Callable[[], None] | None = None,
        on_python_change: Callable[[list[str]], None] | None = None,
    ) -> None:
        self.config_path = Path(config_path).resolve()
        self.profiles_dir = Path(profiles_dir).resolve() if profiles_dir else None
        self.skills_dir = Path(skills_dir).resolve() if skills_dir else None
        self.static_dir = Path(static_dir).resolve() if static_dir else None
        self.python_dirs = [Path(p).resolve() for p in (python_dirs or [])]
        self.poll_interval = max(0.25, float(poll_interval))

        self.on_config_change = on_config_change
        self.on_profiles_change = on_profiles_change
        self.on_skills_change = on_skills_change
        self.on_ui_change = on_ui_change
        self.on_python_change = on_python_change

        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

        self._config_sig = self._file_sig(self.config_path)
        self._profiles_sig = self._dir_sig(self.profiles_dir, "*.md")
        self._skills_sig = self._skills_tree_sig(self.skills_dir, self.profiles_dir)
        self._ui_sig = self._recursive_ext_sig(self.static_dir, _UI_EXTENSIONS)
        self._python_sig = self._python_tree_sig(self.python_dirs)

    @staticmethod
    def _file_sig(path: Path | None) -> tuple[float, int] | None:
        if path is None or not path.exists():
            return None
        try:
            st = path.stat()
            return (st.st_mtime, st.st_size)
        except OSError as exc:
            logger.debug("hot_reload stat failed for %s: %s", path, exc)
            return None

    @staticmethod
    def _dir_sig(directory: Path | None, glob_pattern: str) -> dict[str, tuple[float, int]]:
        if directory is None or not directory.exists():
            return {}
        out: dict[str, tuple[float, int]] = {}
        try:
            for p in directory.glob(glob_pattern):
                if p.is_file():
                    try:
                        st = p.stat()
                        out[p.name if glob_pattern.count("/") == 0 else str(p.relative_to(directory))] = (
                            st.st_mtime,
                            st.st_size,
                        )
                    except OSError as exc:
                        logger.debug("hot_reload stat skipped for %s: %s", p, exc)
        except OSError as exc:
            logger.debug("hot_reload glob skipped for %s: %s", directory, exc)
        return out

    @classmethod
    def _skills_tree_sig(
        cls,
        skills_dir: Path | None,
        profiles_dir: Path | None,
    ) -> dict[str, tuple[float, int]]:
        out = {f"base/{k}": v for k, v in cls._dir_sig(skills_dir, "*/SKILL.md").items()}
        if profiles_dir is not None and profiles_dir.exists():
            for k, v in cls._dir_sig(profiles_dir, "*/skills/*/SKILL.md").items():
                out[f"prof/{k}"] = v
        return out

    @staticmethod
    def _recursive_ext_sig(directory: Path | None, extensions: set[str]) -> dict[str, tuple[float, int]]:
        if directory is None or not directory.exists():
            return {}
        out: dict[str, tuple[float, int]] = {}
        base_str = str(directory)
        for root, dirs, files in os.walk(base_str):
            dirs[:] = [d for d in dirs if d not in _SKIP_DIR_NAMES]
            for fname in files:
                ext = os.path.splitext(fname)[1].lower()
                if ext not in extensions:
                    continue
                fpath = os.path.join(root, fname)
                try:
                    st = os.stat(fpath)
                    rel = os.path.relpath(fpath, base_str)
                    out[rel] = (st.st_mtime, st.st_size)
                except OSError as exc:
                    logger.debug("hot_reload walk stat skipped for %s: %s", fpath, exc)
        return out

    @classmethod
    def _python_tree_sig(cls, targets: list[Path]) -> dict[str, tuple[float, int]]:
        out: dict[str, tuple[float, int]] = {}
        for target in targets:
            if not target.exists():
                continue
            if target.is_file():
                if target.suffix.lower() == ".py":
                    sig = cls._file_sig(target)
                    if sig is not None:
                        out[str(target)] = sig
            elif target.is_dir():
                sub = cls._recursive_ext_sig(target, {".py"})
                prefix = str(target)
                for rel, sig in sub.items():
                    out[os.path.join(prefix, rel)] = sig
        return out

    @staticmethod
    def _all_python_files_valid(paths: list[str]) -> bool:
        """Verify syntax of changed .py files so mid-save typos never crash-loop the server."""
        for fpath in paths:
            p = Path(fpath)
            if not p.exists():
                continue
            try:
                src = p.read_text(encoding="utf-8")
                compile(src, str(p), "exec")
            except (SyntaxError, ValueError, OSError) as exc:
                logger.warning("hot_reload deferred: invalid Python syntax in %s (%s)", fpath, exc)
                return False
        return True

    def mark_config_synced(self) -> None:
        """Update cached config signature immediately after an internal write so we don't double-reload."""
        self._config_sig = self._file_sig(self.config_path)

    def check_once(self) -> list[str]:
        """Run one synchronous check cycle (useful for unit tests and TUI interval polling)."""
        triggered: list[str] = []

        new_cfg = self._file_sig(self.config_path)
        if new_cfg != self._config_sig:
            self._config_sig = new_cfg
            triggered.append("config")
            if self.on_config_change is not None:
                try:
                    self.on_config_change()
                except Exception as exc:
                    logger.warning("hot_reload on_config_change error: %s", exc)

        new_prof = self._dir_sig(self.profiles_dir, "*.md")
        if new_prof != self._profiles_sig:
            self._profiles_sig = new_prof
            triggered.append("profiles")
            if self.on_profiles_change is not None:
                try:
                    self.on_profiles_change()
                except Exception as exc:
                    logger.warning("hot_reload on_profiles_change error: %s", exc)

        new_sk = self._skills_tree_sig(self.skills_dir, self.profiles_dir)
        if new_sk != self._skills_sig:
            self._skills_sig = new_sk
            triggered.append("skills")
            if self.on_skills_change is not None:
                try:
                    self.on_skills_change()
                except Exception as exc:
                    logger.warning("hot_reload on_skills_change error: %s", exc)

        new_ui = self._recursive_ext_sig(self.static_dir, _UI_EXTENSIONS)
        if new_ui != self._ui_sig:
            self._ui_sig = new_ui
            triggered.append("ui")
            if self.on_ui_change is not None:
                try:
                    self.on_ui_change()
                except Exception as exc:
                    logger.warning("hot_reload on_ui_change error: %s", exc)

        if self.python_dirs:
            new_py = self._python_tree_sig(self.python_dirs)
            if new_py != self._python_sig:
                changed_files = sorted(
                    k for k in (set(new_py.keys()) | set(self._python_sig.keys()))
                    if new_py.get(k) != self._python_sig.get(k)
                )
                if self._all_python_files_valid(changed_files):
                    self._python_sig = new_py
                    triggered.append("python")
                    if self.on_python_change is not None:
                        try:
                            self.on_python_change(changed_files)
                        except Exception as exc:
                            logger.warning("hot_reload on_python_change error: %s", exc)

        return triggered

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()

        def _loop() -> None:
            while not self._stop_event.wait(self.poll_interval):
                self.check_once()

        self._thread = threading.Thread(target=_loop, name="HotReloadWatcher", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=1.5)
            self._thread = None
