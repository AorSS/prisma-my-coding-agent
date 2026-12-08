"""Sub-Layer 3B: L2 Virtual Working RAM (Ephemeral Scratchpad with Automatic Hard-Flush)."""

from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class VirtualRAMManager:
    """File-backed ephemeral working RAM for active sub-tasks; hard-flushed on every state transition."""

    def __init__(self, workspace_memory_dir: str | Path) -> None:
        self.vram_dir = Path(workspace_memory_dir).resolve() / "virtual_ram"
        self.vram_dir.mkdir(parents=True, exist_ok=True)
        self.active_scope: str = "default"

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")

    def _scope_dir(self, scope: str | None = None) -> Path:
        safe = Path(scope or self.active_scope or "default").name
        d = self.vram_dir / safe
        d.mkdir(parents=True, exist_ok=True)
        return d

    def init_subtask_ram(self, subtask_id: str) -> str:
        """Initialize a clean, isolated L2 Virtual RAM buffer for an atomic sub-task."""
        self.active_scope = subtask_id.strip() or "default"
        d = self._scope_dir(self.active_scope)
        if d.exists():
            shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True, exist_ok=True)
        meta = {"subtask_id": self.active_scope, "initialized_at": self._now_iso(), "entries": 0}
        (d / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return f"OK: Initialized clean L2 Virtual RAM for '{self.active_scope}'."

    def write_scratchpad(self, content: str, section: str = "analysis") -> str:
        """Stage intermediate reasoning, diffs, or retry hypotheses into L2 Virtual RAM."""
        text = (content or "").strip()
        if not text:
            return "ERROR: scratchpad content must not be empty."
        d = self._scope_dir()
        pad = d / "scratchpad.md"
        header = f"\n## [{self._now_iso()}] {section.strip() or 'notes'}\n{text}\n"
        with pad.open("a", encoding="utf-8") as f:
            f.write(header)
        return f"OK: Staged {len(text)} chars into L2 Virtual RAM ({self.active_scope}/{section})."

    def read_scratchpad(self) -> str:
        """Read current active sub-task's L2 Virtual RAM scratchpad."""
        pad = self._scope_dir() / "scratchpad.md"
        if not pad.exists():
            return f"(L2 Virtual RAM for '{self.active_scope}' is empty)"
        return pad.read_text(encoding="utf-8", errors="replace").strip()

    def hard_flush(self, scope: str | None = None) -> str:
        """Hard-flush ephemeral L2 Virtual RAM immediately upon sub-task transition (DONE / BLOCKED)."""
        target = scope or self.active_scope or "default"
        d = self.vram_dir / Path(target).name
        removed_files = 0
        if d.exists():
            removed_files = sum(1 for p in d.rglob("*") if p.is_file())
            shutil.rmtree(d, ignore_errors=True)
        if target == self.active_scope:
            self.active_scope = "default"
        return f"OK: Hard-flushed L2 Virtual RAM for '{target}' ({removed_files} ephemeral file(s) cleared)."
