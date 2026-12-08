"""Agent tools for listing and loading transparent Markdown skills."""

from __future__ import annotations

from typing import Callable

from src.skills.skill_manager import SkillManager


class SkillTools:
    """Exposes list_skills and load_skill tools to Agents (strictly profile-isolated per thread)."""

    def __init__(
        self,
        skill_manager: SkillManager,
        get_profile_skill_manager_fn: Callable[[str | None], SkillManager] | None = None,
    ) -> None:
        self.manager = skill_manager
        self._get_profile_skill_manager_fn = get_profile_skill_manager_fn

    def _resolve_manager(self) -> SkillManager:
        if callable(self._get_profile_skill_manager_fn):
            try:
                from src.tools.memory_tools import get_memory_tool_context

                _, prof = get_memory_tool_context()
                if prof and prof not in ("orchestrator", "coder", "qa", "planner", "architect", "debugger"):
                    return self._get_profile_skill_manager_fn(prof)
                if prof:
                    return self._get_profile_skill_manager_fn(prof)
            except Exception:
                pass
        return self.manager

    def list_skills(self) -> str:
        """Return a formatted list of all enabled skills."""
        mgr = self._resolve_manager()
        skills = mgr.discover(include_disabled=False)
        if not skills:
            return "No enabled skills found in skills/."
        lines = ["Available enabled skills:"]
        for sk in skills:
            roles = ", ".join(sk.allowed_roles)
            lines.append(f"- {sk.name}: {sk.description} (roles: {roles})")
        return "\n".join(lines)

    def load_skill(self, skill_name: str) -> str:
        """Load the full instructions of a skill by name."""
        return self._resolve_manager().load_skill(skill_name)
