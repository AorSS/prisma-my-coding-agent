"""Lightweight server-side HTML partial template engine for Prisma Web UI.

Resolves `<!-- @include partials/<name>.html -->` directives safely within `static_dir`
using `safe_resolve_path` to prevent path traversal attacks.
"""

from __future__ import annotations

import re
from pathlib import Path

from src.web.security import safe_resolve_path

_INCLUDE_RE = re.compile(r"<!--\s*@include\s+([^\s]+?)\s*-->")


def render_html_template(template_path: Path, base_dir: Path | None = None, *, _depth: int = 0) -> str:
    """Render an HTML file by recursively inlining `<!-- @include ... -->` partials."""
    if _depth > 8:
        raise ValueError("Template include depth exceeded (possible circular @include)")

    root = (base_dir or template_path.parent).resolve()
    raw = template_path.read_text(encoding="utf-8")

    def _replace(match: re.Match[str]) -> str:
        rel = match.group(1).strip()
        target = safe_resolve_path(root, rel)
        if not target.exists() or not target.is_file():
            raise FileNotFoundError(f"Missing HTML partial: {rel}")
        return render_html_template(target, base_dir=root, _depth=_depth + 1)

    return _INCLUDE_RE.sub(_replace, raw)
