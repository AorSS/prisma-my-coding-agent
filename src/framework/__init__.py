"""Prisma Reusable Application Framework & Control Plane Runtime."""

from __future__ import annotations

from typing import Any

from src.framework.container import ServiceContainer
from src.framework.event_bus import EventBus
from src.framework.lifecycle import LifecycleManager, ServiceSpec
from src.framework.module_registry import ModuleRegistry, ModuleSpec


class PrismaFramework:
    """Unified Control Plane combining DI ServiceContainer, EventBus, LifecycleManager & ModuleRegistry."""

    def __init__(self, app_name: str = "prisma", version: str = "v1.0.0-alpha") -> None:
        self.app_name = app_name
        self.version = version
        self.container = ServiceContainer()
        self.events = EventBus()
        self.lifecycle = LifecycleManager()
        self.modules = ModuleRegistry()

    def register_builtin_modules(self) -> None:
        defaults = [
            ModuleSpec("agents", "core", self.version, "Native ReAct multi-agent orchestrator & isolated profiles", True, ["react_loop", "self_evolution", "todo_dag"]),
            ModuleSpec("memory", "core", self.version, "L0-L4 Memory Pyramid, Knowledge Graph & SQLite Sessions", True, ["pyramid", "auto_recall", "anchors"]),
            ModuleSpec("channels", "integrations", self.version, "Telegram, LINE, Facebook & Custom Webhook Bridge", True, ["polling", "webhooks", "slash_commands"]),
            ModuleSpec("tunnel", "network", self.version, "Cloudflare/ngrok Managed Tunnel & Reverse Proxy Hub", True, ["reverse_proxy", "watchdog"]),
            ModuleSpec("voice_stage", "experience", self.version, "Gemini Live PCM Voice, 3D Workspace Map & 3D Studio", True, ["live_voice", "3d_studio", "present_board"]),
            ModuleSpec("scheduler", "automation", self.version, "Per-profile AI Cron Jobs & Background Automation", True, ["cron", "autostart"]),
            ModuleSpec("i18n", "global", self.version, "10-Language Native Localization & Automatic RTL", True, ["10_locales", "rtl", "live_dom"]),
            ModuleSpec("ops_sre", "enterprise", self.version, "Health Probes, Backups, DLQ, PII Scrub, RBAC & Cloud Updater", True, ["healthz", "backups", "cloud_update"]),
        ]
        for spec in defaults:
            self.modules.register_module(spec)

    def snapshot(self) -> dict[str, Any]:
        return {
            "ok": True,
            "app": self.app_name,
            "version": self.version,
            "services": self.container.list_services(),
            "lifecycle": self.lifecycle.health_report(),
            "modules": self.modules.list_modules(),
            "recent_events_count": len(self.events.recent_events(50)),
        }


__all__ = [
    "PrismaFramework",
    "ServiceContainer",
    "EventBus",
    "LifecycleManager",
    "ServiceSpec",
    "ModuleRegistry",
    "ModuleSpec",
]
