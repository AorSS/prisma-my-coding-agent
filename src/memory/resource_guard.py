"""Cross-platform OS RAM Monitor (Windows / macOS / Linux), Auto-GC Guard, and Upload Size Limiter."""

from __future__ import annotations

import ctypes
import gc
import sys
from pathlib import Path
from typing import Any

try:
    import resource  # Unix / macOS only
except ImportError:
    resource = None  # type: ignore[assignment]


def _get_windows_rss_mb() -> float:
    """Read current process WorkingSetSize on Windows using ctypes (no psutil needed)."""
    try:
        class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
            _fields_ = [
                ("cb", ctypes.c_ulong),
                ("PageFaultCount", ctypes.c_ulong),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        counters = PROCESS_MEMORY_COUNTERS()
        counters.cb = ctypes.sizeof(PROCESS_MEMORY_COUNTERS)
        handle = ctypes.windll.kernel32.GetCurrentProcess()  # type: ignore[attr-defined]
        ok = ctypes.windll.psapi.GetProcessMemoryInfo(  # type: ignore[attr-defined]
            handle, ctypes.byref(counters), counters.cb
        )
        if ok:
            return round(counters.WorkingSetSize / (1024.0 * 1024.0), 2)
    except Exception:
        pass
    return 0.0


def get_process_rss_mb() -> float:
    """Return current Python process Resident Set Size (RSS) in MB across Linux, macOS, and Windows."""
    if sys.platform == "win32":
        return _get_windows_rss_mb()

    proc_status = Path("/proc/self/status")
    if proc_status.exists():
        try:
            for line in proc_status.read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.startswith("VmRSS:"):
                    kb = float(line.split()[1])
                    return round(kb / 1024.0, 2)
        except Exception:
            pass

    if resource is not None:
        usage = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        if sys.platform == "darwin":
            return round(usage / (1024.0 * 1024.0), 2)
        return round(usage / 1024.0, 2)
    return 0.0


class ResourceGuard:
    """Monitors RAM usage, triggers automatic GC + context compaction, and limits upload sizes."""

    def __init__(
        self,
        max_ram_mb: int = 1024,
        warn_ram_ratio: float = 0.75,
        max_upload_mb: int = 20,
    ) -> None:
        self.max_ram_mb = max(64, int(max_ram_mb))
        self.warn_ram_ratio = float(warn_ram_ratio)
        self.max_upload_mb = max(1, int(max_upload_mb))

    def get_ram_stats(self) -> dict[str, Any]:
        rss_mb = get_process_rss_mb()
        ratio = rss_mb / self.max_ram_mb if self.max_ram_mb > 0 else 0.0
        status = "ok"
        if ratio >= 0.90:
            status = "high"
        elif ratio >= self.warn_ram_ratio:
            status = "warn"
        return {
            "rss_mb": rss_mb,
            "max_ram_mb": self.max_ram_mb,
            "ratio": round(ratio, 4),
            "status": status,
        }

    def cleanup_memory(self, memory_manager: Any | None = None, force_compact: bool = False) -> dict[str, Any]:
        before = get_process_rss_mb()
        compacted = False
        if memory_manager is not None:
            stats = self.get_ram_stats()
            if force_compact or stats["ratio"] >= self.warn_ram_ratio:
                compacted = bool(memory_manager.maybe_auto_compact(force=True))
        collected = gc.collect()
        after = get_process_rss_mb()
        return {
            "rss_before_mb": before,
            "rss_after_mb": after,
            "gc_collected": collected,
            "compacted": compacted,
            "stats": self.get_ram_stats(),
        }

    def validate_upload_size(self, num_bytes: int, filename: str = "file") -> None:
        max_bytes = self.max_upload_mb * 1024 * 1024
        if num_bytes > max_bytes:
            raise ValueError(
                f"File '{filename}' ({num_bytes / (1024 * 1024):.1f} MB) exceeds max_upload_mb ({self.max_upload_mb} MB)."
            )
