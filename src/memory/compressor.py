"""3-Level Context Compressor (Truncate / Auto-Compact / Task-Boundary Flush)."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

try:
    import tiktoken  # type: ignore
except ImportError:
    tiktoken = None

COMPACT_PROMPT_TEMPLATE = """คุณคือระบบบีบอัดความจำการสนทนาแบบโครงสร้าง (Structured Context Compressor v127)
หน้าที่ของคุณคือบีบอัดบทสนทนาเก่าโดยห้ามทำข้อเท็จจริงดิบสูญหาย ห้ามตอบคำถามผู้ใช้เอง และต้องรักษา Path/Port/URL/Model/เงื่อนไขตรงตามต้นฉบับ
ต้องตอบกลับตามโครงสร้าง Markdown Schema 5 หมวดนี้เท่านั้น:

## Compressed Context Summary
- **1. User Requests & Active Goal:** (คำขอของผู้ใช้ตามลำดับเวลา และเป้าหมายหลักที่กำลังทำอยู่)
- **2. Completed Actions & Verified Files:** (สิ่งที่ทำเสร็จและยืนยันผลแล้ว พร้อมรายชื่อไฟล์/ช่วงบรรทัดที่อ่านหรือแก้ หรือ "None")
- **3. Exact Facts, Paths, Ports & URLs (Verbatim):** (Path ไฟล์/โฟลเดอร์เต็ม, เลขพอร์ต, URL, ชื่อโมเดล, Token/ID, และค่า Config จริง — ก๊อปตรงๆ ห้ามย่อ)
- **4. Dead Ends & Failed Attempts:** (สิ่งที่ลองแล้วพัง, Timeout, Error เพื่อไม่ให้บอทวนทำซ้ำ หรือ "None")
- **5. Next Steps & User Constraints:** (ขั้นตอนถัดไปที่ค้างอยู่ และกฎ/ข้อห้ามเฉพาะตัวที่ผู้ใช้สั่งไว้)
"""


def estimate_tokens(text: str) -> int:
    """Count tokens using tiktoken if available, else a deterministic heuristic."""
    if not text:
        return 0
    if tiktoken is not None:
        try:
            enc = tiktoken.get_encoding("cl100k_base")
            return len(enc.encode(text))
        except Exception:
            pass
    # Thai/CJK/non-ASCII chars average ~1.05 tokens/char on Gemini/BPE; ASCII averages ~1 token per 3.6 chars
    non_ascii = sum(1 for ch in text if ord(ch) > 127)
    ascii_cnt = len(text) - non_ascii
    return max(1, int(ascii_cnt / 3.6 + non_ascii * 1.05))


_BASE64_DATA_URI_RE = re.compile(r"data:image/[a-zA-Z0-9.+-]+;base64,[A-Za-z0-9+/=\s]{128,}")


def _estimate_content_tokens(content: Any) -> int:
    """Estimate tokens for string or multimodal content without counting raw base64 image bytes as text."""
    if content is None:
        return 0
    if isinstance(content, str):
        if "data:image/" in content and ";base64," in content:
            matches = _BASE64_DATA_URI_RE.findall(content)
            stripped = _BASE64_DATA_URI_RE.sub("", content)
            return estimate_tokens(stripped) + len(matches) * 512
        return estimate_tokens(content)
    if isinstance(content, list):
        sub_total = 0
        for part in content:
            if isinstance(part, dict):
                ptype = str(part.get("type") or "").lower()
                if ptype in ("image_url", "image", "input_image") or "inline_data" in part or "image_url" in part:
                    sub_total += 512
                    continue
                if "text" in part and isinstance(part["text"], str):
                    sub_total += _estimate_content_tokens(part["text"])
                    continue
            sub_total += _estimate_content_tokens(json.dumps(part, ensure_ascii=False))
        return sub_total
    return _estimate_content_tokens(json.dumps(content, ensure_ascii=False))


def count_messages_tokens(messages: list[dict[str, Any]]) -> int:
    """Estimate total token count across a list of chat messages."""
    total = 0
    for msg in messages:
        total += 4  # message framing overhead
        total += _estimate_content_tokens(msg.get("content"))
        tool_calls = msg.get("tool_calls")
        if tool_calls:
            total += _estimate_content_tokens(json.dumps(tool_calls, ensure_ascii=False))
    return total


def truncate_tool_output(output: str, max_lines: int = 100) -> str:
    """Level 1: Instant Tool Output Truncation (keep first 25% + last 75%)."""
    if not output:
        return output
    lines = output.splitlines()
    if len(lines) <= max_lines:
        return output

    head_count = max(1, int(max_lines * 0.25))
    tail_count = max(1, max_lines - head_count)
    truncated_count = len(lines) - (head_count + tail_count)

    head = "\n".join(lines[:head_count])
    tail = "\n".join(lines[-tail_count:])
    return f"{head}\n... [TRUNCATED {truncated_count} LINES] ...\n{tail}"


def _find_safe_split_index(messages: list[dict[str, Any]], keep_recent_turns: int) -> int:
    """Find split index so we keep recent messages without cutting a tool_call/tool pair."""
    if len(messages) <= keep_recent_turns:
        return 0

    split_idx = max(0, len(messages) - keep_recent_turns)

    # Walk backward if split_idx lands on a tool result message so its preceding
    # assistant message with tool_calls stays together in recent_messages.
    while split_idx > 0 and messages[split_idx].get("role") == "tool":
        split_idx -= 1

    # If the message right before split_idx is an assistant with tool_calls whose
    # tool responses are in recent_messages, move split_idx back to include it.
    if split_idx > 0 and messages[split_idx - 1].get("role") == "assistant" and messages[
        split_idx - 1
    ].get("tool_calls"):
        split_idx -= 1

    return split_idx


def _fallback_summary(old_messages: list[dict[str, Any]]) -> str:
    """Deterministic fallback summary if compressor LLM call fails — preserves actual user/assistant dialogue."""
    snippets: list[str] = []
    for msg in old_messages[-8:]:
        role = msg.get("role", "unknown")
        if role not in ("user", "assistant"):
            continue
        content = str(msg.get("content") or "").strip().replace("\n", " ")[:240]
        if content:
            snippets.append(f"[{role}] {content}")
    joined = " | ".join(snippets) if snippets else "No prior conversation recorded."
    return (
        "## Compressed Context Summary\n"
        f"- **Conversation Topic & Context:** {joined}\n"
        f"- **Files Inspected:** Refer to prior turns ({len(old_messages)} messages compacted)\n"
        "- **Changes Made:** None\n"
        "- **Key Decisions & Facts:** Preserved from compacted conversation history\n"
        "- **Current Blockers / Open Questions:** None\n"
    )


def auto_compact_messages(
    messages: list[dict[str, Any]],
    keep_recent_turns: int,
    summarize_fn: Callable[[str], str] | None = None,
    max_summary_chars: int = 16000,
) -> tuple[list[dict[str, Any]], bool]:
    """Level 2: Auto-Compact old L1 messages into a single structured summary message.

    Returns (new_messages, did_compact).
    """
    split_idx = _find_safe_split_index(messages, keep_recent_turns)
    if split_idx <= 0:
        return messages, False

    old_messages = messages[:split_idx]
    recent_messages = messages[split_idx:]

    # CRITICAL GUARD (v83): Prevent recursive summarization (never re-summarize a previous rolling summary!)
    prior_summary_blocks: list[str] = []
    fresh_old_messages: list[dict[str, Any]] = []
    for m in old_messages:
        c_str = str(m.get("content") or "")
        if m.get("_is_rolling_summary") or c_str.lstrip().startswith("## Compressed Context Summary"):
            body_only = re.sub(r"^##\s*Compressed Context Summary\s*", "", c_str.strip()).strip()
            if body_only:
                prior_summary_blocks.append(body_only)
        else:
            fresh_old_messages.append(m)

    if not fresh_old_messages:
        return messages, False

    serialized = json.dumps(fresh_old_messages, ensure_ascii=False, indent=2)
    prompt = f"{COMPACT_PROMPT_TEMPLATE}\n\n---\nConversation to compress (new turns only):\n{serialized}"

    new_chunk_summary: str
    if summarize_fn is not None:
        try:
            new_chunk_summary = summarize_fn(prompt).strip()
            new_chunk_summary = re.sub(r"^##\s*Compressed Context Summary\s*", "", new_chunk_summary).strip()
        except Exception:
            new_chunk_summary = re.sub(r"^##\s*Compressed Context Summary\s*", "", _fallback_summary(fresh_old_messages)).strip()
    else:
        new_chunk_summary = re.sub(r"^##\s*Compressed Context Summary\s*", "", _fallback_summary(fresh_old_messages)).strip()

    # Merge prior rolling summary + newly compressed chunk with a strict character bound (no recursive LLM re-pass!)
    combined_parts = prior_summary_blocks + ([new_chunk_summary] if new_chunk_summary else [])
    merged_body = "\n\n".join(p for p in combined_parts if p).strip()
    cap = max(4000, int(max_summary_chars or 16000))
    if len(merged_body) > cap:
        merged_body = "... (older summary truncated) ...\n" + merged_body[-(cap - 200):]
    summary_text = f"## Compressed Context Summary\n{merged_body}"

    summary_message = {
        "role": "user",
        "content": summary_text,
        "_is_rolling_summary": True,
    }
    return [summary_message] + recent_messages, True


def flush_task_boundary(
    session_summary_path: str | Path,
    task_id: str,
    task_title: str,
    notes: str = "",
) -> list[dict[str, Any]]:
    """Level 3: Append completed task summary to L2 session_summary.md and return empty L1."""
    path = Path(session_summary_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M")
    if not path.exists():
        path.write_text("# Session Summary (L2 Episodic Memory)\n\n", encoding="utf-8")

    note_line = f" — {notes.strip()}" if notes.strip() else ""
    entry = f"- **[{timestamp}] {task_id}**: {task_title}{note_line}\n"
    with path.open("a", encoding="utf-8") as fh:
        fh.write(entry)

    return []


def trim_old_tool_outputs(messages: list[dict[str, Any]], keep_last_n: int = 2, max_chars: int = 240) -> tuple[list[dict[str, Any]], bool]:
    """Non-disruptive Stage-2 trimmer: shrink bulky older tool outputs while keeping recent tool turns intact."""
    tool_indices = [i for i, m in enumerate(messages) if m.get("role") == "tool"]
    if len(tool_indices) <= keep_last_n:
        return messages, False
    trim_targets = set(tool_indices[:-keep_last_n])
    changed = False
    out: list[dict[str, Any]] = []
    for idx, m in enumerate(messages):
        if idx in trim_targets and len(str(m.get("content") or "")) > max_chars:
            clone = dict(m)
            clone["content"] = str(m["content"])[:max_chars] + "\n... [auto-trimmed older tool output to fit max_request_tokens]"
            out.append(clone)
            changed = True
        else:
            out.append(m)
    return out, changed
