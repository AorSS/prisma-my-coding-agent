"""Load editable Markdown prompt templates from prompts/*.md with safe fallbacks."""

from __future__ import annotations

from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
PROMPTS_DIR = PROJECT_ROOT / "prompts"


def load_prompt(filename: str, fallback: str = "", **variables: Any) -> str:
    """Load a prompt template from prompts/<filename>, substituting {{KEY}} placeholders."""
    text = ""
    target = PROMPTS_DIR / filename
    if target.is_file():
        try:
            text = target.read_text(encoding="utf-8", errors="replace").strip()
        except OSError:
            text = ""
    if not text:
        text = fallback
    if variables and text:
        for key, val in variables.items():
            text = text.replace("{{" + str(key) + "}}", str(val))
    return text
