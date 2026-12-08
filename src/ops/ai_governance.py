"""AI Governance & Privacy: Cost/Token Budget Guardrails, PII/Secret Scrubber & PDPA/GDPR Export/Purge."""

from __future__ import annotations

import json
import re
import shutil
import threading
import zipfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_PII_PATTERNS: list[tuple[str, re.Pattern[str], str]] = [
    ("openai_key", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"), "[REDACTED_API_KEY]"),
    ("google_key", re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b"), "[REDACTED_API_KEY]"),
    ("aws_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "[REDACTED_AWS_KEY]"),
    ("credit_card", re.compile(r"\b(?:\d{4}[-\s]?){3}\d{4}\b"), "[REDACTED_CARD]"),
    ("thai_national_id", re.compile(r"\b\d-\d{4}-\d{5}-\d{2}-\d\b"), "[REDACTED_THAI_ID]"),
]


def scrub_pii_and_secrets(text: str) -> tuple[str, dict[str, int]]:
    """Redact common API keys, credit cards, and Thai National IDs before external LLM dispatch."""
    cleaned = text or ""
    counts: dict[str, int] = {}
    for label, pattern, replacement in _PII_PATTERNS:
        cleaned, n = pattern.subn(replacement, cleaned)
        if n > 0:
            counts[label] = n
    return cleaned, counts


class BudgetGuardrail:
    """Enforces daily token and USD spend limits per profile/tenant."""

    def __init__(self, daily_token_limit: int = 2_000_000, daily_usd_limit: float = 10.0) -> None:
        self.daily_token_limit = max(1000, int(daily_token_limit))
        self.daily_usd_limit = max(0.01, float(daily_usd_limit))
        self._lock = threading.Lock()
        self._tokens: dict[tuple[str, str], int] = defaultdict(int)
        self._usd: dict[tuple[str, str], float] = defaultdict(float)

    @staticmethod
    def _today() -> str:
        return datetime.now(timezone.utc).strftime("%Y-%m-%d")

    def record_usage(self, scope_id: str, tokens: int, usd_cost: float = 0.0) -> dict[str, Any]:
        day = self._today()
        with self._lock:
            self._tokens[(day, scope_id)] += max(0, int(tokens))
            self._usd[(day, scope_id)] += max(0.0, float(usd_cost))
        return self.check_budget(scope_id)

    def check_budget(self, scope_id: str) -> dict[str, Any]:
        day = self._today()
        with self._lock:
            used_tok = self._tokens[(day, scope_id)]
            used_usd = round(self._usd[(day, scope_id)], 6)
        tok_pct = round((used_tok / self.daily_token_limit) * 100.0, 2)
        usd_pct = round((used_usd / self.daily_usd_limit) * 100.0, 2)
        max_pct = max(tok_pct, usd_pct)
        status = "exceeded" if max_pct >= 100.0 else ("warning" if max_pct >= 80.0 else "ok")
        return {
            "scope_id": scope_id,
            "date": day,
            "status": status,
            "allowed": status != "exceeded",
            "tokens_used": used_tok,
            "daily_token_limit": self.daily_token_limit,
            "usd_used": used_usd,
            "daily_usd_limit": self.daily_usd_limit,
            "utilization_pct": max_pct,
        }


class PrivacyComplianceManager:
    """PDPA / GDPR data portability (Export) and Right to Erasure (Hard Purge) per profile."""

    def __init__(self, workspace_root: Path) -> None:
        self.workspace_root = workspace_root.resolve()

    def export_profile_data(self, profile_id: str, output_zip: Path) -> dict[str, Any]:
        safe_pid = "".join(c for c in profile_id if c.isalnum() or c in ("-", "_"))
        agent_dir = self.workspace_root / "workspace_memory" / "agents" / safe_pid
        output_zip.parent.mkdir(parents=True, exist_ok=True)
        exported: list[str] = []
        with zipfile.ZipFile(output_zip, "w", zipfile.ZIP_DEFLATED) as zf:
            if agent_dir.exists():
                for fp in sorted(agent_dir.rglob("*")):
                    if fp.is_file():
                        rel = fp.relative_to(agent_dir).as_posix()
                        zf.write(fp, rel)
                        exported.append(rel)
            zf.writestr(
                "EXPORT_METADATA.json",
                json.dumps({"profile_id": safe_pid, "exported_at": datetime.now(timezone.utc).isoformat(), "files": exported}, indent=2),
            )
        return {"ok": True, "profile_id": safe_pid, "zip_path": str(output_zip), "file_count": len(exported)}

    def purge_profile_data(self, profile_id: str) -> dict[str, Any]:
        safe_pid = "".join(c for c in profile_id if c.isalnum() or c in ("-", "_"))
        if not safe_pid or safe_pid == "prisma":
            return {"ok": False, "error": "Cannot hard-purge default core profile"}
        agent_dir = self.workspace_root / "workspace_memory" / "agents" / safe_pid
        removed_dir = False
        if agent_dir.exists():
            shutil.rmtree(agent_dir, ignore_errors=True)
            removed_dir = True
        return {"ok": True, "profile_id": safe_pid, "purged_directory": removed_dir}
