"""Layer 2: Copy-on-Write (CoW) Checkpoints & Atomic Rollback — O(1) instant snapshots with minimal disk usage."""

from __future__ import annotations

import json
import secrets
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class CheckpointManager:
    """Copy-on-Write workspace checkpoints: O(1) instant creation, backing up ONLY files actually mutated."""

    IGNORE_DIRS = {".git", "node_modules", "venv", ".venv", "__pycache__", "dist", "build", "workspace_memory"}

    def __init__(self, workspace_root: str | Path, workspace_memory_dir: str | Path) -> None:
        self.workspace_root = Path(workspace_root).resolve()
        self.checkpoints_dir = Path(workspace_memory_dir).resolve() / "checkpoints"
        self.checkpoints_dir.mkdir(parents=True, exist_ok=True)
        self.index_path = self.checkpoints_dir / "index.json"
        self.active_cow_checkpoint_id: str | None = None

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")

    def _load_index(self) -> list[dict[str, Any]]:
        if not self.index_path.exists():
            return []
        try:
            return json.loads(self.index_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return []

    def _save_index(self, items: list[dict[str, Any]]) -> None:
        self.index_path.write_text(
            json.dumps(items, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    def _collect_target_files(self, files: list[str] | None = None) -> list[Path]:
        if files:
            out: list[Path] = []
            for f in files:
                p = (self.workspace_root / f).resolve()
                try:
                    p.relative_to(self.workspace_root)
                except ValueError:
                    continue
                if p.exists() and p.is_file():
                    out.append(p)
            return out

        collected: list[Path] = []
        for p in sorted(self.workspace_root.rglob("*")):
            if any(part in self.IGNORE_DIRS for part in p.relative_to(self.workspace_root).parts):
                continue
            if p.is_file() and p.stat().st_size <= 2 * 1024 * 1024:
                collected.append(p)
            if len(collected) >= 300:
                break
        return collected

    def create_checkpoint(
        self,
        label: str = "",
        files: list[str] | None = None,
        cow: bool = False,
    ) -> str:
        """Create a checkpoint. When cow=True and files is None, uses O(1) Copy-on-Write (zero upfront copies)."""
        stamp = datetime.now(timezone.utc).astimezone().strftime("%Y%m%d_%H%M%S")
        ckpt_id = f"ckpt_{stamp}_{secrets.token_hex(2)}"
        snap_dir = self.checkpoints_dir / ckpt_id / "files"
        snap_dir.mkdir(parents=True, exist_ok=True)

        use_cow = bool(cow and files is None)
        rel_files: list[str] = []

        if not use_cow:
            targets = self._collect_target_files(files)
            for src in targets:
                rel = src.relative_to(self.workspace_root).as_posix()
                dst = snap_dir / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
                rel_files.append(rel)

        meta: dict[str, Any] = {
            "id": ckpt_id,
            "label": label.strip() or "Auto Checkpoint",
            "created_at": self._now_iso(),
            "mode": "cow" if use_cow else "snapshot",
            "file_count": len(rel_files),
            "files": rel_files,
            "created_files": [],
            "full_snapshot": (not use_cow and files is None),
        }
        (self.checkpoints_dir / ckpt_id / "manifest.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        index = self._load_index()
        index.append(meta)
        if len(index) > 30:
            oldest = index.pop(0)
            old_dir = self.checkpoints_dir / oldest["id"]
            if old_dir.exists():
                shutil.rmtree(old_dir, ignore_errors=True)
        self._save_index(index)
        if use_cow:
            self.active_cow_checkpoint_id = ckpt_id
            return f"OK: Created Copy-on-Write checkpoint '{ckpt_id}' ({meta['label']}, instant O(1))."
        return f"OK: Created checkpoint '{ckpt_id}' ({meta['label']}, {len(rel_files)} files)."

    def record_pre_mutation(self, rel_path: str, is_new_file: bool = False) -> None:
        """Copy-on-Write hook called automatically right before patch_file or create_file mutates a file."""
        ckpt_id = self.active_cow_checkpoint_id
        if not ckpt_id:
            return
        manifest_path = self.checkpoints_dir / ckpt_id / "manifest.json"
        if not manifest_path.exists():
            return
        meta = json.loads(manifest_path.read_text(encoding="utf-8"))
        if meta.get("mode") != "cow":
            return

        rel = Path(rel_path).as_posix()
        if rel in meta.get("files", []) or rel in meta.get("created_files", []):
            return  # Already recorded original state for this checkpoint!

        if is_new_file:
            meta.setdefault("created_files", []).append(rel)
        else:
            src = (self.workspace_root / rel).resolve()
            try:
                src.relative_to(self.workspace_root)
            except ValueError:
                return
            if src.exists() and src.is_file():
                dst = self.checkpoints_dir / ckpt_id / "files" / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
                meta.setdefault("files", []).append(rel)

        meta["file_count"] = len(meta.get("files", [])) + len(meta.get("created_files", []))
        manifest_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        index = self._load_index()
        for item in index:
            if item["id"] == ckpt_id:
                item["file_count"] = meta["file_count"]
                item["files"] = meta["files"]
                item["created_files"] = meta.get("created_files", [])
                break
        self._save_index(index)

    def list_checkpoints(self) -> list[dict[str, Any]]:
        items = self._load_index()
        items.sort(key=lambda x: x.get("created_at", ""), reverse=True)
        return items

    def list_checkpoints_text(self) -> str:
        items = self.list_checkpoints()
        if not items:
            return "(ยังไม่มี Checkpoint ใน workspace_memory/checkpoints/)"
        return json.dumps(items, ensure_ascii=False, indent=2)

    def rollback_checkpoint(self, checkpoint_id: str = "") -> str:
        """Restore files from the given checkpoint_id (or the latest checkpoint if omitted)."""
        items = self.list_checkpoints()
        if not items:
            return "ERROR: No checkpoints available to rollback."

        target_meta = None
        if not checkpoint_id:
            target_meta = items[0]
        else:
            for it in items:
                if it["id"] == checkpoint_id or it["id"].startswith(checkpoint_id):
                    target_meta = it
                    break
        if target_meta is None:
            return f"ERROR: Checkpoint '{checkpoint_id}' not found."

        ckpt_id = target_meta["id"]
        manifest_path = self.checkpoints_dir / ckpt_id / "manifest.json"
        if manifest_path.exists():
            target_meta = json.loads(manifest_path.read_text(encoding="utf-8"))
        snap_dir = self.checkpoints_dir / ckpt_id / "files"
        if not snap_dir.exists():
            return f"ERROR: Checkpoint directory missing for '{ckpt_id}'."

        restored = 0
        for rel in target_meta.get("files", []):
            src = snap_dir / rel
            dst = (self.workspace_root / rel).resolve()
            try:
                dst.relative_to(self.workspace_root)
            except ValueError:
                continue
            if src.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
                restored += 1

        removed = 0
        if target_meta.get("mode") == "cow":
            for rel in target_meta.get("created_files", []):
                dst = (self.workspace_root / rel).resolve()
                try:
                    dst.relative_to(self.workspace_root)
                except ValueError:
                    continue
                if dst.exists():
                    dst.unlink(missing_ok=True)
                    removed += 1
        elif target_meta.get("full_snapshot"):
            snap_set = set(target_meta.get("files", []))
            for cur in self._collect_target_files(None):
                rel = cur.relative_to(self.workspace_root).as_posix()
                if rel not in snap_set:
                    cur.unlink(missing_ok=True)
                    removed += 1

        return f"OK: Rolled back to checkpoint '{ckpt_id}' ({target_meta['label']}): restored {restored} file(s), removed {removed} post-checkpoint file(s)."
