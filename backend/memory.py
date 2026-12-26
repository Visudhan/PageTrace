"""Lightweight OS memory reads without extra dependencies."""

from __future__ import annotations

import ctypes
import logging
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class MemorySnapshot:
    available_ram_mb: float
    working_set_mb: float
    peak_working_set_mb: float
    private_mb: float
    peak_private_mb: float

    def as_dict(self) -> dict[str, float]:
        return {
            "available_ram_mb": round(self.available_ram_mb, 1),
            "working_set_mb": round(self.working_set_mb, 1),
            "peak_working_set_mb": round(self.peak_working_set_mb, 1),
            "private_mb": round(self.private_mb, 1),
            "peak_private_mb": round(self.peak_private_mb, 1),
        }


def _available_ram_mb_windows() -> float:
    class MEMORYSTATUSEX(ctypes.Structure):
        _fields_ = [
            ("dwLength", ctypes.c_ulong),
            ("dwMemoryLoad", ctypes.c_ulong),
            ("ullTotalPhys", ctypes.c_ulonglong),
            ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong),
            ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong),
            ("ullAvailVirtual", ctypes.c_ulonglong),
            ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]

    status = MEMORYSTATUSEX()
    status.dwLength = ctypes.sizeof(status)
    kernel32 = ctypes.WinDLL("kernel32")
    kernel32.GlobalMemoryStatusEx.argtypes = [ctypes.POINTER(MEMORYSTATUSEX)]
    kernel32.GlobalMemoryStatusEx.restype = ctypes.c_bool
    if not kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        raise OSError("GlobalMemoryStatusEx failed.")
    return status.ullAvailPhys / 1_000_000


def _available_ram_mb_linux() -> float:
    text = Path("/proc/meminfo").read_text(encoding="utf-8")
    for line in text.splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) / 1024
    raise OSError("MemAvailable not found in /proc/meminfo.")


def available_ram_mb() -> float:
    """Return currently available physical RAM in MB (decimal)."""
    try:
        if ctypes.sizeof(ctypes.c_void_p) == 8 and hasattr(ctypes, "WinDLL"):
            return _available_ram_mb_windows()
        return _available_ram_mb_linux()
    except Exception as exc:
        logger.warning("Could not read available RAM (%s); assuming 0 MB.", exc)
        return 0.0


def process_memory() -> MemorySnapshot:
    """Return current process working set / private memory and their peaks (MB)."""
    ram = available_ram_mb()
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

        kernel32 = ctypes.WinDLL("kernel32")
        psapi = ctypes.WinDLL("psapi")
        kernel32.GetCurrentProcess.restype = ctypes.c_void_p
        psapi.GetProcessMemoryInfo.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(PROCESS_MEMORY_COUNTERS),
            ctypes.c_ulong,
        ]
        counters = PROCESS_MEMORY_COUNTERS()
        counters.cb = ctypes.sizeof(counters)
        if psapi.GetProcessMemoryInfo(
            kernel32.GetCurrentProcess(), ctypes.byref(counters), counters.cb
        ):
            return MemorySnapshot(
                available_ram_mb=ram,
                working_set_mb=counters.WorkingSetSize / 1_000_000,
                peak_working_set_mb=counters.PeakWorkingSetSize / 1_000_000,
                private_mb=counters.PagefileUsage / 1_000_000,
                peak_private_mb=counters.PeakPagefileUsage / 1_000_000,
            )
    except Exception as exc:
        logger.warning("Could not read process memory counters (%s).", exc)
    return MemorySnapshot(ram, 0.0, 0.0, 0.0, 0.0)
