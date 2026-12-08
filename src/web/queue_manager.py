"""Transparent Editable Prompt Queue (workspace_memory/prompt_queue.json)."""

from __future__ import annotations

import json
import secrets
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class PromptQueueManager:
    """File-backed editable prompt queue supporting add, edit, reorder, delete, and pause/resume."""

    def __init__(self, workspace_memory_dir: str | Path) -> None:
        self.memory_dir = Path(workspace_memory_dir).resolve()
        self.memory_dir.mkdir(parents=True, exist_ok=True)
        self.queue_path = self.memory_dir / "prompt_queue.json"

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")

    def load(self) -> dict[str, Any]:
        if not self.queue_path.exists():
            return {"paused": False, "items": []}
        return json.loads(self.queue_path.read_text(encoding="utf-8"))

    def save(self, data: dict[str, Any]) -> None:
        self.queue_path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    def add_item(
        self,
        text: str,
        role: str = "orchestrator",
        attachments: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        data = self.load()
        item = {
            "id": f"q_{secrets.token_hex(3)}",
            "text": text.strip(),
            "role": role,
            "attachments": list(attachments or []),
            "status": "queued",
            "created_at": self._now_iso(),
            "updated_at": self._now_iso(),
            "result_preview": "",
        }
        data["items"].append(item)
        self.save(data)
        return item

    def edit_item(self, item_id: str, new_text: str, new_role: str | None = None) -> dict[str, Any]:
        data = self.load()
        for item in data["items"]:
            if item["id"] == item_id:
                if item["status"] == "running":
                    raise ValueError("Cannot edit a queue item while it is running.")
                item["text"] = new_text.strip()
                if new_role:
                    item["role"] = new_role
                item["updated_at"] = self._now_iso()
                self.save(data)
                return item
        raise KeyError(f"Queue item '{item_id}' not found.")

    def move_item(self, item_id: str, direction: str) -> list[dict[str, Any]]:
        data = self.load()
        items = data["items"]
        idx = next((i for i, it in enumerate(items) if it["id"] == item_id), None)
        if idx is None:
            raise KeyError(f"Queue item '{item_id}' not found.")
        if direction == "up" and idx > 0:
            items[idx - 1], items[idx] = items[idx], items[idx - 1]
        elif direction == "down" and idx < len(items) - 1:
            items[idx + 1], items[idx] = items[idx], items[idx + 1]
        self.save(data)
        return items

    def delete_item(self, item_id: str) -> bool:
        data = self.load()
        before = len(data["items"])
        data["items"] = [it for it in data["items"] if it["id"] != item_id]
        self.save(data)
        return len(data["items"]) < before

    def set_paused(self, paused: bool) -> dict[str, Any]:
        data = self.load()
        data["paused"] = bool(paused)
        self.save(data)
        return data

    def next_queued(self) -> dict[str, Any] | None:
        data = self.load()
        if data.get("paused"):
            return None
        for item in data["items"]:
            if item.get("status") == "queued":
                return item
        return None

    def mark_status(self, item_id: str, status: str, result_preview: str = "") -> None:
        data = self.load()
        for item in data["items"]:
            if item["id"] == item_id:
                item["status"] = status
                item["updated_at"] = self._now_iso()
                if result_preview:
                    item["result_preview"] = result_preview[:240]
                break
        self.save(data)
