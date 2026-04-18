"""Pydantic schemas for behavior analytics.

PERCLOS (Percentage of Eye Closure) is the primary fatigue metric,
validated by NHTSA/FHWA research (Wierwille 1994, Dinges 1998).
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class SuggestionKind(StrEnum):
    """Identifiers for the six MVP suggestion rules."""

    BREAK_SUGGESTION = "break_suggestion"
    ATTENTION_DECLINING = "attention_declining"
    MULTIPLE_DROWSY = "multiple_drowsy"
    FREQUENT_DISTRACTION = "frequent_distraction"
    HIGH_FATIGUE = "high_fatigue"
    MICROSLEEP_ALERT = "microsleep_alert"


class FrameSample(BaseModel):
    """A single frame's data collected for per-minute aggregation."""

    model_config = ConfigDict(frozen=True)

    timestamp_s: float
    attention_score: float | None = None
    ear_filtered: float | None = None
    eye_closed: bool = False  # True when EAR < ear_closed threshold
    gaze_center: bool = False
    face_detected: bool = False
    occlusion_detected: bool = False
    safety_state: str | None = None


class MinuteRow(BaseModel):
    """One row of per-minute aggregated data.

    PERCLOS and long_blink_pct are the highest-predictive metrics
    per NHTSA research for drowsiness detection.
    """

    model_config = ConfigDict(frozen=True)

    minute_index: int
    ts_start: float
    frame_count: int

    # Fatigue metrics (research-ranked by predictive power)
    perclos: float = 0.0  # % of time eyes closed — gold standard
    long_blink_pct: float = 0.0  # % of blinks > 300ms
    avg_blink_duration_ms: float = 0.0

    # Attention metrics
    avg_attention: float | None = None
    min_attention: float | None = None

    # Eye metrics
    avg_ear: float | None = None
    ear_variance: float = 0.0

    # Blink metrics
    blink_count: int = 0
    blink_rate: float = 0.0

    # Gaze metrics
    gaze_forward_pct: float = 0.0

    # Safety event counts (contiguous runs, not raw frames)
    event_count: int = 0
    drowsy_count: int = 0
    microsleep_count: int = 0
    distraction_count: int = 0

    # Data quality
    face_detected_pct: float = 0.0
    occlusion_pct: float = 0.0


class Suggestion(BaseModel):
    """An active suggestion emitted by the rule engine."""

    model_config = ConfigDict(frozen=True)

    kind: SuggestionKind
    message: str
    severity: int  # 1=info, 2=warning, 3=critical
    triggered_at_minute: int
    active: bool = True
