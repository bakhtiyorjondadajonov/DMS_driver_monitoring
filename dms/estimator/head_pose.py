"""Head pose estimation via OpenCV solvePnP."""

from __future__ import annotations

import math

import cv2
import numpy as np

from dms.estimator.schemas import HeadPoseResult
from dms.perception.schemas import FaceResult

# 6 reference 3D model points (generic face, arbitrary units)
_MODEL_POINTS = np.array(
    [
        [0.0, 0.0, 0.0],  # Nose tip
        [0.0, -330.0, -65.0],  # Chin
        [-225.0, 170.0, -135.0],  # Left eye outer corner
        [225.0, 170.0, -135.0],  # Right eye outer corner
        [-150.0, -150.0, -125.0],  # Left mouth corner
        [150.0, -150.0, -125.0],  # Right mouth corner
    ],
    dtype=np.float64,
)

# Corresponding MediaPipe landmark indices
_LANDMARK_INDICES = [1, 152, 33, 263, 61, 291]

# Minimum required landmark index
_MIN_LANDMARKS = max(_LANDMARK_INDICES) + 1  # 292


def _get_camera_matrix(frame_w: int, frame_h: int) -> np.ndarray:
    """Build approximate camera intrinsic matrix from frame dimensions."""
    focal_length = float(frame_w)
    center = (frame_w / 2.0, frame_h / 2.0)
    return np.array(
        [
            [focal_length, 0, center[0]],
            [0, focal_length, center[1]],
            [0, 0, 1],
        ],
        dtype=np.float64,
    )


def _rotation_to_euler(rvec: np.ndarray) -> tuple[float, float, float]:
    """Convert Rodrigues rotation vector to yaw, pitch, roll in degrees."""
    rmat, _ = cv2.Rodrigues(rvec)

    sy = math.sqrt(rmat[0, 0] ** 2 + rmat[1, 0] ** 2)

    if sy > 1e-6:
        pitch = math.atan2(-rmat[2, 0], sy)
        yaw = math.atan2(rmat[1, 0], rmat[0, 0])
        roll = math.atan2(rmat[2, 1], rmat[2, 2])
    else:
        pitch = math.atan2(-rmat[2, 0], sy)
        yaw = math.atan2(-rmat[1, 2], rmat[1, 1])
        roll = 0.0

    return math.degrees(yaw), math.degrees(pitch), math.degrees(roll)


class HeadPoseEstimator:
    """Estimates head yaw/pitch/roll using OpenCV solvePnP."""

    def __init__(self) -> None:
        self._camera_matrix: np.ndarray | None = None
        self._dist_coeffs = np.zeros((4, 1), dtype=np.float64)
        self._frame_size: tuple[int, int] = (0, 0)

    def update(
        self,
        face: FaceResult,
        frame_w: int,
        frame_h: int,
    ) -> HeadPoseResult | None:
        """Estimate head pose from face landmarks.

        Returns None if insufficient landmarks or solvePnP fails.
        """
        if face.landmark_count < _MIN_LANDMARKS:
            return None

        if (frame_w, frame_h) != self._frame_size:
            self._camera_matrix = _get_camera_matrix(frame_w, frame_h)
            self._frame_size = (frame_w, frame_h)

        lms = face.landmarks
        image_points = np.array(
            [[lms[idx].x * frame_w, lms[idx].y * frame_h] for idx in _LANDMARK_INDICES],
            dtype=np.float64,
        )

        success, rvec, _tvec = cv2.solvePnP(
            _MODEL_POINTS,
            image_points,
            self._camera_matrix,
            self._dist_coeffs,
            flags=cv2.SOLVEPNP_ITERATIVE,
        )

        if not success:
            return None

        yaw, pitch, roll = _rotation_to_euler(rvec)

        return HeadPoseResult(
            yaw=round(yaw, 2),
            pitch=round(pitch, 2),
            roll=round(roll, 2),
        )
