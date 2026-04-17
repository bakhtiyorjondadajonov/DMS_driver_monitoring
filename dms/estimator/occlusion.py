"""Eye occlusion detection (sunglasses) via iris landmark absence.

Tracks iris presence over a rolling window with hysteresis to prevent
flapping. When occlusion is detected, downstream modules should treat
EAR and gaze as unavailable and fall back to head-pose-only attention.
"""

from __future__ import annotations

from collections import deque

from dms.perception.schemas import FaceResult


class OcclusionDetector:
    """Detects eye occlusion by tracking iris landmark absence.

    Uses hysteresis: once occluded, stays occluded until iris is
    consistently present again (and vice versa).

    Args:
        window_size: Number of frames in the rolling window.
        occluded_threshold: Fraction of iris-absent frames to trigger occlusion.
        clear_threshold: Fraction of iris-present frames to clear occlusion.
    """

    def __init__(
        self,
        window_size: int = 15,
        occluded_threshold: float = 0.80,
        clear_threshold: float = 0.80,
    ) -> None:
        self._window_size = window_size
        self._occluded_threshold = occluded_threshold
        self._clear_threshold = clear_threshold
        self._buffer: deque[bool] = deque(maxlen=window_size)
        self._occluded: bool = False

    @property
    def is_occluded(self) -> bool:
        """Current occlusion state."""
        return self._occluded

    def update(self, face: FaceResult) -> bool:
        """Feed a new frame and return current occlusion state.

        Args:
            face: FaceResult from perception pipeline.

        Returns:
            True if eyes are occluded (sunglasses detected).
        """
        self._buffer.append(face.has_iris)

        # Don't flip state until buffer is full
        if len(self._buffer) < self._window_size:
            return self._occluded

        iris_present_ratio = sum(self._buffer) / len(self._buffer)

        if not self._occluded:
            # Trigger occlusion when iris absent in most frames
            if iris_present_ratio <= (1.0 - self._occluded_threshold):
                self._occluded = True
        else:
            # Clear occlusion when iris present in most frames
            if iris_present_ratio >= self._clear_threshold:
                self._occluded = False

        return self._occluded

    def reset(self) -> None:
        """Clear all state."""
        self._buffer.clear()
        self._occluded = False
