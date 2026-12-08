"""Unified Secrets & Environment Variable Manager for Prisma.

Supports loading `.env` files (zero external dependency) and resolving `${ENV_VAR}`
placeholders inside configuration dicts so secrets never have to be stored in plaintext YAML.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

_ENV_REF_RE = re.compile(r"\$\{([A-Z0-9_]+)(?::-(.*?))?\}")


def load_dotenv(env_path: Path) -> dict[str, str]:
    """Load key=value pairs from a `.env` file into `os.environ` (without overwriting existing env vars)."""
    loaded: dict[str, str] = {}
    if not env_path.exists() or not env_path.is_file():
        return loaded
    for raw_line in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val
            loaded[key] = val
    return loaded


def resolve_env_placeholders(value: Any) -> Any:
    """Recursively expand `${VAR}` or `${VAR:-default}` references inside strings/dicts/lists."""
    if isinstance(value, str):
        def _sub(match: re.Match[str]) -> str:
            var_name = match.group(1)
            default_val = match.group(2) if match.group(2) is not None else ""
            return os.environ.get(var_name, default_val)
        return _ENV_REF_RE.sub(_sub, value)
    if isinstance(value, dict):
        return {k: resolve_env_placeholders(v) for k, v in value.items()}
    if isinstance(value, list):
        return [resolve_env_placeholders(v) for v in value]
    return value
