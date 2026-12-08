"""Thread-safe Prometheus-compatible Observability Metrics Registry."""

from __future__ import annotations

import threading
import time
from typing import Any


class MetricsRegistry:
    """Tracks HTTP requests, error counts, latency sums, and renders Prometheus text exposition."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._started_at = time.time()
        self._http_requests: dict[tuple[str, str, int], int] = {}
        self._http_duration_sum: float = 0.0
        self._http_duration_count: int = 0
        self._http_errors: int = 0

    def inc(self, name: str, amount: int = 1) -> None:
        with self._lock:
            if not hasattr(self, '_custom_counters'):
                self._custom_counters: dict[str, int] = {}
            self._custom_counters[name] = self._custom_counters.get(name, 0) + int(amount)

    def record_http(self, method: str, path_group: str, status: int, duration_seconds: float) -> None:
        key = (str(method or "GET").upper(), str(path_group or "/"), int(status))
        with self._lock:
            self._http_requests[key] = self._http_requests.get(key, 0) + 1
            self._http_duration_sum += max(0.0, float(duration_seconds))
            self._http_duration_count += 1
            if status >= 400:
                self._http_errors += 1

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            total = sum(self._http_requests.values())
            avg_ms = (self._http_duration_sum / self._http_duration_count * 1000.0) if self._http_duration_count else 0.0
            return {
                "uptime_seconds": round(time.time() - self._started_at, 2),
                "counters": dict(self._custom_counters),
            "http_requests_total": total,
                "http_errors_total": self._http_errors,
                "http_avg_latency_ms": round(avg_ms, 2),
            }

    def render_prometheus(self, version: str = "v1.0.0-alpha") -> str:
        with self._lock:
            uptime = time.time() - self._started_at
            lines = [
                "# HELP prisma_uptime_seconds Process uptime in seconds.",
                "# TYPE prisma_uptime_seconds gauge",
                f'prisma_uptime_seconds{{version="{version}"}} {uptime:.2f}',
                "# HELP prisma_http_requests_total Total HTTP requests handled.",
                "# TYPE prisma_http_requests_total counter",
            ]
            for (method, path_group, status), count in sorted(self._http_requests.items()):
                lines.append(
                    f'prisma_http_requests_total{{method="{method}",path="{path_group}",status="{status}"}} {count}'
                )
            lines.extend([
                "# HELP prisma_http_errors_total Total HTTP 4xx/5xx responses.",
                "# TYPE prisma_http_errors_total counter",
                f"prisma_http_errors_total {self._http_errors}",
                "# HELP prisma_http_request_duration_seconds_sum Cumulative HTTP latency in seconds.",
                "# TYPE prisma_http_request_duration_seconds_sum counter",
                f"prisma_http_request_duration_seconds_sum {self._http_duration_sum:.6f}",
                "# HELP prisma_http_request_duration_seconds_count Count of timed HTTP requests.",
                "# TYPE prisma_http_request_duration_seconds_count counter",
                f"prisma_http_request_duration_seconds_count {self._http_duration_count}",
            ])
            return "\n".join(lines) + "\n"


GLOBAL_METRICS = MetricsRegistry()
