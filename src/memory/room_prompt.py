"""Per-Room Project Prompt (.md) Manager.

Each chat room / session can have its own Markdown project prompt file at:
    workspace_memory/room_prompts/<profile_id>/<session_id>.md

Both the user (via Web UI / REST API) and the AI agent (via `manage_room_prompt` tool)
can read, edit, append to, or clear this file. When non-empty, its contents are
automatically injected into the active room's System Prompt so each project room
maintains its own rules, architecture, style, and conventions cleanly.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

ROOM_PROMPTS_DIRNAME = "room_prompts"
MAX_ROOM_PROMPT_CHARS = 12000


def _safe_slug(raw: str, fallback: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9._-]+", "_", (raw or "").strip()).strip("._-")
    return cleaned[:96] or fallback


def get_room_prompt_path(
    memory_dir: str | Path,
    session_id: str,
    profile_id: str = "prisma",
) -> Path:
    base = Path(memory_dir).resolve() / ROOM_PROMPTS_DIRNAME
    pid = _safe_slug(profile_id.lower() if profile_id else "prisma", "prisma")
    sid = _safe_slug(session_id, "default")
    target = (base / pid / f"{sid}.md").resolve()
    target.relative_to(base.resolve())
    return target


def read_room_prompt(
    memory_dir: str | Path,
    session_id: str,
    profile_id: str = "prisma",
) -> dict[str, Any]:
    mem_dir = Path(memory_dir).resolve()
    sid = (session_id or "").strip()
    pid = (profile_id or "prisma").strip().lower() or "prisma"
    if not sid or sid == "-":
        return {
            "session_id": sid,
            "profile_id": pid,
            "file_path": "",
            "rel_path": "",
            "exists": False,
            "content": "",
        }
    path = get_room_prompt_path(mem_dir, sid, pid)
    try:
        rel_path = path.relative_to(mem_dir.parent).as_posix()
    except ValueError:
        rel_path = str(path)
    exists = path.is_file()
    content = ""
    if exists:
        try:
            content = path.read_text(encoding="utf-8", errors="replace").strip()
        except OSError:
            content = ""
    return {
        "session_id": sid,
        "profile_id": pid,
        "file_path": str(path),
        "rel_path": rel_path,
        "exists": exists,
        "content": content,
    }


def write_room_prompt(
    memory_dir: str | Path,
    session_id: str,
    content: str = "",
    profile_id: str = "prisma",
    mode: str = "replace",
) -> dict[str, Any]:
    mem_dir = Path(memory_dir).resolve()
    sid = (session_id or "").strip()
    pid = (profile_id or "prisma").strip().lower() or "prisma"
    if not sid or sid == "-":
        raise ValueError("session_id is required to update a room project prompt.")
    path = get_room_prompt_path(mem_dir, sid, pid)
    path.parent.mkdir(parents=True, exist_ok=True)
    m = (mode or "replace").strip().lower()
    text = (content or "").strip()

    if m == "clear" or (m == "replace" and not text):
        if path.exists():
            path.unlink()
        return read_room_prompt(mem_dir, sid, pid)

    if m == "append" and path.is_file():
        existing = path.read_text(encoding="utf-8", errors="replace").strip()
        merged = (existing + "\n\n" + text).strip() if existing else text
        path.write_text(merged + "\n", encoding="utf-8")
    else:
        path.write_text(text + "\n", encoding="utf-8")
    return read_room_prompt(mem_dir, sid, pid)


def get_room_prompt_assist_path(
    memory_dir: str | Path,
    session_id: str,
    profile_id: str = "prisma",
) -> Path:
    base = Path(memory_dir).resolve() / ROOM_PROMPTS_DIRNAME
    pid = _safe_slug(profile_id.lower() if profile_id else "prisma", "prisma")
    sid = _safe_slug(session_id, "default")
    target = (base / pid / f"{sid}.assist.json").resolve()
    target.relative_to(base.resolve())
    return target


def read_room_prompt_assist_history(
    memory_dir: str | Path,
    session_id: str,
    profile_id: str = "prisma",
) -> list[dict[str, Any]]:
    sid = (session_id or "").strip()
    if not sid or sid == "-":
        return []
    path = get_room_prompt_assist_path(memory_dir, sid, profile_id)
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        if isinstance(data, list):
            return [m for m in data if isinstance(m, dict) and m.get("role") in ("user", "assistant")]
    except (OSError, ValueError):
        return []
    return []


def append_room_prompt_assist_turn(
    memory_dir: str | Path,
    session_id: str,
    profile_id: str,
    user_msg: str,
    assistant_reply: str,
    updated_prompt: str = "",
) -> list[dict[str, Any]]:
    sid = (session_id or "").strip()
    if not sid or sid == "-":
        return []
    path = get_room_prompt_assist_path(memory_dir, sid, profile_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    hist = read_room_prompt_assist_history(memory_dir, sid, profile_id)
    hist.append({"role": "user", "content": str(user_msg or "").strip()})
    hist.append({
        "role": "assistant",
        "content": str(assistant_reply or "").strip(),
        "updated_prompt": str(updated_prompt or "").strip(),
    })
    hist = hist[-40:]
    path.write_text(json.dumps(hist, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return hist


def clear_room_prompt_assist_history(
    memory_dir: str | Path,
    session_id: str,
    profile_id: str = "prisma",
) -> None:
    sid = (session_id or "").strip()
    if not sid or sid == "-":
        return
    path = get_room_prompt_assist_path(memory_dir, sid, profile_id)
    path.unlink(missing_ok=True)
