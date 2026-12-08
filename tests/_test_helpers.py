"""End-to-end verification tests covering Phases 1–4, Deterministic Loop, Skills, and Sessions."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from pathlib import Path
from typing import Any

from rich.console import Console

from src.agents.orchestrator import Orchestrator, parse_qa_verdict
from src.config_loader import load_config
from src.indexer.repo_mapper import generate_repo_map
from src.llm_client import LLMResponse, ToolCall
from src.main import handle_slash_command, render_diff_panel, render_token_status_bar
from src.memory.compressor import truncate_tool_output
from src.memory.memory_manager import MemoryManager
from src.memory.session_manager import SessionManager
from src.skills.skill_manager import SkillManager
from src.tools.fs_tools import FileSystemTools
from src.tools.shell_tools import ShellTools
from src.tools.todo_tools import TodoEngine

PROJECT_ROOT = Path(__file__).resolve().parent.parent



class FakeLLMClient:
    """Deterministic scripted LLM client for offline verification."""

    def __init__(self, script: list[LLMResponse]) -> None:
        self.script = list(script)
        self.calls: list[dict[str, Any]] = []
        self.summary_calls: int = 0

    def chat(
        self,
        model: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.1,
    ) -> LLMResponse:
        self.calls.append({"model": model, "messages": messages, "tools": tools})
        if not self.script:
            return LLMResponse(content="Done.")
        return self.script.pop(0)

    def summarize(self, model: str, prompt: str) -> str:
        self.summary_calls += 1
        return (
            "## Compressed Context Summary\n"
            "- **Files Inspected:** src/sample.py [L1-L20]\n"
            "- **Changes Made:** Compacted earlier exploration turns.\n"
            "- **Key Decisions:** Keep surgical patches only.\n"
            "- **Current Blockers / Errors:** None"
        )


class _V17SimpleFakeLLM:
    def __init__(self, responses):
        self._responses = list(responses)

    def chat(self, model, messages, tools=None, temperature=0.1):
        return self._responses.pop(0) if self._responses else LLMResponse(content="ok")

    def summarize(self, model, prompt):
        return "summary"


def _read_web_bundle(root: Path | None = None) -> str:
    root = root or Path(__file__).resolve().parent.parent
    """Return index.html + all partials + all runtime JS/CSS modules concatenated."""
    s = root / "src" / "web" / "static"
    parts: list[str] = []
    idx = s / "index.html"
    if idx.exists():
        parts.append(idx.read_text(encoding="utf-8"))
    for p in sorted((s / "partials").rglob("*.html")):
        parts.append(p.read_text(encoding="utf-8"))
    for p in sorted((s / "js").rglob("*.js")):
        parts.append(p.read_text(encoding="utf-8"))
    for p in sorted((s / "css").rglob("*.css")):
        parts.append(p.read_text(encoding="utf-8"))
    return "\n".join(parts)


def _read_theme_css(root: Path | None = None) -> str:
    root = root or Path(__file__).resolve().parent.parent
    s = root / "src" / "web" / "static" / "css"
    parts = [p.read_text(encoding="utf-8") for p in sorted(s.rglob("*.css"))]
    return "\n".join(parts)


def _read_server_bundle(root: Path | None = None) -> str:
    root = root or Path(__file__).resolve().parent.parent
    """Return all src/web/*.py, src/web/routes/*.py, and src/web/openapi/*.py sources."""
    w = root / "src" / "web"
    parts = [p.read_text(encoding="utf-8") for p in sorted(w.rglob("*.py"))]
    return "\n".join(parts)


def _read_py_bundle(rel_path: str, root: Path | None = None) -> str:
    """Read a Python module along with any extracted *_parts/ or bridge/ mixin files."""
    root = root or Path(__file__).resolve().parent.parent
    target = root / rel_path
    parts: list[str] = []
    if target.exists():
        parts.append(target.read_text(encoding="utf-8"))
    stem_map = {
        "bot_bridge": target.parent / "bridge",
        "orchestrator": target.parent / "orchestrator_parts",
        "base_agent": target.parent / "base_agent_parts",
        "registry": target.parent / "registry_parts",
        "memory_pyramid": target.parent / "pyramid_parts",
        "tunnel_manager": target.parent / "tunnel_parts",
        "session_manager": target.parent / "session_parts",
        "memory_manager": target.parent / "manager_parts",
        "cron_manager": target.parent / "cron_parts",
        "cloud_updater": target.parent / "cloud_updater_parts",
        "context": target.parent / "context_parts",
    }
    sub = stem_map.get(target.stem)
    if sub and sub.exists():
        for p in sorted(sub.rglob("*.py")):
            parts.append(p.read_text(encoding="utf-8"))
    return "\n".join(parts)
