"""Desktop system info using psutil."""

from __future__ import annotations

import psutil

from dms.hal.system_info.base import SystemInfo, SystemMetrics


class DesktopSystemInfo(SystemInfo):
    """Reads system metrics via psutil on desktop platforms."""

    def get_metrics(self) -> SystemMetrics:
        return SystemMetrics(
            cpu_percent=psutil.cpu_percent(interval=0.1),
            memory_percent=psutil.virtual_memory().percent,
            temperature_c=None,
            disk_usage_percent=psutil.disk_usage("/").percent,
        )
