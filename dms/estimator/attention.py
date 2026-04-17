"""Composite attention score from EAR, gaze, and head pose."""

from __future__ import annotations

import math

from dms.config import get_settings
from dms.estimator.schemas import (
    AttentionResult,
    DriverState,
    EarResult,
    GazeDirection,
    GazeResult,
    HeadPoseResult,
)


def _ear_score(ear: EarResult) -> float:
    """Convert EAR to 0-1 attention component.

    Linearly interpolates between ear_closed (0) and ear_open (1).
    """
    cfg = get_settings().thresholds
    if ear.filtered >= cfg.ear_open:
        return 1.0
    if ear.filtered <= cfg.ear_closed:
        return 0.0
    return (ear.filtered - cfg.ear_closed) / (cfg.ear_open - cfg.ear_closed)


def _gaze_score(gaze: GazeResult) -> float:
    """Convert gaze to 0-1 attention component.

    CENTER = 1.0, off-center reduces based on deviation distance.
    """
    if gaze.direction == GazeDirection.CENTER:
        return 1.0

    h_dev = abs(gaze.horizontal_ratio - 0.5) * 2.0
    v_dev = abs(gaze.vertical_ratio - 0.5) * 2.0
    deviation = min(math.sqrt(h_dev**2 + v_dev**2), 1.0)

    return max(1.0 - deviation, 0.0)


def _head_pose_score(head: HeadPoseResult) -> float:
    """Convert head pose to 0-1 attention component.

    Penalizes yaw and pitch deviation, ignores roll.
    """
    cfg = get_settings().thresholds
    yaw_penalty = min(abs(head.yaw) / cfg.head_yaw_limit_deg, 1.0)
    pitch_penalty = min(abs(head.pitch) / cfg.head_pitch_limit_deg, 1.0)

    penalty = max(yaw_penalty, pitch_penalty)
    return max(1.0 - penalty, 0.0)


def compute_attention(state: DriverState) -> AttentionResult:
    """Compute weighted attention score from component estimators.

    Missing components have their weight redistributed proportionally.
    """
    cfg = get_settings().attention

    components: list[tuple[float, float]] = []

    ear_s = _ear_score(state.ear) if state.ear else None
    gaze_s = _gaze_score(state.gaze) if state.gaze else None
    head_s = _head_pose_score(state.head_pose) if state.head_pose else None

    if ear_s is not None:
        components.append((cfg.ear_weight, ear_s))
    if gaze_s is not None:
        components.append((cfg.gaze_weight, gaze_s))
    if head_s is not None:
        components.append((cfg.head_pose_weight, head_s))

    if not components:
        return AttentionResult(
            score=0.0,
            ear_component=0.0,
            gaze_component=0.0,
            head_pose_component=0.0,
        )

    total_weight = sum(w for w, _ in components)
    if total_weight < 1e-6:
        total_weight = 1.0

    score = sum((w / total_weight) * s for w, s in components)

    return AttentionResult(
        score=round(min(max(score, 0.0), 1.0), 4),
        ear_component=round(ear_s or 0.0, 4),
        gaze_component=round(gaze_s or 0.0, 4),
        head_pose_component=round(head_s or 0.0, 4),
    )
