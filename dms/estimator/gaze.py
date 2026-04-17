"""Gaze direction classification from iris landmarks."""

from __future__ import annotations

from dms.estimator.schemas import GazeDirection, GazeResult
from dms.perception.schemas import FaceResult, Landmark

# Iris center landmarks
_LEFT_IRIS_CENTER = 473
_RIGHT_IRIS_CENTER = 468

# Eye corner landmarks for reference frame
_LEFT_EYE_OUTER = 33
_LEFT_EYE_INNER = 133
_LEFT_EYE_TOP = 159
_LEFT_EYE_BOTTOM = 145

_RIGHT_EYE_OUTER = 263
_RIGHT_EYE_INNER = 362
_RIGHT_EYE_TOP = 386
_RIGHT_EYE_BOTTOM = 374

# Classification thresholds
_H_CENTER_LOW = 0.35
_H_CENTER_HIGH = 0.65
_V_CENTER_LOW = 0.30
_V_CENTER_HIGH = 0.70


def _compute_eye_ratios(
    landmarks: list[Landmark],
    iris_idx: int,
    outer_idx: int,
    inner_idx: int,
    top_idx: int,
    bottom_idx: int,
) -> tuple[float, float]:
    """Compute horizontal and vertical iris position ratios for one eye.

    Returns (horizontal_ratio, vertical_ratio) each in [0, 1].
    """
    iris = landmarks[iris_idx]
    outer = landmarks[outer_idx]
    inner = landmarks[inner_idx]
    top = landmarks[top_idx]
    bottom = landmarks[bottom_idx]

    h_span = inner.x - outer.x
    h_ratio = (iris.x - outer.x) / h_span if abs(h_span) > 1e-6 else 0.5
    h_ratio = min(max(h_ratio, 0.0), 1.0)

    v_span = bottom.y - top.y
    v_ratio = (iris.y - top.y) / v_span if abs(v_span) > 1e-6 else 0.5
    v_ratio = min(max(v_ratio, 0.0), 1.0)

    return h_ratio, v_ratio


def _classify(h_ratio: float, v_ratio: float) -> GazeDirection:
    """Classify gaze direction from combined ratios."""
    # Vertical takes priority only if strong signal
    if v_ratio < _V_CENTER_LOW:
        return GazeDirection.UP
    if v_ratio > _V_CENTER_HIGH:
        return GazeDirection.DOWN

    if h_ratio < _H_CENTER_LOW:
        return GazeDirection.LEFT
    if h_ratio > _H_CENTER_HIGH:
        return GazeDirection.RIGHT

    return GazeDirection.CENTER


class GazeEstimator:
    """Classifies gaze direction from iris landmarks.

    Requires 478 landmarks (iris landmarks present).
    """

    def update(self, face: FaceResult) -> GazeResult | None:
        """Classify gaze direction. Returns None if no iris landmarks."""
        if not face.has_iris:
            return None

        lms = face.landmarks

        lh, lv = _compute_eye_ratios(
            lms,
            _LEFT_IRIS_CENTER,
            _LEFT_EYE_OUTER,
            _LEFT_EYE_INNER,
            _LEFT_EYE_TOP,
            _LEFT_EYE_BOTTOM,
        )

        rh, rv = _compute_eye_ratios(
            lms,
            _RIGHT_IRIS_CENTER,
            _RIGHT_EYE_OUTER,
            _RIGHT_EYE_INNER,
            _RIGHT_EYE_TOP,
            _RIGHT_EYE_BOTTOM,
        )

        h_ratio = (lh + rh) / 2.0
        v_ratio = (lv + rv) / 2.0
        direction = _classify(h_ratio, v_ratio)

        return GazeResult(
            direction=direction,
            horizontal_ratio=round(h_ratio, 4),
            vertical_ratio=round(v_ratio, 4),
        )
