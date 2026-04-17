"""Blink detection with rolling-window rate computation."""

from __future__ import annotations

from collections import deque


class BlinkTracker:
    """Counts blinks using EAR threshold crossings in a rolling time window.

    A blink = EAR drops below ear_closed, then rises above ear_open.
    Uses hysteresis to prevent double-counting during slow closures.
    """

    def __init__(
        self,
        ear_closed: float = 0.20,
        ear_open: float = 0.25,
        window_s: float = 60.0,
    ) -> None:
        self._ear_closed = ear_closed
        self._ear_open = ear_open
        self._window_s = window_s
        self._was_closed: bool = False
        self._blink_times: deque[float] = deque()

    def update(self, ear_filtered: float, timestamp_s: float) -> None:
        """Feed a new EAR reading. Detects blink on open-after-close transition."""
        # Prune old blinks outside the window
        cutoff = timestamp_s - self._window_s
        while self._blink_times and self._blink_times[0] < cutoff:
            self._blink_times.popleft()

        # Detect close → open transition = 1 blink
        if ear_filtered <= self._ear_closed:
            self._was_closed = True
        elif ear_filtered >= self._ear_open and self._was_closed:
            self._was_closed = False
            self._blink_times.append(timestamp_s)

    @property
    def blinks_per_minute(self) -> float:
        """Current blink rate extrapolated from the rolling window.

        Uses the full window duration (not just first-to-last blink span)
        to avoid over-inflation when few blinks are close together.
        """
        if not self._blink_times:
            return 0.0
        # Use full window duration to prevent over-inflation
        # (2 blinks 0.5s apart should not read as 240 BPM)
        return (len(self._blink_times) / self._window_s) * 60.0

    @property
    def blink_count(self) -> int:
        """Number of blinks in the current window."""
        return len(self._blink_times)

    def reset(self) -> None:
        """Clear all state."""
        self._was_closed = False
        self._blink_times.clear()
