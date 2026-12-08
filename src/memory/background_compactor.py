"""v239 Unified Background Memory Compactor (20-50 Dual-Trigger + Hybrid SQLite/RAM Hot Cache).

Design goals:
- Single shared compaction engine for BOTH Text Mode and Voice Mode in the same room.
- Event-driven ThreadPoolExecutor (0% idle CPU; runs concurrently with voice turns, voice jobs & evolution).
- Per-session Single-Flight concurrency guard (no duplicate overlapping compactions on the same session).
- Releases session lock during slow LLM summarization so /voice-turn and text chat never block.
- Watermark-based zero-gap context assembly:
    [Memory Pyramid L3->L2->L1 + Pinned Anchors from SQLite]
    + [ALL uncompressed messages after `compressed_up_to_id` (naturally 20-50 msgs)]
- Hybrid LRU RAM Hot Cache (max 4 active sessions) backed by SQLite (`prisma_sessions.db`).
- Voice Smart Trim: preserves spoken text verbatim while condensing giant fenced code blocks.
"""

from __future__ import annotations

import hashlib
import logging
import re
import threading
import time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from typing import Any, Callable

from src.memory.compressor import _find_safe_split_index, count_messages_tokens

logger = logging.getLogger(__name__)

# v239 Unified 20-50 Dual-Trigger defaults
DEFAULT_KEEP_RECENT_MESSAGES = 20
DEFAULT_MAX_UNCOMPRESSED_MESSAGES = 50
DEFAULT_VOICE_TOKEN_TRIGGER = 6000
DEFAULT_VOICE_MAX_CHARS = 16000
DEFAULT_PYRAMID_MAX_CHARS = 5200
HOT_CACHE_MAX_SESSIONS = 4

_FENCED_CODE_RE = re.compile(r"```([a-zA-Z0-9_+-]*)\n([\s\S]*?)```", re.MULTILINE)


def smart_trim_voice_message(content: str, max_msg_chars: int = 900) -> str:
    """Keep spoken/conversational text intact while condensing huge code blocks for Voice setup."""
    txt = str(content or "").strip()
    if not txt:
        return ""

    def _condense_fence(match: re.Match[str]) -> str:
        lang = (match.group(1) or "code").strip()
        body = match.group(2) or ""
        if len(body) <= 280:
            return match.group(0)
        line_cnt = max(1, body.count("\n") + 1)
        preview = body.strip().splitlines()[0][:80] if body.strip() else ""
        return f"[โค้ด {lang} ~{line_cnt} บรรทัด: {preview}... (ดูเต็มในแชทหลัก)]"

    trimmed = _FENCED_CODE_RE.sub(_condense_fence, txt)
    if len(trimmed) > max_msg_chars:
        trimmed = trimmed[: max_msg_chars - 3].rstrip() + "..."
    return trimmed


