"""Self-management tools facade composing domain-specific admin mixins."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from src.tools.self_manage.all_settings import AllSettingsAdminMixin
from src.tools.self_manage.channels_and_mcp import ChannelsAndMcpAdminMixin
from src.tools.self_manage.config_memory_logs import ConfigMemoryLogsAdminMixin
from src.tools.self_manage.sessions_admin import SessionsAdminMixin
from src.tools.self_manage.skills_and_profiles import SkillsAndProfilesAdminMixin
from src.tools.self_manage.tunnel_and_autostart import TunnelAndAutostartAdminMixin


class SelfManageTools(
    SkillsAndProfilesAdminMixin,
    SessionsAdminMixin,
    ChannelsAndMcpAdminMixin,
    TunnelAndAutostartAdminMixin,
    ConfigMemoryLogsAdminMixin,
    AllSettingsAdminMixin,
):
    """Allows Prisma profiles to manage skills, profiles, sessions, channels, tunnels, config, and memory."""

    def __init__(self, orchestrator: Any, config_path: str | Path | None = None) -> None:
        self.orch = orchestrator
        self.config_path = Path(config_path).resolve() if config_path else None

