"""Gaze direction classification from iris landmarks."""

from __future__ import annotations

from dms.estimator.schemas import GazeDirection, GazeResult
from dms.perception.schemas import FaceResult, Landmark

# Right eye (subject's right): 33=leftmost, 133=rightmost corner
_RIGHT_EYE_LEFT = 33
_RIGHT_EYE_RIGHT = 133
_RIGHT_EYE_TOP = 159
_RIGHT_EYE_BOTTOM = 145
_RIGHT_IRIS_INDICES = [468, 469, 470, 471, 472]  # use centroid of all 5

# Left eye (subject's left): 362=leftmost, 263=rightmost corner
_LEFT_EYE_LEFT = 362
_LEFT_EYE_RIGHT = 263
_LEFT_EYE_TOP = 386
_LEFT_EYE_BOTTOM = 374
_LEFT_IRIS_INDICES = [473, 474, 475, 476, 477]  # use centroid of all 5

# Classification thresholds — wider center band for robustness
_H_CENTER_LOW = 0.30
_H_CENTER_HIGH = 0.70
_V_CENTER_LOW = 0.25
_V_CENTER_HIGH = 0.75


def _iris_centroid(landmarks: list[Landmark], indices: list[int]) -> Landmark:
    """Compute centroid of iris landmarks for robustness."""
    xs = [landmarks[i].x for i in indices]
    ys = [landmarks[i].y for i in indices]
    return Landmark(x=sum(xs) / len(xs), y=sum(ys) / len(ys), z=0.0)


def _eye_iris_ratio(
    landmarks: list[Landmark],
    iris_indices: list[int],
    left_idx: int,
    right_idx: int,
    top_idx: int,
    bottom_idx: int,
) -> tuple[float, float]:
    """Compute iris position as ratio within eye bounding box.

    Returns (h_ratio, v_ratio):
        h_ratio: 0.0 = left corner, 1.0 = right corner
        v_ratio: 0.0 = top, 1.0 = bottom
    """
    iris = _iris_centroid(landmarks, iris_indices)
    left = landmarks[left_idx]
    right = landmarks[right_idx]
    top = landmarks[top_idx]
    bottom = landmarks[bottom_idx]

    h_span = right.x - left.x
    h_ratio = (iris.x - left.x) / h_span if abs(h_span) > 1e-6 else 0.5
    h_ratio = min(max(h_ratio, 0.0), 1.0)

    v_span = bottom.y - top.y
    v_ratio = (iris.y - top.y) / v_span if abs(v_span) > 1e-6 else 0.5
    v_ratio = min(max(v_ratio, 0.0), 1.0)

    return h_ratio, v_ratio


def _classify(h_ratio: float, v_ratio: float) -> GazeDirection:
    """Classify gaze direction.

    h_ratio: 0 = looking right (subject), 1 = looking left (subject)
    This is because the frame's x-axis goes left-to-right (viewer perspective),
    so when iris is at left corner (h=0), the subject is looking to their right.
    We invert to match the subject's perspective.
    """
    # Vertical takes priority only if strong signal
    if v_ratio < _V_CENTER_LOW:
        return GazeDirection.UP
    if v_ratio > _V_CENTER_HIGH:
        return GazeDirection.DOWN

    # Horizontal: for both eyes, low h_ratio = iris near left of frame = subject looking right
    if h_ratio < _H_CENTER_LOW:
        return GazeDirection.RIGHT
    if h_ratio > _H_CENTER_HIGH:
        return GazeDirection.LEFT

    return GazeDirection.CENTER


class GazeEstimator:
    """Classifies gaze direction from iris landmarks."""

    def update(self, face: FaceResult) -> GazeResult | None:
        """Classify gaze direction. Returns None if no iris landmarks."""
        if not face.has_iris:
            return None

        lms = face.landmarks

        rh, rv = _eye_iris_ratio(
            lms,
            _RIGHT_IRIS_INDICES,
            _RIGHT_EYE_LEFT,
            _RIGHT_EYE_RIGHT,
            _RIGHT_EYE_TOP,
            _RIGHT_EYE_BOTTOM,
        )

        lh, lv = _eye_iris_ratio(
            lms,
            _LEFT_IRIS_INDICES,
            _LEFT_EYE_LEFT,
            _LEFT_EYE_RIGHT,
            _LEFT_EYE_TOP,
            _LEFT_EYE_BOTTOM,
        )

        h_ratio = (lh + rh) / 2.0
        v_ratio = (lv + rv) / 2.0
        direction = _classify(h_ratio, v_ratio)

        return GazeResult(
            direction=direction,
            horizontal_ratio=round(h_ratio, 4),
            vertical_ratio=round(v_ratio, 4),
        )
