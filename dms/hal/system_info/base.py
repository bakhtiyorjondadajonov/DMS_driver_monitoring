"""Abstract base class for system information."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class SystemMetrics:
    """System resource metrics."""

    cpu_percent: float
    memory_percent: float
    temperature_c: float | None  # None on desktop (no temp sensor)
    disk_usage_percent: float


class SystemInfo(ABC):
    """Abstract system info provider."""

    @abstractmethod
    def get_metrics(self) -> SystemMetrics:
        """Return current system resource metrics."""
        ...
