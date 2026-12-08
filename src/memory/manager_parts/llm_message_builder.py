"""Modular mixin part 03 for MemoryManager."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
from src.config_loader import AppConfig
from src.memory.memory_pyramid import MemoryPyramidManager, STOP_WORDS
from src.memory.compressor import (
    auto_compact_messages,
    count_messages_tokens,
    flush_task_boundary,
    trim_old_tool_outputs,
)
from src.skills.skill_manager import SkillManager


def _prune_desktop_frame_images(messages: list[dict[str, Any]], keep_latest: int = 2) -> list[dict[str, Any]]:
    """Keep Vision image payloads only on the latest N _desktop_frame messages; older frames keep text receipts."""
    frame_indices = [i for i, m in enumerate(messages) if m.get("_desktop_frame") and m.get("images")]
    if len(frame_indices) <= keep_latest:
        return messages
    drop_set = set(frame_indices[:-keep_latest])
    out: list[dict[str, Any]] = []
    for i, m in enumerate(messages):
        if i in drop_set:
            cloned = dict(m)
            cloned.pop("images", None)
            out.append(cloned)
        else:
            out.append(m)
    return out


class MemoryManagerMixin03:
    def build_messages_for_llm(self) -> tuple[list[dict[str, Any]], bool]:
        """Auto-compact if needed, inject any rolling summary into the system prompt (never as a colliding user turn), and return clean messages."""
        did_compact = self.maybe_auto_compact(force=False)
        system_prompt = self.load_system_prompt()

        summary_blocks: list[str] = []
        dialog_messages: list[dict[str, Any]] = []
        for m in self.l1_messages:
            c_str = str(m.get("content") or "")
            if m.get("_is_rolling_summary") or c_str.lstrip().startswith("## Compressed Context Summary"):
                if c_str.strip():
                    summary_blocks.append(c_str.strip())
            else:
                dialog_messages.append(m)

        sess_id = str(self.active_session_meta.get("session_id") or self.active_session_meta.get("id") or "").strip()
        latest_q = ""
        for _dm in reversed(dialog_messages):
            if _dm.get("role") == "user" and str(_dm.get("content") or "").strip():
                latest_q = str(_dm.get("content") or "").strip()
                break
        if sess_id:
            try:
                pyramid_block = self.pyramid.render_prompt_memory_block(sess_id, latest_user_query=latest_q)
                if pyramid_block:
                    system_prompt = (system_prompt or "") + "\n\n" + pyramid_block
            except Exception:
                pass

        if summary_blocks:
            merged_summary = "\n\n".join(summary_blocks)
            summary_section = (
                "\n\n<PRIOR_CONVERSATION_SUMMARY>\n"
                "นี่คือสรุปความจำพื้นหลังของการสนทนาก่อนหน้านี้ (ใช้อ้างอิงบริบทเท่านั้น — "
                "ห้ามตอบกลับหรือทวนรายงานสรุปนี้โดยตรง ให้ตอบเฉพาะคำถาม/ข้อความล่าสุดของผู้ใช้ในบทสนทนาด้านล่าง):\n"
                f"{merged_summary}\n"
                "</PRIOR_CONVERSATION_SUMMARY>"
            )
            system_prompt = (system_prompt or "") + summary_section

        # Attach compact Work Receipt onto assistant messages in L0 so bot remembers what tools it just ran!
        clean_dialog: list[dict[str, Any]] = []
        for dm in dialog_messages:
            receipt = str(dm.get("_work_receipt") or "").strip()
            if receipt and dm.get("role") == "assistant":
                dm_copy = dict(dm)
                dm_copy["content"] = f"{str(dm.get('content') or '')}\n\n[Work Receipt: {receipt}]".strip()
                clean_dialog.append(dm_copy)
            else:
                clean_dialog.append(dm)

        messages: list[dict[str, Any]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.extend(clean_dialog)

        # v112 Pre-Flight Hard Token Guard: never blast an oversized payload into the LLM API!
        hard_budget = int(getattr(self.config.limits, "max_request_tokens", 0) or getattr(self.config.limits, "max_context_tokens", 0) or 0)
        if hard_budget > 0:
            try:
                from src.memory.compressor import count_messages_tokens

                if count_messages_tokens(messages) > hard_budget:
                    # Pass 1: Slim oversized old tool outputs (except the latest 2 messages)
                    for idx in range(1, max(1, len(messages) - 2)):
                        if messages[idx].get("role") == "tool":
                            tc = str(messages[idx].get("content") or "")
                            if len(tc) > 1200:
                                messages[idx] = dict(
                                    messages[idx],
                                    content=tc[:600] + "\n...[trimmed by pre-flight token guard]...\n" + tc[-300:],
                                )
                    # Pass 2: Drop oldest non-system dialog messages while preserving latest user turn & tool-pair integrity
                    sys_part = messages[:1] if (messages and messages[0].get("role") == "system") else []
                    body_part = messages[len(sys_part):]
                    while len(body_part) > 2 and count_messages_tokens(sys_part + body_part) > hard_budget:
                        body_part.pop(0)
                        while body_part and body_part[0].get('role') == 'tool': body_part.pop(0)
                    messages = sys_part + body_part
            except Exception:
                pass

        messages = _prune_desktop_frame_images(messages, keep_latest=2)
        return messages, did_compact

    def flush_after_task(self, task_id: str, task_title: str, notes: str = "") -> None:
        """Level 3: Record summary into L2 session_summary.md and clear L1 RAM."""
        self.l1_messages = flush_task_boundary(
            session_summary_path=self.memory_dir / "session_summary.md",
            task_id=task_id,
            task_title=task_title,
            notes=notes,
        )

