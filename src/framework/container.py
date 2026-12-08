"""Lightweight thread-safe Dependency Injection / Service Container."""

from __future__ import annotations

import threading
from typing import Any, Callable


class ServiceContainer:
    """Decoupled service registry supporting singleton instances and lazy factories."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._instances: dict[str, Any] = {}
        self._factories: dict[str, Callable[[], Any]] = {}

    def register(self, name: str, instance: Any) -> None:
        key = str(name).strip()
        if not key:
            raise ValueError("Service name must not be empty.")
        with self._lock:
            self._instances[key] = instance

    def register_factory(self, name: str, factory: Callable[[], Any]) -> None:
        key = str(name).strip()
        if not key:
            raise ValueError("Service name must not be empty.")
        with self._lock:
            self._factories[key] = factory

    def resolve(self, name: str, default: Any = None) -> Any:
        key = str(name).strip()
        with self._lock:
            if key in self._instances:
                return self._instances[key]
            if key in self._factories:
                inst = self._factories[key]()
                self._instances[key] = inst
                return inst
            return default

    def has(self, name: str) -> bool:
        key = str(name).strip()
        with self._lock:
            return key in self._instances or key in self._factories

    def list_services(self) -> list[str]:
        with self._lock:
            return sorted(set(self._instances.keys()) | set(self._factories.keys()))
