"""Modular mixin part 02 for MemoryManager."""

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


class MemoryManagerMixin02:
    def build_auto_recall_context(self, query: str, top_k: int = 4, max_chars: int = 1800) -> str:
        """Automatically scan Knowledge Graph, L2 session summaries, and past sessions for facts relevant to `query`."""
        q_tokens = self._tokenize_for_recall(query)
        if not q_tokens:
            return ""

        candidates: list[tuple[float, str, str]] = []  # (score, source_label, snippet)
        active_sid = str(self.active_session_meta.get("id") or "")

        def _score_and_add(source: str, text_block: str, boost: float = 1.0) -> None:
            clean = (text_block or "").strip()
            if len(clean) < 18:
                return
            t_tokens = self._tokenize_for_recall(clean)
            if not t_tokens:
                return
            overlap = len(q_tokens & t_tokens)
            if overlap <= 0:
                return
            score = (overlap / (len(q_tokens) ** 0.5 + 1.0)) * boost
            if score >= 0.35:
                candidates.append((score, source, clean[:460]))

        import json as _json
        agent_dir = self.get_agent_dir(self.role)
        is_default_prof = str(self.role or "").strip().lower() in ("prisma", "orchestrator", "")

        # 1. Knowledge Graph (isolated per profile; fallback to shared only for default profile)
        kg_raw = self._read_optional(agent_dir / "knowledge_graph.md")
        if not kg_raw and is_default_prof:
            kg_raw = self._read_optional(self.memory_dir / "knowledge_graph.md")
        if kg_raw:
            for chunk in re.split(r"\n(?=##+\s)", kg_raw):
                _score_and_add(f"KnowledgeGraph:{self.role}", chunk, boost=1.2)

        # 2. L2 Session Summary (isolated per profile)
        ss_raw = self._read_optional(agent_dir / "session_summary.md")
        if not ss_raw and is_default_prof:
            ss_raw = self._read_optional(self.memory_dir / "session_summary.md")
        if ss_raw:
            for chunk in re.split(r"\n(?=##+\s|---)", ss_raw):
                _score_and_add(f"SessionSummary:{self.role}", chunk, boost=1.1)

        # 3. Past Sessions (strictly profile-isolated + recency weighted so newer sessions win over stale ones)
        sess_dirs = [agent_dir / "sessions", self.memory_dir / "sessions"]
        seen_sids: set[str] = {active_sid} if active_sid else set()
        for sdir in sess_dirs:
            if not sdir.is_dir():
                continue
            for idx_sf, sf in enumerate(sorted(sdir.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:14]):
                try:
                    sdata = _json.loads(sf.read_text(encoding="utf-8"))
                    sid = str(sdata.get("id") or sf.stem)
                    if sid in seen_sids:
                        continue
                    seen_sids.add(sid)
                    s_prof = str(sdata.get("profile_id") or "").strip().lower()
                    if sdir == (self.memory_dir / "sessions"):
                        if s_prof:
                            if s_prof != self.role.lower():
                                continue
                        elif not is_default_prof:
                            continue
                    title = str(sdata.get("title") or "").strip()
                    summary = str(sdata.get("summary") or "").strip()
                    tail_txt = ""
                    msgs = sdata.get("l1_messages") or []
                    for pm in reversed(msgs[-6:]):
                        if pm.get("role") == "assistant" and str(pm.get("content") or "").strip():
                            tail_txt = str(pm["content"]).strip()[:240]
                            break
                    combined = f"ห้อง '{title}': {summary} {tail_txt}".strip()
                    recency_boost = max(0.55, 1.2 - idx_sf * 0.05)
                    _score_and_add(f"PastSession:{title or sid[-6:]}", combined, boost=recency_boost)
                except Exception:
                    continue

        # 4. Older profile memory / lessons beyond tail window (lower weight than recent sessions)
        for fname, label in (("memory.md", f"Memory:{self.role}"), ("lessons_learned.md", f"Lessons:{self.role}")):
            raw = self._read_optional(agent_dir / fname)
            if raw and len(raw) > 1200:
                older = raw[:-1000]
                for chunk in re.split(r"\n(?=##+\s|-\s\[)", older):
                    _score_and_add(label, chunk, boost=0.75)

        if not candidates:
            return ""
        candidates.sort(key=lambda x: x[0], reverse=True)
        out_lines: list[str] = []
        used = 0
        seen_snips: set[str] = set()
        for _, src, snip in candidates:
            sig = snip[:80]
            if sig in seen_snips:
                continue
            seen_snips.add(sig)
            line = f"- [{src}] {snip.replace(chr(10), ' ')}"
            if used + len(line) > max_chars:
                break
            out_lines.append(line)
            used += len(line)
            if len(out_lines) >= top_k:
                break
        return "\n".join(out_lines)

    def add_message(self, message: dict[str, Any], record_raw: bool = True) -> None:
        """Append a message to L1 working memory AND (unless synthetic) to uncompressed raw_messages for UI."""
        if not message.get("ts"):
            message["ts"] = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
        self.l1_messages.append(message)
        if record_raw and message.get("role") in ("user", "assistant"):
            content_s = str(message.get("content") or "")
            if not message.get("_is_rolling_summary") and not content_s.startswith("[AUTO-COMPACT SUMMARY]") and not content_s.lstrip().startswith("## Compressed Context Summary"):
                self.raw_messages.append(dict(message))

    def effective_request_budget(self) -> int:
        max_ctx = max(1, int(getattr(self.config.limits, "max_context_tokens", 32000)))
        max_req = max(1, int(getattr(self.config.limits, "max_request_tokens", max_ctx)))
        return min(max_ctx, max_req)

    def get_token_usage(self) -> dict[str, Any]:
        """Return current token usage across System Prompt + L1 messages with request budget & compression telemetry."""
        system_msg = {"role": "system", "content": self.load_system_prompt()}
        all_msgs = [system_msg] + self.l1_messages
        tool_schema_overhead = 2600 if self.role == 'orchestrator' else 1200
        current = count_messages_tokens(all_msgs) + tool_schema_overhead
        max_ctx = self.config.limits.max_context_tokens
        max_req = self.effective_request_budget()
        thr_ratio = float(self.config.limits.compact_threshold_ratio)
        ratio = current / max_req if max_req > 0 else 0.0
        return {
            "current_tokens": current,
            "max_tokens": max_req,
            "max_context_tokens": max_ctx,
            "max_request_tokens": max_req,
            "ratio": ratio,
            "threshold_ratio": thr_ratio,
            "threshold_pct": int(round(thr_ratio * 100)),
            "threshold_tokens": int(max_req * thr_ratio),
            "keep_recent_turns": self.config.limits.keep_recent_turns,
            "compression_stats": dict(self.compression_stats),
        }

    def maybe_auto_compact(self, force: bool = False) -> bool:
        """2-Stage Non-Disruptive Auto-Compression:
        Stage 1: Soft % threshold (compact_threshold_ratio * effective_request_budget).
        Stage 2: Hard max_request_tokens cap (trim older tool outputs + tighter keep_recent_turns).
        """
        usage = self.get_token_usage()
        before_tokens = usage["current_tokens"]
        budget = usage["max_request_tokens"]
        threshold = usage["threshold_tokens"]
        if not force and before_tokens < threshold:
            return False

        did_any = False
        reason = "manual" if force else f"auto>={usage['threshold_pct']}%"

        # Stage 1: 5-Tier Human-Like Pyramid Compaction (L0 -> L1(6) -> L2(4) -> L3(1) -> L4 SQLite Vault)
        sess_id = str(self.active_session_meta.get("session_id") or self.active_session_meta.get("id") or "").strip()
        did_compact = False
        if sess_id:
            from src.memory.compressor import _find_safe_split_index
            keep_n = max(2, int(self.config.limits.keep_recent_turns))
            min_batch = 6 if keep_n >= 10 else 2
            emergency = (not force) and (before_tokens >= int(budget * 0.90))
            split_idx = _find_safe_split_index(self.l1_messages, keep_n)

            # v103 Hysteresis: if emergency (>=90% budget) and normal keep_n doesn't free enough,
            # compress a larger chunk in ONE shot down toward ~55% budget (floor 8 msgs) so we never compact turn-by-turn!
            if emergency and split_idx < min_batch and len(self.l1_messages) > 8:
                target_tokens = int(budget * 0.55)
                floor_keep = min(8, keep_n)
                trial_keep = keep_n
                while trial_keep > floor_keep:
                    trial_keep = max(floor_keep, trial_keep - 4)
                    cand_idx = _find_safe_split_index(self.l1_messages, trial_keep)
                    if cand_idx > split_idx:
                        split_idx = cand_idx
                        est_rem = count_messages_tokens(self.l1_messages[split_idx:])
                        if est_rem <= target_tokens:
                            break

            # v103 Min-Batch Guard: skip tiny 1-5 msg compactions between 70%-89% so chat stays fast!
            should_run_pyr = split_idx > 0 and (force or emergency or split_idx >= min_batch)
            if should_run_pyr:
                old_slice = self.l1_messages[:split_idx]
                recent_slice = self.l1_messages[split_idx:]
                raw_len = len(self.raw_messages)
                end_idx = max(1, raw_len - len(recent_slice))
                start_idx = max(1, end_idx - len(old_slice) + 1)
                try:
                    self.pyramid.compact_slice_into_pyramid(
                        session_id=sess_id,
                        profile_id=self.role,
                        old_messages=old_slice,
                        start_msg_idx=start_idx,
                        end_msg_idx=end_idx,
                        summarize_fn=self.summarize_fn,
                    )
                    self.l1_messages = recent_slice
                    did_compact = True
                    did_any = True
                except Exception:
                    pass
        else:
            compacted, did_compact = auto_compact_messages(
                self.l1_messages,
                keep_recent_turns=self.config.limits.keep_recent_turns,
                summarize_fn=self.summarize_fn,
                max_summary_chars=max(8000, min(24000, int(budget * 0.20 * 3.5))),
            )
            if did_compact:
                self.l1_messages = compacted
                did_any = True

        # Stage 2: Enforce hard max_request_tokens cap if still over budget
        after_stage1 = self.get_token_usage()["current_tokens"]
        if after_stage1 > budget:
            trimmed, did_trim = trim_old_tool_outputs(self.l1_messages, keep_last_n=1, max_chars=200)
            if did_trim:
                self.l1_messages = trimmed
                did_any = True
                reason = f"hard_cap>{budget}"
            min_keep = min(4, max(2, int(self.config.limits.keep_recent_turns)))
            if self.get_token_usage()["current_tokens"] > budget and len(self.l1_messages) > min_keep and self.config.limits.keep_recent_turns > min_keep:
                comp2, did_c2 = auto_compact_messages(
                    self.l1_messages,
                    keep_recent_turns=min_keep,
                    summarize_fn=self.summarize_fn,
                    max_summary_chars=max(8000, min(20000, int(budget * 0.20 * 3.5))),
                )
                if did_c2:
                    self.l1_messages = comp2
                    did_any = True
                    reason = f"hard_cap>{budget}"

        if did_any:
            after_tokens = self.get_token_usage()["current_tokens"]
            saved = max(0, before_tokens - after_tokens)
            self.compression_stats["total_compressions"] = int(self.compression_stats.get("total_compressions", 0)) + 1
            self.compression_stats["last_saved_tokens"] = saved
            self.compression_stats["last_reason"] = reason
        return did_any

