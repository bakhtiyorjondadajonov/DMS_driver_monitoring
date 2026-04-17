"""Pydantic schemas for the alert engine."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from dms.fatigue.schemas import SafetyState


class AlertLevel(StrEnum):
    """Alert severity level determining sound routing."""

    SILENT = "silent"
    WARNING = "warning"
    CRITICAL = "critical"


STATE_TO_ALERT: dict[SafetyState, AlertLevel] = {
    SafetyState.NORMAL: AlertLevel.SILENT,
    SafetyState.FATIGUED: AlertLevel.SILENT,
    SafetyState.DISTRACTED: AlertLevel.SILENT,
    SafetyState.DROWSY: AlertLevel.WARNING,
    SafetyState.MICROSLEEP: AlertLevel.CRITICAL,
}


class AlertEvent(BaseModel):
    """Record of an alert that was fired or suppressed."""

    model_config = ConfigDict(frozen=True)

    safety_state: SafetyState
    alert_level: AlertLevel
    sound_played: bool
    timestamp_ms: int
    cooldown_remaining_s: float = 0.0
