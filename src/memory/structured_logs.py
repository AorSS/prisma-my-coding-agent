"""Layer 6: Multi-Layered Structured Logs (Audit, Execution, Verification) & Error Digest Filter."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ANSI_ESCAPE_RE = re.compile(r"\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])")
ERROR_MARKER_RE = re.compile(
    r"(AssertionError|SyntaxError|TypeError|ValueError|ImportError|ModuleNotFoundError|"
    r"NameError|KeyError|AttributeError|RuntimeError|FileNotFoundError|"
    r"FAILED\b|FAIL:|ERROR:|error\[E\d+\]|error TS\d+|fatal:|Exception:|Traceback \(most recent call last\))",
    flags=re.IGNORECASE,
)


def digest_error_output(raw_output: str, context_lines: int = 5, max_chars: int = 2400) -> str:
    """Layer 6 Error Digest Filter: strip boilerplate/ANSI and extract root error + 5 lines surrounding context."""
    if not raw_output or not raw_output.strip():
        return "(Empty verification output)"
    clean = ANSI_ESCAPE_RE.sub("", raw_output)
    lines = clean.splitlines()
    if len(lines) <= (context_lines * 2 + 4):
        return clean.strip()[:max_chars]

    hit_indices = [i for i, ln in enumerate(lines) if ERROR_MARKER_RE.search(ln)]
    if not hit_indices:
        # Fallback: return the tail of the output where failures usually appear
        tail = lines[-(context_lines * 2 + 4):]
        return "\n".join(tail).strip()[:max_chars]

    # Focus on the most relevant failure windows (first + last error anchor)
    anchors = [hit_indices[0]]
    if hit_indices[-1] - hit_indices[0] > context_lines * 2:
        anchors.append(hit_indices[-1])

    selected_ranges: list[tuple[int, int]] = []
    for anchor in anchors:
        lo = max(0, anchor - context_lines)
        hi = min(len(lines) - 1, anchor + context_lines)
        if selected_ranges and lo <= selected_ranges[-1][1] + 1:
            selected_ranges[-1] = (selected_ranges[-1][0], max(selected_ranges[-1][1], hi))
        else:
            selected_ranges.append((lo, hi))

    chunks: list[str] = ["[Error Digest — Root Error + ±5 Lines Context]"]
    for lo, hi in selected_ranges:
        for idx in range(lo, hi + 1):
            chunks.append(f"L{idx + 1}: {lines[idx]}")
        chunks.append("...")
    digest = "\n".join(chunks).rstrip(". \n")
    return digest[:max_chars]


class StructuredLogManager:
    """Manages Layer 6 persistent logs in workspace_memory/logs/: audit.jsonl, execution.log, verification.log."""

    def __init__(self, workspace_memory_dir: str | Path) -> None:
        self.logs_dir = Path(workspace_memory_dir).resolve() / "logs"
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        self.audit_path = self.logs_dir / "audit.jsonl"
        self.execution_path = self.logs_dir / "execution.log"
        self.verification_path = self.logs_dir / "verification.log"

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")

    def log_audit(self, event_type: str, actor: str, summary: str, meta: dict[str, Any] | None = None) -> None:
        record = {
            "ts": self._now_iso(),
            "type": event_type,
            "actor": actor,
            "summary": summary[:300],
            "meta": meta or {},
        }
        with self.audit_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    def log_execution(self, command: str, output: str) -> None:
        block = f"\n=== [{self._now_iso()}] CMD: {command} ===\n{output.strip()}\n"
        with self.execution_path.open("a", encoding="utf-8") as f:
            f.write(block)

    def log_verification(self, task_id: str, passed: bool, raw_output: str) -> str:
        digest = digest_error_output(raw_output) if not passed else raw_output.strip()[:600]
        verdict = "PASS" if passed else "FAIL"
        block = (
            f"\n=== [{self._now_iso()}] TASK {task_id} | VERDICT: {verdict} ===\n"
            f"{digest}\n"
        )
        with self.verification_path.open("a", encoding="utf-8") as f:
            f.write(block)
        self.log_audit("verification", "loop3", f"Task {task_id}: {verdict}", {"task_id": task_id, "passed": passed})
        return digest

    def read_recent_audit(self, limit: int = 40) -> list[dict[str, Any]]:
        if not self.audit_path.exists():
            return []
        lines = self.audit_path.read_text(encoding="utf-8", errors="replace").splitlines()
        out: list[dict[str, Any]] = []
        for ln in lines[-max(1, min(limit, 100)):]:
            try:
                out.append(json.loads(ln))
            except json.JSONDecodeError:
                continue
        return out

    def read_recent_verification(self, max_chars: int = 4000) -> str:
        if not self.verification_path.exists():
            return "(ยังไม่มี Verification Log)"
        txt = self.verification_path.read_text(encoding="utf-8", errors="replace")
        return txt[-max_chars:]

    def read_recent_execution(self, max_chars: int = 8000) -> str:
        if not self.execution_path.exists():
            return "(ยังไม่มี Execution Log)"
        txt = self.execution_path.read_text(encoding="utf-8", errors="replace")
        return txt[-max_chars:]
