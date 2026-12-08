"""Control-Plane Service Supervisor & Lifecycle Manager."""

from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Any, Callable


@dataclass
class ServiceSpec:
    name: str
    category: str = "core"
    start_fn: Callable[[], Any] | None = None
    stop_fn: Callable[[], Any] | None = None
    health_fn: Callable[[], bool] | None = None
    status: str = "registered"


class LifecycleManager:
    """Supervises managed services (Web, Tunnel, Channels, Cron, Updater) under one Control Plane."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._services: dict[str, ServiceSpec] = {}

    def register_service(
        self,
        name: str,
        *,
        category: str = "core",
        start_fn: Callable[[], Any] | None = None,
        stop_fn: Callable[[], Any] | None = None,
        health_fn: Callable[[], bool] | None = None,
        status: str = "running",
    ) -> ServiceSpec:
        spec = ServiceSpec(
            name=name,
            category=category,
            start_fn=start_fn,
            stop_fn=stop_fn,
            health_fn=health_fn,
            status=status,
        )
        with self._lock:
            self._services[name] = spec
        return spec

    def start_all(self) -> dict[str, str]:
        results: dict[str, str] = {}
        with self._lock:
            specs = list(self._services.values())
        for s in specs:
            if callable(s.start_fn):
                try:
                    s.start_fn()
                    s.status = "running"
                except Exception as exc:
                    s.status = f"error:{exc}"
            else:
                s.status = "running"
            results[s.name] = s.status
        return results

    def stop_all(self) -> dict[str, str]:
        results: dict[str, str] = {}
        with self._lock:
            specs = list(reversed(list(self._services.values())))
        for s in specs:
            if callable(s.stop_fn):
                try:
                    s.stop_fn()
                except Exception:
                    pass
            s.status = "stopped"
            results[s.name] = s.status
        return results

    def health_report(self) -> list[dict[str, Any]]:
        report: list[dict[str, Any]] = []
        with self._lock:
            specs = list(self._services.values())
        for s in specs:
            healthy = True
            if callable(s.health_fn):
                try:
                    healthy = bool(s.health_fn())
                except Exception:
                    healthy = False
            report.append({
                "name": s.name,
                "category": s.category,
                "status": s.status,
                "healthy": healthy,
            })
        return report
