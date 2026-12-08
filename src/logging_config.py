"""Centralized logging configuration for Prisma (`my-coding-agent`)."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Optional

_CONFIGURED = False


def setup_logging(
    *,
    level: int = logging.INFO,
    log_dir: Optional[Path] = None,
    log_filename: str = "prisma.log",
) -> logging.Logger:
    """Configure root `prisma` logger with console and optional rotating file output."""
    global _CONFIGURED
    logger = logging.getLogger("prisma")
    if _CONFIGURED:
        return logger

    logger.setLevel(level)
    formatter = logging.Formatter(
        fmt="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    if not logger.handlers:
        stream_handler = logging.StreamHandler()
        stream_handler.setLevel(level)
        stream_handler.setFormatter(formatter)
        logger.addHandler(stream_handler)

    if log_dir is not None:
        try:
            log_dir.mkdir(parents=True, exist_ok=True)
            file_handler = RotatingFileHandler(
                log_dir / log_filename,
                maxBytes=5 * 1024 * 1024,
                backupCount=3,
                encoding="utf-8",
            )
            file_handler.setLevel(level)
            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)
        except OSError:
            pass

    logger.propagate = False
    _CONFIGURED = True
    return logger


def get_logger(name: str) -> logging.Logger:
    """Return a child logger under the `prisma` namespace."""
    clean = name if name.startswith("prisma") else f"prisma.{name}"
    return logging.getLogger(clean)
