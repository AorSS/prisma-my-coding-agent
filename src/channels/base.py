"""Channel Adapter Pattern — canonical envelope and abstract interface for all chat platforms."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class CanonicalMessage:
    """Platform-agnostic message envelope shared across Web, Mobile, Telegram, LINE, FB, Discord."""

    channel: str
    chat_id: str
    sender_id: str
    text: str
    sender_name: str = ""
    locale: str = "th"
    attachments: list[dict[str, Any]] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


class BaseChannelAdapter(ABC):
    """Abstract interface that every messaging platform adapter implements."""

    channel_name: str = "unknown"

    @abstractmethod
    def parse_incoming(self, raw_payload: dict[str, Any]) -> CanonicalMessage | None:
        """Convert a platform webhook/polling payload into a CanonicalMessage."""

    @abstractmethod
    def send_reply(self, chat_id: str, text: str, **options: Any) -> dict[str, Any]:
        """Deliver a reply back to the platform."""

    def health_check(self) -> dict[str, Any]:
        return {"channel": self.channel_name, "ok": True}


class ChannelAdapterRegistry:
    """Registry for dynamically attaching channel adapters without modifying core agent code."""

    def __init__(self) -> None:
        self._adapters: dict[str, BaseChannelAdapter] = {}

    def register(self, adapter: BaseChannelAdapter) -> None:
        self._adapters[adapter.channel_name.lower()] = adapter

    def get(self, channel_name: str) -> BaseChannelAdapter | None:
        return self._adapters.get(channel_name.lower())

    def list_channels(self) -> list[str]:
        return sorted(self._adapters.keys())
