"""Storage abstraction package for Prisma."""

from src.storage.base import LocalDiskStorage, MediaStorageAdapter

__all__ = ["LocalDiskStorage", "MediaStorageAdapter"]
