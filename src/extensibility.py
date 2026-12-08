"""Extensibility & Future-Proofing Layer: Feature Flags, Lifecycle Hooks, Plugins & Migrations."""

from __future__ import annotations

import importlib.util
import os
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from src.logging_config import get_logger

logger = get_logger("extensibility")


@dataclass
class FeatureFlags:
    """Runtime feature toggles overridable via PRISMA_FF_<NAME>=0/1 env vars."""

    rate_limiting: bool = True
    cloud_auto_update: bool = True
    voice_mode: bool = True
    stage_3d: bool = True
    plugin_autoload: bool = True
    react_spa_serving: bool = True
    overrides: dict[str, bool] = field(default_factory=dict)

    def is_enabled(self, flag_name: str, default: bool = True) -> bool:
        env_key = f"PRISMA_FF_{flag_name.upper()}"
        if env_key in os.environ:
            return os.environ[env_key].strip().lower() in ("1", "true", "yes", "on")
        if flag_name in self.overrides:
            return bool(self.overrides[flag_name])
        return bool(getattr(self, flag_name, default))

    def to_dict(self) -> dict[str, bool]:
        keys = ("rate_limiting", "cloud_auto_update", "voice_mode", "stage_3d", "plugin_autoload", "react_spa_serving")
        out = {k: self.is_enabled(k) for k in keys}
        for k in self.overrides:
            out[k] = self.is_enabled(k)
        return out


class HookRegistry:
    """Pub/sub lifecycle hook bus so future plugins extend behavior without modifying core files."""

    def __init__(self) -> None:
        self._hooks: dict[str, list[Callable[..., Any]]] = defaultdict(list)

    def register(self, event: str, callback: Callable[..., Any]) -> None:
        self._hooks[event].append(callback)

    def emit(self, event: str, *args: Any, **kwargs: Any) -> list[Any]:
        results = []
        for cb in self._hooks.get(event, []):
            try:
                results.append(cb(*args, **kwargs))
            except Exception as exc:
                logger.warning("Hook '%s' callback failed: %s", event, exc)
        return results

    def list_events(self) -> dict[str, int]:
        return {k: len(v) for k, v in self._hooks.items()}


class PluginManager:
    """Discovers and loads optional drop-in Python plugins from `<root>/plugins/*.py`."""

    def __init__(self, plugins_dir: Path) -> None:
        self.plugins_dir = plugins_dir
        self.loaded_plugins: list[str] = []

    def discover_and_load(self, hooks: HookRegistry, router: Any = None) -> list[str]:
        if not self.plugins_dir.exists():
            return []
        for py_file in sorted(self.plugins_dir.glob("*.py")):
            if py_file.name.startswith("_"):
                continue
            mod_name = f"prisma_plugin_{py_file.stem}"
            try:
                spec = importlib.util.spec_from_file_location(mod_name, py_file)
                if spec and spec.loader:
                    mod = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(mod)
                    if hasattr(mod, "register"):
                        mod.register(hooks=hooks, router=router)
                    self.loaded_plugins.append(py_file.stem)
                    logger.info("Loaded plugin: %s", py_file.stem)
            except Exception as exc:
                logger.warning("Failed loading plugin %s: %s", py_file.name, exc)
        return list(self.loaded_plugins)


class MigrationRunner:
    """Versioned migration registry for safe forward-compatible upgrades."""

    def __init__(self) -> None:
        self._migrations: list[tuple[int, str, Callable[[], None]]] = []
        self.applied_versions: list[int] = []

    def register(self, version: int, name: str, fn: Callable[[], None]) -> None:
        self._migrations.append((version, name, fn))
        self._migrations.sort(key=lambda x: x[0])

    def run_pending(self, current_version: int = 0) -> list[int]:
        ran: list[int] = []
        for ver, name, fn in self._migrations:
            if ver > current_version:
                fn()
                self.applied_versions.append(ver)
                ran.append(ver)
                logger.info("Applied migration v%s: %s", ver, name)
        return ran
