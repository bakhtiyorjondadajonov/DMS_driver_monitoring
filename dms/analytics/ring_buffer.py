"""60-second rolling window of per-frame telemetry samples."""

from __future__ import annotations

from collections import deque

from dms.analytics.schemas import FrameSample


class TelemetryRingBuffer:
    """Rolling window of FrameSample objects, pruned by timestamp.

    Handles variable frame rates naturally — prunes by time, not count.
    At 30 FPS, 60 seconds = ~1800 samples = ~200 KB memory.
    """

    def __init__(self, window_s: float = 60.0) -> None:
        self._window_s = window_s
        self._buffer: deque[FrameSample] = deque()

    def append(self, sample: FrameSample) -> None:
        """Add a sample and prune entries older than the window."""
        self._buffer.append(sample)
        cutoff = sample.timestamp_s - self._window_s
        while self._buffer and self._buffer[0].timestamp_s < cutoff:
            self._buffer.popleft()

    def drain_and_reset(self) -> list[FrameSample]:
        """Return all current samples and clear the buffer."""
        samples = list(self._buffer)
        self._buffer.clear()
        return samples

    @property
    def samples(self) -> list[FrameSample]:
        """Current samples (read-only copy)."""
        return list(self._buffer)

    @property
    def count(self) -> int:
        """Number of samples in the buffer."""
        return len(self._buffer)
