"""Multi-Platform Real-Time Sync: IdempotencyStore, EventBus with Replay, and Push Dispatcher."""

from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import asdict, dataclass, field
from typing import Any, Callable


class IdempotencyStore:
    """Prevents duplicate mutations when flaky mobile/desktop clients retry requests."""

    def __init__(self, ttl_seconds: float = 300.0, max_entries: int = 2000) -> None:
        self.ttl_seconds = ttl_seconds
        self.max_entries = max_entries
        self._lock = threading.Lock()
        self._cache: dict[str, tuple[float, Any]] = {}

    def get(self, key: str) -> tuple[bool, Any]:
        if not key:
            return False, None
        now = time.monotonic()
        with self._lock:
            entry = self._cache.get(key)
            if entry is None:
                return False, None
            exp, payload = entry
            if exp < now:
                self._cache.pop(key, None)
                return False, None
            return True, payload

    def set(self, key: str, payload: Any) -> None:
        if not key:
            return
        now = time.monotonic()
        with self._lock:
            if len(self._cache) >= self.max_entries:
                cutoff = now
                self._cache = {k: v for k, v in self._cache.items() if v[0] > cutoff}
            self._cache[key] = (now + self.ttl_seconds, payload)


@dataclass
class SyncEvent:
    seq: int
    event_type: str
    payload: dict[str, Any]
    ts: float = field(default_factory=time.time)


class RealtimeEventBus:
    """Monotonic sequence event bus supporting Delta Sync and WebSocket/SSE replay."""

    def __init__(self, max_history: int = 500) -> None:
        self._lock = threading.Lock()
        self._seq = 0
        self._history: deque[SyncEvent] = deque(maxlen=max_history)
        self._subscribers: list[Callable[[SyncEvent], None]] = []

    @property
    def current_seq(self) -> int:
        with self._lock:
            return self._seq

    def publish(self, event_type: str, payload: dict[str, Any]) -> SyncEvent:
        with self._lock:
            self._seq += 1
            ev = SyncEvent(seq=self._seq, event_type=event_type, payload=payload)
            self._history.append(ev)
            subs = list(self._subscribers)
        for cb in subs:
            try:
                cb(ev)
            except Exception:
                pass
        return ev

    def replay_since(self, since_seq: int) -> list[dict[str, Any]]:
        with self._lock:
            return [asdict(ev) for ev in self._history if ev.seq > since_seq]

    def subscribe(self, cb: Callable[[SyncEvent], None]) -> Callable[[], None]:
        with self._lock:
            self._subscribers.append(cb)
        def _unsub() -> None:
            with self._lock:
                if cb in self._subscribers:
                    self._subscribers.remove(cb)
        return _unsub


class PushNotificationDispatcher:
    """Cross-platform push notification router (FCM Android, APNs iOS, Web Push, Desktop)."""

    def __init__(self) -> None:
        self._providers: dict[str, Callable[[str, str, str, dict[str, Any]], bool]] = {}

    def register_provider(self, platform: str, sender: Callable[[str, str, str, dict[str, Any]], bool]) -> None:
        self._providers[platform.lower()] = sender

    def list_providers(self) -> list[str]:
        return sorted(self._providers.keys())

    def dispatch(
        self,
        *,
        platform: str,
        push_token: str,
        title: str,
        body: str,
        data: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        fn = self._providers.get(platform.lower())
        if fn is None:
            return {"ok": False, "platform": platform, "reason": "provider_not_configured"}
        try:
            sent = bool(fn(push_token, title, body, data or {}))
            return {"ok": sent, "platform": platform}
        except Exception as exc:
            return {"ok": False, "platform": platform, "error": str(exc)}
