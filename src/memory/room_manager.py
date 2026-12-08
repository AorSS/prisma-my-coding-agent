from __future__ import annotations

import json
import os
import re
import threading
import time
import uuid
from pathlib import Path
from typing import Any


class RoomManager:
    """Manages unlimited Shared Group Chat Rooms with Invite/Kick members and Shared Presentation Artifacts."""

    def __init__(self, memory_dir: Path) -> None:
        self.rooms_dir = Path(memory_dir) / "rooms"
        self.rooms_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()

    def _safe_id(self, room_id: str) -> str:
        clean = re.sub(r"[^a-zA-Z0-9_-]+", "", (room_id or "").strip())
        if not clean:
            raise ValueError("room_id must not be empty")
        return clean

    def _room_path(self, room_id: str) -> Path:
        return self.rooms_dir / f"{self._safe_id(room_id)}.json"

    def _save_atomic(self, room: dict[str, Any]) -> dict[str, Any]:
        room["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        path = self._room_path(room["id"])
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(room, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, path)
        return room

    def list_rooms(self) -> list[dict[str, Any]]:
        with self._lock:
            out: list[dict[str, Any]] = []
            for p in sorted(self.rooms_dir.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True):
                try:
                    data = json.loads(p.read_text(encoding="utf-8"))
                    out.append(
                        {
                            "id": data.get("id", p.stem),
                            "title": data.get("title", p.stem),
                            "members": list(data.get("members") or []),
                            "message_count": len(data.get("messages") or []),
                            "artifact_count": len(data.get("artifacts") or []),
                            "updated_at": data.get("updated_at", ""),
                        }
                    )
                except Exception:
                    continue
            return out

    def create_room(self, title: str, members: list[str] | None = None) -> dict[str, Any]:
        with self._lock:
            rid = f"room_{uuid.uuid4().hex[:8]}"
            clean_members: list[str] = []
            for m in (members or []):
                s = re.sub(r"[^a-zA-Z0-9_-]+", "", str(m).strip().lower())
                if s and s not in clean_members:
                    clean_members.append(s)
            now = time.strftime("%Y-%m-%dT%H:%M:%S")
            room = {
                "id": rid,
                "title": (title or "ห้องประชุมกลุ่ม").strip()[:80],
                "members": clean_members,
                "messages": [],
                "artifacts": [],
                "created_at": now,
                "updated_at": now,
            }
            return self._save_atomic(room)

    def get_room(self, room_id: str) -> dict[str, Any] | None:
        with self._lock:
            path = self._room_path(room_id)
            if not path.exists():
                return None
            return json.loads(path.read_text(encoding="utf-8"))

    def delete_room(self, room_id: str) -> bool:
        with self._lock:
            path = self._room_path(room_id)
            if path.exists():
                path.unlink()
                return True
            return False

    def invite_member(self, room_id: str, profile_id: str) -> dict[str, Any]:
        with self._lock:
            room = self.get_room(room_id)
            if not room:
                raise FileNotFoundError(f"Room '{room_id}' not found")
            safe_p = re.sub(r"[^a-zA-Z0-9_-]+", "", (profile_id or "").strip().lower())
            if not safe_p:
                raise ValueError("profile_id must not be empty")
            members = list(room.get("members") or [])
            if safe_p not in members:
                members.append(safe_p)
                room["members"] = members
                room["messages"].append(
                    {
                        "role": "system",
                        "sender": "system",
                        "content": f"เชิญ @{safe_p} เข้าร่วมห้องแล้ว",
                        "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
                    }
                )
            return self._save_atomic(room)

    def kick_member(self, room_id: str, profile_id: str) -> dict[str, Any]:
        with self._lock:
            room = self.get_room(room_id)
            if not room:
                raise FileNotFoundError(f"Room '{room_id}' not found")
            safe_p = re.sub(r"[^a-zA-Z0-9_-]+", "", (profile_id or "").strip().lower())
            members = [m for m in (room.get("members") or []) if m != safe_p]
            room["members"] = members
            room["messages"].append(
                {
                    "role": "system",
                    "sender": "system",
                    "content": f"นำ @{safe_p} ออกจากห้องแล้ว",
                    "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
                }
            )
            return self._save_atomic(room)

    def append_message(self, room_id: str, role: str, sender: str, content: str) -> dict[str, Any]:
        with self._lock:
            room = self.get_room(room_id)
            if not room:
                raise FileNotFoundError(f"Room '{room_id}' not found")
            room.setdefault("messages", []).append(
                {
                    "role": role,
                    "sender": sender,
                    "content": content,
                    "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
                }
            )
            return self._save_atomic(room)

    def add_artifact(
        self,
        room_id: str,
        title: str,
        content: str,
        kind: str = "markdown",
        sender: str = "user",
    ) -> dict[str, Any]:
        with self._lock:
            room = self.get_room(room_id)
            if not room:
                raise FileNotFoundError(f"Room '{room_id}' not found")
            art = {
                "id": f"art_{uuid.uuid4().hex[:8]}",
                "title": (title or "Presentation Note").strip()[:100],
                "kind": (kind or "markdown").strip().lower(),
                "content": str(content or ""),
                "sender": sender,
                "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
            }
            room.setdefault("artifacts", []).insert(0, art)
            room["artifacts"] = room["artifacts"][:40]
            self._save_atomic(room)
            return art

    def delete_artifact(self, room_id: str, artifact_id: str) -> bool:
        with self._lock:
            room = self.get_room(room_id)
            if not room:
                return False
            before = len(room.get("artifacts") or [])
            room["artifacts"] = [a for a in (room.get("artifacts") or []) if a.get("id") != artifact_id]
            if len(room["artifacts"]) != before:
                self._save_atomic(room)
                return True
            return False
