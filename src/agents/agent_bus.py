"""Inter-Agent Collaboration Bus: Enables strictly isolated agent profiles (separate folders, memory, chats, bot channels) to talk and coordinate on demand with full audit trail."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class AgentBus:
    """Routes structured inter-agent messages while keeping each agent's folder, memory, sessions, and bot channels 100% isolated."""

    def __init__(self, orchestrator: Any) -> None:
        self.orch = orchestrator
        self._active_depth: int = 0

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")

    def _inbox_path(self, profile_id: str) -> Path:
        safe = re.sub(r"[^a-zA-Z0-9_-]+", "_", (profile_id or "orchestrator").strip().lower()).strip("_") or "orchestrator"
        agent_dir = self.orch.memory.get_agent_dir(safe)
        return agent_dir / "inbox.jsonl"

    def _log_exchange(self, from_agent: str, target_agent: str, request_text: str, reply_text: str) -> None:
        entry = {
            "ts": self._now_iso(),
            "from": from_agent,
            "to": target_agent,
            "request": request_text[:1000],
            "reply": reply_text[:1500],
        }
        line = json.dumps(entry, ensure_ascii=False) + "\n"
        for agent_id in {from_agent, target_agent}:
            try:
                p = self._inbox_path(agent_id)
                p.parent.mkdir(parents=True, exist_ok=True)
                with p.open("a", encoding="utf-8") as fh:
                    fh.write(line)
            except Exception:
                pass

    def list_agents(self) -> str:
        """Return a clean summary of all isolated agent profiles and their bound bot channels."""
        profs = self.orch.list_profiles()
        if not profs:
            return "ยังไม่มีโปรไฟล์ AI ในระบบ"
        lines = ["รายชื่อโปรไฟล์ AI ที่แยกโฟลเดอร์และหน่วยความจำอิสระจากกัน:"]
        for p in profs:
            chans = ", ".join(p.get("bound_channels") or []) or "Web UI"
            active_tag = " [กำลังใช้งาน]" if p.get("active") else ""
            lines.append(
                f"- `@{p['name']}`{active_tag} | ช่องทาง: {chans} | ห้องแชท: {p.get('session_count', 0)} | โฟลเดอร์: `{p.get('agent_dir', '')}` | Workspace: `{p.get('workspace_dir', '')}`\n"
                f"  บทบาท: {p.get('summary', '')}"
            )
        return "\n".join(lines)

    def talk_to_agent(self, target_agent: str, message: str) -> str:
        """Send a collaboration request to another isolated agent profile and return its reply."""
        from src.agents.base_agent import BaseAgent
        from src.memory.memory_manager import MemoryManager

        from_agent = getattr(self.orch, "active_profile", "orchestrator")
        safe_target = re.sub(r"[^a-zA-Z0-9_-]+", "", (target_agent or "").strip().lower().lstrip("@"))
        if not safe_target:
            return "ERROR: กรุณาระบุชื่อโปรไฟล์ปลายทาง (target_agent)"
        if safe_target == from_agent:
            return f"ERROR: ไม่สามารถส่งข้อความหาตัวเอง (@{from_agent}) ได้"
        if self._active_depth >= 3:
            return "ERROR: ถึงขีดจำกัดความลึกของการประสานงานข้ามโปรไฟล์ (สูงสุด 3 ชั้น) เพื่อป้องกันการวนลูป"

        prof_file = self.orch.profiles_dir / f"{safe_target}.md"
        if not prof_file.exists():
            avail = [p["name"] for p in self.orch.list_profiles()]
            return f"ERROR: ไม่พบโปรไฟล์ '@{safe_target}' (โปรไฟล์ที่มีอยู่: {avail})"

        # Instantiate target agent strictly with its OWN isolated workspace_memory/agents/<target>/ folder!
        target_cfg = self.orch.get_profile_config(safe_target)
        target_sm = self.orch.get_profile_skill_manager(safe_target)
        target_llm = self.orch.get_profile_llm_client(safe_target)
        target_mem = MemoryManager(
            role=safe_target,
            config=target_cfg,
            profiles_dir=self.orch.profiles_dir,
            workspace_memory_dir=self.orch.memory_dir,
            summarize_fn=self.orch.get_profile_summarize_fn(safe_target) if hasattr(self.orch, "get_profile_summarize_fn") else self.orch._summarize_fn,
            skill_manager=target_sm,
        )
        target_agent_inst = BaseAgent(
            role=safe_target,
            config=target_cfg,
            llm_client=target_llm,
            memory_manager=target_mem,
            tool_registry=self.orch.registry,
            delegation_depth=self._active_depth + 1,
            on_event=self.orch.on_event,
        )

        self._active_depth += 1
        try:
            self.orch._emit("agent_bus", f"[@{from_agent} -> @{safe_target}] {message[:120]}")
            prompt = f"[ข้อความประสานงานจากโปรไฟล์ @{from_agent}]:\n{message.strip()}"
            reply = target_agent_inst.run(prompt)
            self._log_exchange(from_agent, safe_target, message.strip(), reply)
            self.orch._emit("agent_bus_done", f"[@{safe_target} -> @{from_agent}] ตอบกลับแล้ว ({len(reply)} ตัวอักษร)")
            return f"[คำตอบจาก @{safe_target}]:\n{reply}"
        finally:
            self._active_depth = max(0, self._active_depth - 1)
