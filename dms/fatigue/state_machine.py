"""Fatigue detection state machine.

Tracks eye closure, gaze direction, head pose, and blink rate
to determine the driver's safety state.
"""

from __future__ import annotations

import logging

from dms.config import ThresholdConfig, get_settings
from dms.estimator.schemas import DriverState, GazeDirection
from dms.fatigue.blink_tracker import BlinkTracker
from dms.fatigue.schemas import SAFETY_PRIORITY, SafetyEvent, SafetyState

logger = logging.getLogger(__name__)


class FatigueStateMachine:
    """Determines driver safety state from DriverState inputs over time.

    Priority: MICROSLEEP > DROWSY > DISTRACTED > FATIGUED > NORMAL
    """

    def __init__(self, thresholds: ThresholdConfig | None = None) -> None:
        cfg = thresholds or get_settings().thresholds
        self._ear_closed = cfg.ear_closed
        self._drowsy_dur = cfg.drowsy_duration_s
        self._microsleep_dur = cfg.microsleep_duration_s
        self._distraction_dur = cfg.distraction_duration_s
        self._fatigue_blink_rate = cfg.fatigue_blink_rate
        self._head_yaw_limit = cfg.head_yaw_limit_deg
        self._head_pitch_limit = cfg.head_pitch_limit_deg

        self._blink_tracker = BlinkTracker(
            ear_closed=cfg.ear_closed,
            ear_open=cfg.ear_open,
        )

        self._eyes_closed_since: float | None = None
        self._distracted_since: float | None = None
        self._current_state: SafetyState = SafetyState.NORMAL

    @property
    def current_state(self) -> SafetyState:
        """The current resolved safety state."""
        return self._current_state

    @property
    def blink_tracker(self) -> BlinkTracker:
        """Access the blink tracker for telemetry/debug."""
        return self._blink_tracker

    def update(
        self,
        driver_state: DriverState,
        timestamp_s: float,
    ) -> SafetyEvent | None:
        """Process a new frame's DriverState. Returns event on state change."""
        eyes_closed_dur = self._update_eye_closure(driver_state, timestamp_s)
        distracted_dur = self._update_distraction(driver_state, timestamp_s)
        self._update_blinks(driver_state, timestamp_s)

        # Resolve each condition
        eye_state = self._resolve_eye_state(eyes_closed_dur)
        distraction_state = (
            SafetyState.DISTRACTED
            if distracted_dur >= self._distraction_dur
            else SafetyState.NORMAL
        )
        fatigue_state = (
            SafetyState.FATIGUED
            if self._blink_tracker.blinks_per_minute >= self._fatigue_blink_rate
            else SafetyState.NORMAL
        )

        # Pick highest priority
        candidates = [
            (eye_state, eyes_closed_dur, "eyes_closed"),
            (distraction_state, distracted_dur, "gaze_off_center"),
            (fatigue_state, 0.0, "high_blink_rate"),
        ]

        best_state = SafetyState.NORMAL
        best_dur = 0.0
        best_trigger = "none"
        for state, dur, trigger in candidates:
            if SAFETY_PRIORITY[state] > SAFETY_PRIORITY[best_state]:
                best_state = state
                best_dur = dur
                best_trigger = trigger

        # Emit event on state change
        previous = self._current_state
        self._current_state = best_state

        if best_state != previous:
            logger.info(
                "Safety state: %s -> %s (trigger=%s, dur=%.2fs)",
                previous,
                best_state,
                best_trigger,
                best_dur,
            )
            return SafetyEvent(
                state=best_state,
                previous_state=previous,
                timestamp_ms=int(timestamp_s * 1000),
                duration_s=round(best_dur, 3),
                trigger=best_trigger,
            )

        return None

    def _update_eye_closure(self, ds: DriverState, ts: float) -> float:
        """Track eye closure duration. Returns seconds eyes have been closed."""
        if ds.ear is None:
            # No EAR data (occlusion/missing face) — clear timer to prevent
            # stale timestamps from causing false alerts when data resumes
            self._eyes_closed_since = None
            return 0.0

        if ds.ear.filtered <= self._ear_closed:
            if self._eyes_closed_since is None:
                self._eyes_closed_since = ts
            return ts - self._eyes_closed_since

        self._eyes_closed_since = None
        return 0.0

    def _update_distraction(self, ds: DriverState, ts: float) -> float:
        """Track distraction duration. Returns seconds distracted."""
        gaze_off = ds.gaze is not None and ds.gaze.direction != GazeDirection.CENTER
        head_off = ds.head_pose is not None and (
            abs(ds.head_pose.yaw) > self._head_yaw_limit
            or abs(ds.head_pose.pitch) > self._head_pitch_limit
        )

        if gaze_off or head_off:
            if self._distracted_since is None:
                self._distracted_since = ts
            return ts - self._distracted_since

        self._distracted_since = None
        return 0.0

    def _update_blinks(self, ds: DriverState, ts: float) -> None:
        """Feed EAR into blink tracker."""
        if ds.ear is not None:
            self._blink_tracker.update(ds.ear.filtered, ts)

    def _resolve_eye_state(self, closed_dur: float) -> SafetyState:
        """Map eye closure duration to safety state."""
        if closed_dur >= self._microsleep_dur:
            return SafetyState.MICROSLEEP
        if closed_dur >= self._drowsy_dur:
            return SafetyState.DROWSY
        return SafetyState.NORMAL

    def reset(self) -> None:
        """Reset all internal state."""
        self._eyes_closed_since = None
        self._distracted_since = None
        self._current_state = SafetyState.NORMAL
        self._blink_tracker.reset()
