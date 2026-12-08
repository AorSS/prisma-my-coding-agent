"""Media & Attachment Storage Abstraction (Local Disk <-> Cloud S3 / Cloudflare R2)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from src.web.security import safe_resolve_path, sanitize_filename


class MediaStorageAdapter(ABC):
    """Abstract media storage backend for cross-platform uploads & avatars."""

    @abstractmethod
    def save_bytes(self, subdir: str, filename: str, data: bytes) -> str:
        """Persist bytes and return a relative storage key."""

    @abstractmethod
    def read_bytes(self, key: str) -> bytes:
        """Read bytes by storage key."""

    @abstractmethod
    def exists(self, key: str) -> bool:
        """Check whether a storage key exists."""


class LocalDiskStorage(MediaStorageAdapter):
    """Safe local filesystem storage backed by `safe_resolve_path` traversal protection."""

    def __init__(self, root_dir: Path) -> None:
        self.root_dir = root_dir.resolve()
        self.root_dir.mkdir(parents=True, exist_ok=True)

    def save_bytes(self, subdir: str, filename: str, data: bytes) -> str:
        clean_name = sanitize_filename(filename)
        rel = f"{subdir.strip('/')}/{clean_name}" if subdir.strip("/") else clean_name
        target = safe_resolve_path(self.root_dir, rel)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return rel

    def read_bytes(self, key: str) -> bytes:
        target = safe_resolve_path(self.root_dir, key)
        return target.read_bytes()

    def exists(self, key: str) -> bool:
        try:
            target = safe_resolve_path(self.root_dir, key)
            return target.exists() and target.is_file()
        except ValueError:
            return False
