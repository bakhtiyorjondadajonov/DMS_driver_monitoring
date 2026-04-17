"""Eye Aspect Ratio (EAR) computation with 5-frame median filter."""

from __future__ import annotations

import math
from collections import deque
from statistics import median

from dms.estimator.schemas import EarResult
from dms.perception.schemas import FaceResult, Landmark

# MediaPipe landmark indices for 6-point EAR formula
# EAR = (||p2-p6|| + ||p3-p5||) / (2 * ||p1-p4||)
_LEFT_EYE = {"p1": 33, "p2": 160, "p3": 158, "p4": 133, "p5": 153, "p6": 144}
_RIGHT_EYE = {"p1": 362, "p2": 385, "p3": 387, "p4": 263, "p5": 373, "p6": 380}

_FILTER_SIZE = 5


def _dist(a: Landmark, b: Landmark) -> float:
    """2D Euclidean distance between two normalized landmarks."""
    return math.sqrt((a.x - b.x) ** 2 + (a.y - b.y) ** 2)


def _compute_ear(landmarks: list[Landmark], indices: dict[str, int]) -> float:
    """Compute EAR for one eye using 6 landmark points."""
    p1 = landmarks[indices["p1"]]
    p2 = landmarks[indices["p2"]]
    p3 = landmarks[indices["p3"]]
    p4 = landmarks[indices["p4"]]
    p5 = landmarks[indices["p5"]]
    p6 = landmarks[indices["p6"]]

    vertical_1 = _dist(p2, p6)
    vertical_2 = _dist(p3, p5)
    horizontal = _dist(p1, p4)

    if horizontal < 1e-6:
        return 0.0

    return (vertical_1 + vertical_2) / (2.0 * horizontal)


class EarEstimator:
    """Computes EAR per frame with a 5-frame median filter.

    Usage:
        estimator = EarEstimator()
        result = estimator.update(face_result)
    """

    def __init__(self, filter_size: int = _FILTER_SIZE) -> None:
        self._buffer: deque[float] = deque(maxlen=filter_size)

    def reset(self) -> None:
        """Clear the median filter buffer."""
        self._buffer.clear()

    def update(self, face: FaceResult) -> EarResult | None:
        """Compute EAR from face landmarks.

        Returns None if insufficient landmarks (<468).
        """
        if face.landmark_count < 468:
            return None

        lms = face.landmarks
        left_ear = _compute_ear(lms, _LEFT_EYE)
        right_ear = _compute_ear(lms, _RIGHT_EYE)
        avg = (left_ear + right_ear) / 2.0

        self._buffer.append(avg)
        filtered = median(self._buffer)

        return EarResult(
            left=round(left_ear, 4),
            right=round(right_ear, 4),
            average=round(avg, 4),
            filtered=round(filtered, 4),
        )
