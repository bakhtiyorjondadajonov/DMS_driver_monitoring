"""Pydantic schemas for state estimation and telemetry output."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class GazeDirection(StrEnum):
    """Classified gaze direction from iris position."""

    CENTER = "center"
    LEFT = "left"
    RIGHT = "right"
    UP = "up"
    DOWN = "down"


class EarResult(BaseModel):
    """Eye Aspect Ratio for both eyes."""

    model_config = ConfigDict(frozen=True)

    left: float
    right: float
    average: float
    filtered: float  # 5-frame median of average


class GazeResult(BaseModel):
    """Gaze classification from iris landmarks."""

    model_config = ConfigDict(frozen=True)

    direction: GazeDirection
    horizontal_ratio: float  # 0.0=left, 0.5=center, 1.0=right
    vertical_ratio: float  # 0.0=top, 0.5=center, 1.0=bottom


class HeadPoseResult(BaseModel):
    """Head orientation in degrees from solvePnP."""

    model_config = ConfigDict(frozen=True)

    yaw: float  # positive = looking right
    pitch: float  # positive = looking down
    roll: float  # positive = clockwise tilt


class AttentionResult(BaseModel):
    """Composite attention score with component breakdown."""

    model_config = ConfigDict(frozen=True)

    score: float  # 0.0 (inattentive) to 1.0 (fully attentive)
    ear_component: float
    gaze_component: float
    head_pose_component: float


class DriverState(BaseModel):
    """Complete per-frame driver state estimation."""

    model_config = ConfigDict(frozen=True)

    ear: EarResult | None = None
    gaze: GazeResult | None = None
    head_pose: HeadPoseResult | None = None
    attention: AttentionResult | None = None


class FrameTelemetry(BaseModel):
    """Full per-frame telemetry JSON.

    This is the contract Phase 2 (backend) will consume via WebSocket.
    Fields for later phases are included as None to freeze the JSON shape.
    """

    model_config = ConfigDict(frozen=True)

    frame_seq: int
    timestamp_ms: int
    face_detected: bool
    driver_state: DriverState | None = None

    occlusion_detected: bool = False

    # Phase 1.4 — safety state
    safety_state: str | None = None
    safety_event: dict | None = None

    # Phase 1.5 — behavior analytics suggestions
    active_suggestions: list[dict] | None = None

    # Phase 1.6 placeholders
    identity: str | None = None
    auth_status: str | None = None
    liveness: bool | None = None
