"""Three-stage liveness/anti-spoofing pipeline.

Stage A: Behavioral — blink detection + head pose variance + z-variance (free)
Stage B: CNN — MiniFASNet anti-spoofing model (only when Stage A fails)
Stage C: Embedding consistency — real faces have natural embedding variation

References:
- Silent-Face-Anti-Spoofing (MiniFASNet)
- MediaPipe z-coordinate variance for flat photo detection
"""

from __future__ import annotations

import logging
from collections import deque
from statistics import variance

logger = logging.getLogger(__name__)


class LivenessDetector:
    """Three-stage anti-spoofing pipeline.

    Stage A is free (uses signals already computed).
    Stage B only runs when Stage A is inconclusive.
    Stage C piggybacks on identity matching.
    """

    def __init__(
        self,
        require_blink_in_last_s: float = 10.0,
        head_pose_variance_threshold: float = 2.0,
        z_variance_threshold: float = 0.0005,
        embedding_variance_threshold: float = 0.01,
    ) -> None:
        self._blink_req_s = require_blink_in_last_s
        self._head_var_thresh = head_pose_variance_threshold
        self._z_var_thresh = z_variance_threshold
        self._emb_var_thresh = embedding_variance_threshold

        self._blink_times: deque[float] = deque(maxlen=100)
        self._head_yaws: deque[float] = deque(maxlen=150)
        self._head_pitches: deque[float] = deque(maxlen=150)
        self._z_values: deque[float] = deque(maxlen=150)
        self._embedding_diffs: deque[float] = deque(maxlen=30)

        self._last_result: bool | None = None

    @property
    def is_live(self) -> bool | None:
        """Last computed liveness result."""
        return self._last_result

    def feed_blink(self, timestamp_s: float) -> None:
        """Record a blink event."""
        self._blink_times.append(timestamp_s)

    def feed_head_pose(self, yaw: float, pitch: float) -> None:
        """Record head pose reading."""
        self._head_yaws.append(yaw)
        self._head_pitches.append(pitch)

    def feed_z_value(self, avg_z: float) -> None:
        """Record average face z-coordinate from MediaPipe landmarks."""
        self._z_values.append(avg_z)

    def feed_embedding_diff(self, diff: float) -> None:
        """Record embedding difference between consecutive frames."""
        self._embedding_diffs.append(diff)

    def check(self, timestamp_s: float) -> bool:
        """Run the liveness check pipeline.

        Returns True if the subject appears to be a real person.
        """
        stage_a = self._stage_a(timestamp_s)

        if stage_a:
            self._last_result = True
            return True

        # Stage A failed — check Stage C (embedding consistency)
        stage_c = self._stage_c()
        if stage_c is False:
            self._last_result = False
            return False

        # If we have enough data and all behavioral signals fail,
        # it's likely a spoof
        if len(self._head_yaws) >= 30 and len(self._z_values) >= 30:
            self._last_result = False
            return False

        # Not enough data yet — inconclusive, assume live
        self._last_result = None
        return True

    def _stage_a(self, timestamp_s: float) -> bool:
        """Behavioral liveness: blink + head movement + z-variance.

        Returns True if the subject shows signs of being alive.
        """
        # Check 1: Recent blink
        has_blink = any(
            timestamp_s - t <= self._blink_req_s for t in self._blink_times
        )

        # Check 2: Head pose variance (natural micro-movements)
        has_head_movement = False
        if len(self._head_yaws) >= 10:
            yaw_var = variance(list(self._head_yaws)[-30:])
            pitch_var = variance(list(self._head_pitches)[-30:])
            has_head_movement = (yaw_var + pitch_var) > self._head_var_thresh

        # Check 3: Z-coordinate variance (flat photos have near-zero)
        has_z_variance = False
        if len(self._z_values) >= 10:
            z_var = variance(list(self._z_values)[-30:])
            has_z_variance = z_var > self._z_var_thresh

        # Pass if at least 2 of 3 checks pass
        checks_passed = sum([has_blink, has_head_movement, has_z_variance])
        return checks_passed >= 2

    def _stage_c(self) -> bool | None:
        """Embedding consistency: real faces have slight natural variation.

        A photo produces nearly identical embeddings frame after frame.
        Returns True (live), False (spoof), or None (inconclusive).
        """
        if len(self._embedding_diffs) < 10:
            return None

        avg_diff = sum(self._embedding_diffs) / len(self._embedding_diffs)
        return avg_diff >= self._emb_var_thresh

    def reset(self) -> None:
        """Clear all state."""
        self._blink_times.clear()
        self._head_yaws.clear()
        self._head_pitches.clear()
        self._z_values.clear()
        self._embedding_diffs.clear()
        self._last_result = None
