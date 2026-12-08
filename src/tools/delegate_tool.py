"""Delegation tool for Orchestrator to invoke isolated Sub-Agents."""

from __future__ import annotations

from typing import Callable

DELEGATABLE_ROLES = {"architect", "coder", "qa_reviewer"}


class DelegateTool:
    """Spawns a fresh Sub-Agent with isolated L1 memory and depth guard."""

    def __init__(
        self,
        spawn_subagent_fn: Callable[[str, str, int], str],
        max_delegation_depth: int = 1,
        on_delegate: Callable[[str, str], None] | None = None,
    ) -> None:
        self.spawn_subagent_fn = spawn_subagent_fn
        self.max_delegation_depth = max_delegation_depth
        self.on_delegate = on_delegate

    def delegate_task(
        self,
        agent_role: str,
        instruction: str,
        current_depth: int = 0,
    ) -> str:
        """Delegate a focused task to architect, coder, or qa_reviewer."""
        role = agent_role.strip().lower()
        if role not in DELEGATABLE_ROLES:
            return (
                f"ERROR: Invalid agent_role '{agent_role}'. "
                f"Allowed sub-agents: {sorted(DELEGATABLE_ROLES)}."
            )
        if current_depth >= self.max_delegation_depth:
            return (
                f"ERROR: Delegation depth limit ({self.max_delegation_depth}) exceeded. "
                "Sub-agents are forbidden from delegating to other sub-agents."
            )
        if not instruction or not instruction.strip():
            return "ERROR: instruction must not be empty."

        if self.on_delegate is not None:
            self.on_delegate(role, instruction)

        try:
            result = self.spawn_subagent_fn(role, instruction, current_depth + 1)
            return result
        except Exception as exc:
            return f"ERROR: Sub-agent '{role}' failed: {exc}"