class UnifiedBackgroundCompactor:
    """Event-driven 20-50 Dual-Trigger background compactor with Hybrid SQLite + LRU RAM Hot Cache."""

    def __init__(
        self,
        orchestrator: Any,
        session_lock_fn: Callable[[str], Any] | None = None,
        on_compacted_fn: Callable[[str], None] | None = None,
        keep_recent: int = DEFAULT_KEEP_RECENT_MESSAGES,
        max_uncompressed: int = DEFAULT_MAX_UNCOMPRESSED_MESSAGES,
        token_trigger: int = DEFAULT_VOICE_TOKEN_TRIGGER,
        max_workers: int = 2,
    ) -> None:
        self.orchestrator = orchestrator
        self._session_lock_fn = session_lock_fn
        self._on_compacted_fn = on_compacted_fn
        self.keep_recent = max(4, int(keep_recent))
        self.max_uncompressed = max(self.keep_recent + 6, int(max_uncompressed))
        self.token_trigger = max(1500, int(token_trigger))

        self._executor = ThreadPoolExecutor(
            max_workers=max(1, int(max_workers)),
            thread_name_prefix="PrismaCompact",
        )
        self._state_lock = threading.Lock()
        self._in_flight: set[str] = set()
        self._recheck: set[str] = set()
        self._hot_cache: OrderedDict[str, dict[str, Any]] = OrderedDict()
        self._stats: dict[str, int] = {
            "scheduled": 0,
            "compacted": 0,
            "skipped": 0,
            "cache_hits": 0,
            "cache_misses": 0,
            "errors": 0,
        }
        self._closed = False

    def _lock_for(self, session_id: str) -> Any:
        if callable(self._session_lock_fn):
            return self._session_lock_fn(session_id)
        return nullcontext()

    def _effective_keep_recent(self) -> int:
        try:
            cfg_keep = int(self.orchestrator.config.limits.keep_recent_turns)
            if cfg_keep >= 10:
                return min(cfg_keep, self.max_uncompressed - 6)
        except (AttributeError, TypeError, ValueError):
            logger.debug("Using default keep_recent=%d", self.keep_recent)
        return self.keep_recent

    def _effective_token_trigger(self) -> int:
        try:
            lim = self.orchestrator.config.limits
            budget = int(getattr(lim, "max_request_tokens", 0) or 0)
            ratio = float(getattr(lim, "compact_threshold_ratio", 0.7) or 0.7)
            if budget > 0:
                # Cap shared trigger so voice/text background compaction runs well before hard limit
                return max(2500, min(self.token_trigger, int(budget * ratio)))
        except (AttributeError, TypeError, ValueError):
            logger.debug("Using default token_trigger=%d", self.token_trigger)
        return self.token_trigger

    def get_stats(self) -> dict[str, Any]:
        with self._state_lock:
            return {
                **self._stats,
                "in_flight": sorted(self._in_flight),
                "hot_cache_sessions": len(self._hot_cache),
                "keep_recent": self._effective_keep_recent(),
                "max_uncompressed": self.max_uncompressed,
                "token_trigger": self._effective_token_trigger(),
            }

    def invalidate_cache(self, session_id: str) -> None:
        sid = str(session_id or "").strip()
        if not sid:
            return
        with self._state_lock:
            self._hot_cache.pop(sid, None)

    def _cache_signature(self, raw_msgs: list[dict[str, Any]], watermark_idx: int) -> str:
        n = len(raw_msgs)
        tail = raw_msgs[-1] if n else {}
        tail_key = f"{tail.get('role', '')}:{str(tail.get('content', ''))[:64]}:{tail.get('ts', '')}"
        digest = hashlib.md5(tail_key.encode("utf-8", errors="ignore")).hexdigest()[:10]
        return f"{n}:{watermark_idx}:{digest}"

    def schedule(self, session_id: str, profile_id: str | None = None, force: bool = False) -> bool:
        """Enqueue non-blocking background compaction (Single-Flight per session, 0% idle CPU)."""
        sid = str(session_id or "").strip()
        if not sid or self._closed:
            return False
        pid = str(profile_id or getattr(self.orchestrator, "active_profile", "prisma") or "prisma").strip().lower()
        with self._state_lock:
            self._stats["scheduled"] += 1
            if sid in self._in_flight:
                self._recheck.add(sid)
                return False
            self._in_flight.add(sid)

        def _runner() -> None:
            cur_force = force
            while True:
                try:
                    did = self.compact_session_if_needed(sid, profile_id=pid, force=cur_force)
                    if did and callable(self._on_compacted_fn):
                        self._on_compacted_fn(sid)
                except Exception as exc:
                    with self._state_lock:
                        self._stats["errors"] += 1
                    logger.warning("Background compaction error for session %s: %s", sid, exc)
                with self._state_lock:
                    if sid in self._recheck and not self._closed:
                        self._recheck.discard(sid)
                        cur_force = False
                        continue
                    self._in_flight.discard(sid)
                    break

        try:
            self._executor.submit(_runner)
            return True
        except RuntimeError:
            with self._state_lock:
                self._in_flight.discard(sid)
            return False

    def compact_session_if_needed(
        self,
        session_id: str,
        profile_id: str | None = None,
        force: bool = False,
    ) -> bool:
        """Evaluate 20-50 Dual-Trigger on SQLite session and compact oldest slice into MemoryPyramid.

        CRITICAL: Releases the per-session lock during slow LLM summarization so live /voice-turn
        writes and text chat never block.
        """
        sid = str(session_id or "").strip()
        if not sid:
            return False
        pyramid = getattr(getattr(self.orchestrator, "memory", None), "pyramid", None)
        sm = getattr(self.orchestrator, "session_manager", None)
        if pyramid is None or sm is None:
            return False

        pid = str(profile_id or getattr(self.orchestrator, "active_profile", "prisma") or "prisma").strip().lower()
        keep_n = self._effective_keep_recent()
        max_uncomp = max(keep_n + 6, self.max_uncompressed)
        tok_thr = self._effective_token_trigger()

        # Phase 1: Snapshot under short session lock
        with self._lock_for(sid):
            sdata = sm.load_session(sid, activate=False) or {}
            raw_msgs = list(sdata.get("raw_messages") or sdata.get("l1_messages") or [])
            watermark_idx = int(pyramid.get_last_compacted_msg_idx(sid))
            if watermark_idx > len(raw_msgs):
                watermark_idx = 0
            uncompressed = raw_msgs[watermark_idx:]
            uncomp_count = len(uncompressed)

            if uncomp_count <= keep_n:
                with self._state_lock:
                    self._stats["skipped"] += 1
                return False

            uncomp_tokens = count_messages_tokens(uncompressed)
            hit_count = uncomp_count >= max_uncomp
            hit_tokens = uncomp_tokens >= tok_thr
            if not (force or hit_count or hit_tokens):
                with self._state_lock:
                    self._stats["skipped"] += 1
                return False

            # Pick safe split boundary leaving `keep_n` (default 20) recent messages verbatim
            split_rel = _find_safe_split_index(uncompressed, keep_n)
            if hit_tokens and split_rel <= 0 and uncomp_count > 8:
                # Emergency token-heavy slice (e.g. giant code pastes): allow tighter tail down to 8
                split_rel = _find_safe_split_index(uncompressed, min(8, keep_n))
            if split_rel <= 0:
                with self._state_lock:
                    self._stats["skipped"] += 1
                return False

            old_slice = list(uncompressed[:split_rel])
            start_msg_idx = watermark_idx + 1
            end_msg_idx = watermark_idx + len(old_slice)

        # Phase 2: Summarize & persist into SQLite MemoryPyramid OUTSIDE session lock
        sum_fn = None
        if hasattr(self.orchestrator, "get_profile_summarize_fn"):
            try:
                sum_fn = self.orchestrator.get_profile_summarize_fn(pid)
            except Exception as exc:
                logger.debug("Fallback to local summarizer for %s: %s", pid, exc)
                sum_fn = None
        if sum_fn is None:
            sum_fn = getattr(getattr(self.orchestrator, "memory", None), "summarize_fn", None)

        pyramid.compact_slice_into_pyramid(
            session_id=sid,
            profile_id=pid,
            old_messages=old_slice,
            start_msg_idx=start_msg_idx,
            end_msg_idx=end_msg_idx,
            summarize_fn=sum_fn,
        )

        # Phase 3: Re-acquire session lock to sync l1_messages (keeping any newly arrived turns intact!)
        with self._lock_for(sid):
            fresh_sdata = sm.load_session(sid, activate=False) or {}
            fresh_raw = list(fresh_sdata.get("raw_messages") or fresh_sdata.get("l1_messages") or [])
            new_l1 = list(fresh_raw[end_msg_idx:]) if end_msg_idx <= len(fresh_raw) else list(fresh_raw[-keep_n:])
            sm.save_session(
                l1_messages=new_l1,
                raw_messages=fresh_raw,
                profile_id=str(fresh_sdata.get("profile_id") or pid),
                channel=str(fresh_sdata.get("channel") or "web"),
                session_id=sid,
            )
            if hasattr(self.orchestrator, "get_active_session_id") and self.orchestrator.get_active_session_id() == sid:
                self.orchestrator.memory.l1_messages = list(new_l1)
                self.orchestrator.memory.raw_messages = list(fresh_raw)

        self.invalidate_cache(sid)
        with self._state_lock:
            self._stats["compacted"] += 1
        return True

    def build_voice_context_bundle(
        self,
        session_id: str,
        profile_id: str = "prisma",
        max_history_chars: int = DEFAULT_VOICE_MAX_CHARS,
        max_pyramid_chars: int = DEFAULT_PYRAMID_MAX_CHARS,
    ) -> dict[str, Any]:
        """Build zero-gap Voice Mode context from Hybrid RAM Hot Cache + SQLite MemoryPyramid.

        Returns:
            pyramid_block: Rendered L3 -> L2 -> L1 + Pinned Anchors from SQLite.
            history_block: ALL uncompressed messages after `watermark_idx` (20-50 msgs, Smart Trimmed).
            watermark_idx: Last compacted 1-based message index in SQLite.
            uncompressed_count: Number of verbatim messages included.
            total_messages: Total raw messages in the room.
            pyramid_counts: Active node counts {l1, l2, l3}.
        """
        sid = str(session_id or "").strip()
        pid = str(profile_id or "prisma").strip().lower()
        empty = {
            "pyramid_block": "",
            "history_block": "",
            "room_title": "",
            "watermark_idx": 0,
            "uncompressed_count": 0,
            "total_messages": 0,
            "pyramid_counts": {"l1": 0, "l2": 0, "l3": 0},
        }
        if not sid:
            return empty

        pyramid = getattr(getattr(self.orchestrator, "memory", None), "pyramid", None)
        sm = getattr(self.orchestrator, "session_manager", None)

        sdata = sm.load_session(sid, activate=False) if sm is not None else None
        room_title = ""
        raw_msgs: list[dict[str, Any]] = []
        if isinstance(sdata, dict):
            room_title = str(sdata.get("title") or "").strip()
            raw_msgs = list(sdata.get("raw_messages") or sdata.get("l1_messages") or [])
        elif hasattr(self.orchestrator, "get_active_session_id") and sid == self.orchestrator.get_active_session_id():
            mem = getattr(self.orchestrator, "memory", None)
            raw_msgs = list(getattr(mem, "raw_messages", None) or getattr(mem, "l1_messages", []) or [])

        watermark_idx = int(pyramid.get_last_compacted_msg_idx(sid)) if pyramid is not None else 0
        if watermark_idx > len(raw_msgs):
            watermark_idx = 0

        sig = self._cache_signature(raw_msgs, watermark_idx)
        with self._state_lock:
            cached = self._hot_cache.get(sid)
            if cached and cached.get("_sig") == sig:
                self._hot_cache.move_to_end(sid)
                self._stats["cache_hits"] += 1
                return dict(cached["bundle"])
            self._stats["cache_misses"] += 1

        pyramid_block = ""
        pyramid_counts = {"l1": 0, "l2": 0, "l3": 0}
        if pyramid is not None:
            pyramid_block = str(pyramid.render_prompt_memory_block(session_id=sid) or "")[:max_pyramid_chars]
            pyramid_counts = {
                "l1": len(pyramid.list_active_nodes(sid, level=1)),
                "l2": len(pyramid.list_active_nodes(sid, level=2)),
                "l3": len(pyramid.list_active_nodes(sid, level=3)),
            }

        # Zero-gap uncompressed tail: EVERY message after watermark_idx (naturally 20-50 msgs)
        uncompressed = raw_msgs[watermark_idx:]
        conv_lines: list[str] = []
        for idx_offset, m in enumerate(uncompressed, start=watermark_idx + 1):
            if not isinstance(m, dict):
                continue
            r = str(m.get("role") or "").strip().lower()
            if r not in ("user", "assistant"):
                continue
            c = m.get("content")
            if not isinstance(c, str):
                continue
            c_clean = smart_trim_voice_message(c, max_msg_chars=900)
            if not c_clean:
                continue
            who = "User" if r == "user" else f"@{pid}"
            ch_tag = " [voice]" if m.get("channel") == "voice" else ""
            conv_lines.append(f"#{idx_offset} {who}{ch_tag}: {c_clean}")

        # Emergency safety cap: keep newest messages within max_history_chars without cutting mid-message
        kept_lines: list[str] = []
        char_acc = 0
        for line in reversed(conv_lines):
            ln_len = len(line) + 1
            if kept_lines and (char_acc + ln_len) > max_history_chars:
                break
            kept_lines.append(line)
            char_acc += ln_len
        kept_lines.reverse()

        history_block = "\n".join(kept_lines)
        bundle = {
            "pyramid_block": pyramid_block,
            "history_block": history_block,
            "room_title": room_title,
            "watermark_idx": watermark_idx,
            "uncompressed_count": len(kept_lines),
            "total_messages": len(raw_msgs),
            "pyramid_counts": pyramid_counts,
        }

        with self._state_lock:
            self._hot_cache[sid] = {"_sig": sig, "bundle": dict(bundle), "ts": time.time()}
            self._hot_cache.move_to_end(sid)
            while len(self._hot_cache) > HOT_CACHE_MAX_SESSIONS:
                self._hot_cache.popitem(last=False)

        return bundle

    def shutdown(self) -> None:
        self._closed = True
        self._executor.shutdown(wait=False, cancel_futures=True)
