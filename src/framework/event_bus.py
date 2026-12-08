"""Thread-safe Pub/Sub Event Bus with bounded ring-buffer history."""

from __future__ import annotations

import threading
import time
from typing import Any, Callable


class EventBus:
    """Decoupled cross-module event bus supporting exact topics and '*' wildcard listeners."""

    def __init__(self, max_history: int = 200) -> None:
        self._lock = threading.RLock()
        self._subscribers: dict[str, list[Callable[[str, dict[str, Any]], None]]] = {}
        self._history: list[dict[str, Any]] = []
        self._max_history = max(20, int(max_history))

    def subscribe(self, topic: str, handler: Callable[[str, dict[str, Any]], None]) -> Callable[[], None]:
        key = str(topic or "*").strip() or "*"
        with self._lock:
            self._subscribers.setdefault(key, []).append(handler)

        def _unsub() -> None:
            with self._lock:
                lst = self._subscribers.get(key)
                if lst and handler in lst:
                    lst.remove(handler)

        return _unsub

    def publish(self, topic: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        t = str(topic or "event").strip() or "event"
        record = {"topic": t, "payload": dict(payload or {}), "ts": time.time()}
        with self._lock:
            self._history.append(record)
            if len(self._history) > self._max_history:
                self._history[:] = self._history[-self._max_history :]
            handlers = list(self._subscribers.get(t, [])) + list(self._subscribers.get("*", []))
        for fn in handlers:
            try:
                fn(t, record["payload"])
            except Exception:
                pass
        return record

    def recent_events(self, limit: int = 20, topic: str | None = None) -> list[dict[str, Any]]:
        with self._lock:
            items = self._history if not topic else [e for e in self._history if e["topic"] == topic]
            return list(items[-max(1, int(limit)) :])
