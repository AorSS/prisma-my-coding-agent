"""SRE Resilience Primitives: Circuit Breaker, Dead-Letter Queue (DLQ) & Graceful Shutdown."""

from __future__ import annotations

import logging
import signal
import threading
import time
from dataclasses import asdict, dataclass, field
from typing import Any, Callable


class CircuitBreaker:
    """Protects external LLM/API calls from cascading timeouts (closed -> open -> half_open)."""

    def __init__(self, name: str = "default", failure_threshold: int = 5, recovery_seconds: float = 30.0) -> None:
        self.name = name
        self.failure_threshold = max(1, int(failure_threshold))
        self.recovery_seconds = max(1.0, float(recovery_seconds))
        self._lock = threading.Lock()
        self._state = "closed"
        self._failures = 0
        self._opened_at = 0.0

    @property
    def state(self) -> str:
        with self._lock:
            if self._state == "open" and (time.monotonic() - self._opened_at) >= self.recovery_seconds:
                self._state = "half_open"
            return self._state

    def allow_request(self) -> bool:
        return self.state in ("closed", "half_open")

    def record_success(self) -> None:
        with self._lock:
            self._failures = 0
            self._state = "closed"

    def record_failure(self) -> None:
        with self._lock:
            self._failures += 1
            if self._failures >= self.failure_threshold:
                self._state = "open"
                self._opened_at = time.monotonic()

    def call(self, fn: Callable[..., Any], *args: Any, fallback: Callable[..., Any] | None = None, **kwargs: Any) -> Any:
        if not self.allow_request():
            if fallback is not None:
                return fallback(*args, **kwargs)
            raise RuntimeError(f"CircuitBreaker '{self.name}' is OPEN")
        try:
            res = fn(*args, **kwargs)
            self.record_success()
            return res
        except Exception:
            self.record_failure()
            if fallback is not None:
                return fallback(*args, **kwargs)
            raise


@dataclass
class DeadLetterEntry:
    id: int
    source: str
    payload: dict[str, Any]
    error: str
    retries: int = 0
    created_at: float = field(default_factory=time.time)


class DeadLetterQueue:
    """Captures permanently failed background jobs/webhooks for inspection and manual retry."""

    def __init__(self, max_items: int = 500) -> None:
        self._lock = threading.Lock()
        self._seq = 0
        self._max_items = max_items
        self._items: list[DeadLetterEntry] = []

    def push(self, source: str, payload: dict[str, Any], error: str) -> DeadLetterEntry:
        with self._lock:
            self._seq += 1
            entry = DeadLetterEntry(id=self._seq, source=source, payload=dict(payload), error=str(error))
            self._items.append(entry)
            if len(self._items) > self._max_items:
                self._items = self._items[-self._max_items:]
            return entry

    def list_items(self) -> list[dict[str, Any]]:
        with self._lock:
            return [asdict(i) for i in self._items]

    def pop_for_retry(self, entry_id: int) -> DeadLetterEntry | None:
        with self._lock:
            for idx, item in enumerate(self._items):
                if item.id == entry_id:
                    item.retries += 1
                    return self._items.pop(idx)
            return None


class GracefulShutdownManager:
    """Handles SIGTERM/SIGINT draining so in-flight work completes cleanly before exit."""

    def __init__(self) -> None:
        self._shutting_down = threading.Event()
        self._lock = threading.Lock()
        self._in_flight = 0
        self._callbacks: list[Callable[[], None]] = []

    @property
    def is_shutting_down(self) -> bool:
        return self._shutting_down.is_set()

    def register_cleanup(self, cb: Callable[[], None]) -> None:
        with self._lock:
            self._callbacks.append(cb)

    def enter_task(self) -> bool:
        if self._shutting_down.is_set():
            return False
        with self._lock:
            self._in_flight += 1
        return True

    def exit_task(self) -> None:
        with self._lock:
            self._in_flight = max(0, self._in_flight - 1)

    def trigger_shutdown(self, timeout_seconds: float = 10.0) -> dict[str, Any]:
        self._shutting_down.set()
        deadline = time.monotonic() + max(0.1, timeout_seconds)
        while time.monotonic() < deadline:
            with self._lock:
                if self._in_flight == 0:
                    break
            time.sleep(0.05)
        with self._lock:
            remaining = self._in_flight
            cbs = list(self._callbacks)
        for cb in cbs:
            try:
                cb()
            except Exception as exc:
                logging.getLogger('prisma.resilience').warning('Shutdown cleanup callback failed: %s', exc)
        return {"ok": True, "drained": remaining == 0, "remaining_in_flight": remaining}

    def install_signal_handlers(self) -> None:
        def _handler(signum: int, _frame: Any) -> None:
            self.trigger_shutdown(timeout_seconds=10.0)
        try:
            signal.signal(signal.SIGTERM, _handler)
            signal.signal(signal.SIGINT, _handler)
        except (ValueError, OSError):
            pass
