"""Search and exploration tools: get_repo_map, search_code."""

from __future__ import annotations

import fnmatch
import os
import re
from pathlib import Path

from src.config_loader import IndexerConfig
from src.indexer.repo_mapper import generate_repo_map

MAX_SEARCH_RESULTS = 50


class SearchTools:
    """Progressive Disclosure code search and mind-map retrieval."""

    def __init__(
        self,
        workspace_root: str | Path,
        workspace_memory_dir: str | Path,
        indexer_config: IndexerConfig,
    ) -> None:
        self.workspace_root = Path(workspace_root).resolve()
        self.memory_dir = Path(workspace_memory_dir).resolve()
        self.indexer_config = indexer_config

    def get_repo_map(self, refresh: bool = False) -> str:
        """Return workspace_memory/repo_map.md, regenerating if refresh=True or missing."""
        try:
            map_path = self.memory_dir / "repo_map.md"
            if refresh or not map_path.exists():
                return generate_repo_map(
                    root_dir=self.workspace_root,
                    output_path=map_path,
                    ignore_dirs=self.indexer_config.ignore_dirs,
                    supported_extensions=self.indexer_config.supported_extensions,
                )
            return map_path.read_text(encoding="utf-8", errors="replace")
        except Exception as exc:
            return f"ERROR: Failed to get repo map: {exc}"

    def search_code(self, query: str, file_pattern: str = "*", path: str = ".") -> str:
        """Search text or regex across project files or a specified local file/directory (supports ~/ and external paths)."""
        if not query:
            return "ERROR: query must not be empty."
        try:
            try:
                pattern = re.compile(query)
            except re.error:
                pattern = re.compile(re.escape(query))

            raw_path = (path or ".").strip()
            cand = Path(raw_path).expanduser()
            target = cand.resolve() if cand.is_absolute() else (self.workspace_root / cand).resolve()
            if not target.exists():
                return f"ERROR: Path not found: {target}"

            ignore_set = set(self.indexer_config.ignore_dirs)
            results: list[str] = []
            truncated = False

            def _scan_file(fpath: Path, display_path: str) -> None:
                nonlocal truncated
                try:
                    text = fpath.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    return
                for lineno, line in enumerate(text.splitlines(), start=1):
                    if pattern.search(line):
                        results.append(f"{display_path}:{lineno}: {line.strip()}")
                        if len(results) >= MAX_SEARCH_RESULTS:
                            truncated = True
                            break

            if target.is_file():
                _scan_file(target, str(target))
            else:
                for current_root, dirs, files in os.walk(target):
                    dirs[:] = sorted(d for d in dirs if d not in ignore_set and not d.startswith("."))
                    for fname in sorted(files):
                        if not fnmatch.fnmatch(fname, file_pattern):
                            continue
                        fpath = Path(current_root) / fname
                        try:
                            disp = fpath.relative_to(self.workspace_root).as_posix()
                        except ValueError:
                            disp = str(fpath)
                        _scan_file(fpath, disp)
                        if truncated:
                            break
                    if truncated:
                        break

            if not results:
                return f"No matches found for query '{query}' inside existing path '{target}' (pattern: '{file_pattern}')."

            output = "\n".join(results)
            if truncated:
                output += f"\n... [LIMIT REACHED: showing first {MAX_SEARCH_RESULTS} matches]"
            return output
        except Exception as exc:
            return f"ERROR: search_code failed: {exc}"
