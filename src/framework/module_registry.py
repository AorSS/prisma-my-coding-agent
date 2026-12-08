"""Pluggable Domain Module & App Registry for the Prisma Control Plane."""

from __future__ import annotations

import threading
from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class ModuleSpec:
    name: str
    category: str
    version: str = "1.0.0"
    description: str = ""
    enabled: bool = True
    capabilities: list[str] = field(default_factory=list)


class ModuleRegistry:
    """Tracks pluggable domain modules (Agents, Channels, Memory, Voice, 3D Stage, Custom Apps)."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._modules: dict[str, ModuleSpec] = {}

    def register_module(self, spec: ModuleSpec) -> ModuleSpec:
        with self._lock:
            self._modules[spec.name] = spec
        return spec

    def set_enabled(self, name: str, enabled: bool) -> bool:
        with self._lock:
            m = self._modules.get(name)
            if not m:
                return False
            m.enabled = bool(enabled)
            return True

    def list_modules(self) -> list[dict[str, Any]]:
        with self._lock:
            return [asdict(m) for m in self._modules.values()]
