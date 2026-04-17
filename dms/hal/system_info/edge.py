"""Edge system info via vcgencmd/tegrastats. Stub — implemented in Phase 6."""

from __future__ import annotations

from dms.hal.system_info.base import SystemInfo, SystemMetrics


class EdgeSystemInfo(SystemInfo):
    """Edge system info using vcgencmd (Pi) or tegrastats (Jetson). Not yet implemented."""

    def get_metrics(self) -> SystemMetrics:
        raise NotImplementedError("Edge system info not implemented yet — see Phase 6")
