"""Multi-Layered Memory Manager with Per-Profile Isolated Memory & Auto-Loaded Lessons Learned."""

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


from src.memory.manager_parts.system_prompt import MemoryManagerMixin01
from src.memory.manager_parts.auto_recall_and_budget import MemoryManagerMixin02
from src.memory.manager_parts.llm_message_builder import MemoryManagerMixin03


class MemoryManager(MemoryManagerMixin01, MemoryManagerMixin02, MemoryManagerMixin03):
    """Assembles transparent file-based memory layers (L4 Profile + Per-Profile Memory + Lessons + L3/L2/L1)."""

    def __init__(
        self,
        role: str,
        config: AppConfig,
        profiles_dir: str | Path,
        workspace_memory_dir: str | Path,
        summarize_fn: Callable[[str], str] | None = None,
        skill_manager: SkillManager | None = None,
    ) -> None:
        self.role = role
        self.config = config
        self.profiles_dir = Path(profiles_dir)
        self.memory_dir = Path(workspace_memory_dir)
        self.blackboard_dir = self.memory_dir / "blackboard"
        self.profile_memory_dir = self.memory_dir / "profiles"
        self.agents_dir = self.memory_dir / "agents"
        self.summarize_fn = summarize_fn
        self.skill_manager = skill_manager

        self.memory_dir.mkdir(parents=True, exist_ok=True)
        self.blackboard_dir.mkdir(parents=True, exist_ok=True)
        self.profile_memory_dir.mkdir(parents=True, exist_ok=True)
        self.agents_dir.mkdir(parents=True, exist_ok=True)

        # L1 Working Memory (isolated per Agent/Profile session)
        self.pyramid = MemoryPyramidManager(self.memory_dir / "prisma_sessions.db")
        self.l1_messages: list[dict[str, Any]] = []
        self.raw_messages: list[dict[str, Any]] = []  # 100% intact uncompressed UI history
        self.active_session_meta: dict[str, Any] = {}
        self.lean_mode: bool = True  # Lazy-load heavy L3/L2 files in chat mode to save 40-60% tokens
        self.loaded_skills: list[str] = []
        self.compression_stats: dict[str, Any] = {
            'total_compressions': 0,
            'last_saved_tokens': 0,
            'last_reason': '',
        }

