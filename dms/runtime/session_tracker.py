"""Auto session start/end tracking based on face detection.

3-state machine: IDLE → ACTIVE → ENDING → IDLE
Noise-tolerant: requires 3 consecutive face detections to start,
120s grace period before ending.
"""

from __future__ import annotations

import logging
import uuid
from enum import StrEnum

logger = logging.getLogger(__name__)


class SessionState(StrEnum):
    IDLE = "idle"
    ACTIVE = "active"
    ENDING = "ending"


class SessionTracker:
    """Tracks driving session lifecycle from face detection signals."""

    def __init__(
        self,
        start_threshold: int = 3,
        end_grace_period_s: float = 120.0,
    ) -> None:
        self._start_threshold = start_threshold
        self._end_grace_s = end_grace_period_s

        self.state = SessionState.IDLE
        self.current_session_id: str | None = None
        self.session_start_time: float | None = None
        self._consecutive_detections: int = 0
        self._face_lost_at: float | None = None

    def update(self, face_detected: bool, timestamp_s: float) -> dict | None:
        """Call every frame. Returns event dict on state transition.

        Returns:
            {"event": "session_started", "session_id": ..., "started_at": ...}
            {"event": "session_ended", "session_id": ..., "ended_at": ..., "duration_s": ...}
            None — no transition
        """
        if self.state == SessionState.IDLE:
            if face_detected:
                self._consecutive_detections += 1
                if self._consecutive_detections >= self._start_threshold:
                    self.state = SessionState.ACTIVE
                    self.current_session_id = str(uuid.uuid4())
                    self.session_start_time = timestamp_s
                    self._consecutive_detections = 0
                    logger.info("Session started: %s", self.current_session_id)
                    return {
                        "event": "session_started",
                        "session_id": self.current_session_id,
                        "started_at": timestamp_s,
                    }
            else:
                self._consecutive_detections = 0

        elif self.state == SessionState.ACTIVE:
            if not face_detected:
                self.state = SessionState.ENDING
                self._face_lost_at = timestamp_s
            else:
                self._consecutive_detections = 0

        elif self.state == SessionState.ENDING:
            if face_detected:
                self.state = SessionState.ACTIVE
                self._face_lost_at = None
            elif (
                self._face_lost_at is not None
                and (timestamp_s - self._face_lost_at) >= self._end_grace_s
            ):
                session_id = self.current_session_id
                start = (
                    self.session_start_time
                    if self.session_start_time is not None
                    else timestamp_s
                )
                duration = timestamp_s - start
                self.state = SessionState.IDLE
                self.current_session_id = None
                self._face_lost_at = None
                self.session_start_time = None
                logger.info("Session ended: %s (%.1fs)", session_id, duration)
                return {
                    "event": "session_ended",
                    "session_id": session_id,
                    "ended_at": timestamp_s,
                    "duration_s": duration,
                }

        return None

    def reset(self) -> None:
        """Force reset to idle."""
        self.state = SessionState.IDLE
        self.current_session_id = None
        self.session_start_time = None
        self._consecutive_detections = 0
        self._face_lost_at = None
