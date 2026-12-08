"""Shell execution tool with safety confirmation gate, whitelist, self-kill guard, and Level 1 truncation."""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path
from typing import Callable

from src.memory.compressor import truncate_tool_output


def is_self_kill_command(command: str) -> bool:
    """Detect shell commands that would kill the running Prisma server/process without safe restart."""
    cmd = (command or "").strip()
    if not cmd:
        return False
    low = cmd.lower()
    own_pid = str(os.getpid())
    patterns = (
        r"\bpkill\b[^\n]*(?:run\.py|server\.py|prisma|my-coding-agent|python)",
        r"\bkillall\b[^\n]*(?:python|prisma)",
        r"\btaskkill\b[^\n]*(?:python|prisma)",
        r"\bstop-process\b[^\n]*(?:python|prisma)",
        rf"\bkill\b(?:\s+-\w+)*\s+{re.escape(own_pid)}\b",
        r"run\.py\s+--restart-server\b",
    )
    return any(re.search(pat, low) for pat in patterns)



def is_protected_db_command(command: str) -> bool:
    """Block shell commands that delete, truncate, drop, or destroy Prisma SQLite databases or workspace_memory."""
    cmd = (command or "").strip()
    if not cmd:
        return False
    low = cmd.lower()
    db_target = r"(?:prisma\.db|workspace_memory(?:/|\b)|\.sqlite3?\b|\.db(?:-wal|-shm)?\b)"
    destructive_op = r"(?:\brm\b|\bunlink\b|\bshred\b|\btruncate\b|\bmv\b|\bdel\b|\berase\b|\bremove-item\b|\bdrop\s+table\b|\bdelete\s+from\b|os\.remove|os\.unlink|shutil\.rmtree|\.unlink\()"
    if re.search(destructive_op, low) and re.search(db_target, low):
        return True
    if re.search(r">\s*[^\s]*(?:prisma\.db|\.sqlite3?|\.db)\b", low):
        return True
    return False


class ShellTools:
    """Runs shell commands safely inside workspace_root with user confirmation."""

    def __init__(
        self,
        workspace_root: str | Path,
        read_only_whitelist: list[str],
        max_output_lines: int = 100,
        confirm_fn: Callable[[str], bool] | None = None,
        on_output: Callable[[str, str], None] | None = None,
    ) -> None:
        self.workspace_root = Path(workspace_root).resolve()
        self.read_only_whitelist = [w.strip() for w in read_only_whitelist if w.strip()]
        self.max_output_lines = max_output_lines
        self.confirm_fn = confirm_fn
        self.on_output = on_output

    def is_whitelisted(self, command: str) -> bool:
        """Check if command starts with a safe read-only prefix and has no shell chaining."""
        cmd = command.strip()
        dangerous_tokens = ("&&", "||", ";", "|", ">", "<", "`", "$(")
        if any(tok in cmd for tok in dangerous_tokens):
            return False
        return any(
            cmd == prefix or cmd.startswith(prefix + " ")
            for prefix in self.read_only_whitelist
        )

    def _default_confirm(self, command: str) -> bool:
        try:
            answer = input(f"\n[Shell Gate] Command: {command}\nAllow running command? [y/N]: ")
            return answer.strip().lower() in ("y", "yes")
        except EOFError:
            return False

    def run_shell(self, command: str, timeout: int = 30) -> str:
        """Execute a shell command after self-kill guard, whitelist/user confirmation, and truncate output."""
        if not command or not command.strip():
            return "ERROR: command must not be empty."

        if is_protected_db_command(command):
            return (
                "BLOCKED (Database Protection): ห้ามลบ ทำลาย หรือล้างไฟล์ฐานข้อมูลระบบ "
                "(prisma.db / *.db / workspace_memory) ด้วยคำสั่ง Shell เพื่อป้องกันข้อมูลห้องแชทและความจำเสียหาย!"
            )

        if is_self_kill_command(command):
            return (
                "BLOCKED (Self-Kill Protection): ห้ามใช้ run_shell รันคำสั่งปิด/ฆ่าโปรเซส Prisma เอง "
                "(เช่น pkill/killall/taskkill run.py) เพราะจะทำให้เซิร์ฟเวอร์ดับและไม่เปิดกลับขึ้นมาใหม่! "
                "ให้ใช้เครื่องมือ manage_autostart(action='restart_server') หรือ manage_channel(action='restart_polling') แทน"
            )

        if not self.is_whitelisted(command):
            checker = self.confirm_fn or self._default_confirm
            if not checker(command):
                return f"DENIED: User declined execution of shell command: {command}"

        try:
            completed = subprocess.run(
                command,
                shell=True,
                cwd=str(self.workspace_root),
                capture_output=True,
                text=True,
                timeout=max(1, int(timeout)),
            )
            combined_parts: list[str] = [f"Exit Code: {completed.returncode}"]
            if completed.stdout.strip():
                combined_parts.append(f"--- STDOUT ---\n{completed.stdout.rstrip()}")
            if completed.stderr.strip():
                combined_parts.append(f"--- STDERR ---\n{completed.stderr.rstrip()}")
            raw_output = "\n".join(combined_parts)
            if self.on_output is not None:
                self.on_output(command, raw_output)
            return truncate_tool_output(raw_output, max_lines=self.max_output_lines)
        except subprocess.TimeoutExpired:
            return f"ERROR: Command timed out after {timeout}s: {command}"
        except Exception as exc:
            return f"ERROR: Failed to run shell command: {exc}"
