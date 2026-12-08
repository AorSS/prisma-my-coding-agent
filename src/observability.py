"""Observability: Prometheus-compatible Metrics Registry & Structured JSON Logging."""

from __future__ import annotations

import json
import logging
import threading
import time
from collections import defaultdict
from typing import Any


class JsonLogFormatter(logging.Formatter):
    """Structured JSON formatter for centralized log aggregation (ELK/Datadog/Cloud Logging)."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        if hasattr(record, "request_id"):
            payload["request_id"] = getattr(record, "request_id")
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


class MetricsRegistry:
    """Thread-safe lightweight metrics registry exporting Prometheus text format."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._counters: dict[str, int] = defaultdict(int)
        self._latency_sum_ms: dict[str, float] = defaultdict(float)
        self._latency_count: dict[str, int] = defaultdict(int)
        self._started_at = time.time()

    def inc(self, name: str, amount: int = 1) -> None:
        with self._lock:
            self._counters[name] += amount

    def observe_ms(self, name: str, duration_ms: float) -> None:
        with self._lock:
            self._latency_sum_ms[name] += float(duration_ms)
            self._latency_count[name] += 1

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            avg_lat = {
                k: round(self._latency_sum_ms[k] / max(1, self._latency_count[k]), 2)
                for k in self._latency_count
            }
            return {
                "uptime_seconds": round(time.time() - self._started_at, 1),
                "counters": dict(self._counters),
                "avg_latency_ms": avg_lat,
            }

    def render_prometheus(self) -> str:
        lines = [f"prisma_uptime_seconds {time.time() - self._started_at:.1f}"]
        with self._lock:
            for k, v in sorted(self._counters.items()):
                metric = k.replace(".", "_").replace("-", "_")
                lines.append(f"prisma_{metric}_total {v}")
            for k, c in sorted(self._latency_count.items()):
                metric = k.replace(".", "_").replace("-", "_")
                lines.append(f"prisma_{metric}_duration_ms_sum {self._latency_sum_ms[k]:.2f}")
                lines.append(f"prisma_{metric}_duration_ms_count {c}")
        return "\n".join(lines) + "\n"


_GLOBAL_METRICS = MetricsRegistry()


def get_metrics() -> MetricsRegistry:
    return _GLOBAL_METRICS
