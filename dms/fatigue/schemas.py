"""Pydantic schemas for fatigue/safety state tracking."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class SafetyState(StrEnum):
    """Driver safety state, ordered by severity."""

    NORMAL = "normal"
    FATIGUED = "fatigued"
    DISTRACTED = "distracted"
    DROWSY = "drowsy"
    MICROSLEEP = "microsleep"


SAFETY_PRIORITY: dict[SafetyState, int] = {
    SafetyState.NORMAL: 0,
    SafetyState.FATIGUED: 1,
    SafetyState.DISTRACTED: 2,
    SafetyState.DROWSY: 3,
    SafetyState.MICROSLEEP: 4,
}


class SafetyEvent(BaseModel):
    """Emitted when safety state changes."""

    model_config = ConfigDict(frozen=True)

    state: SafetyState
    previous_state: SafetyState
    timestamp_ms: int
    duration_s: float
    trigger: str  # "eyes_closed" | "gaze_off_center" | "high_blink_rate" | "none"
