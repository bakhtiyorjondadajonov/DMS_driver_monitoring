"""Head pose estimation from MediaPipe's facial transformation matrix.

Uses the 4x4 transformation matrix from FaceLandmarker which is computed
via Procrustes analysis on all 468 landmarks against Google's canonical
face model. This is more accurate than solvePnP with 6 points because
it uses all landmarks and the correct 3D model.

Reference: https://developers.googleblog.com/mediapipe-3d-face-transform/
"""

from __future__ import annotations

import math

import numpy as np

from dms.estimator.schemas import HeadPoseResult
from dms.perception.schemas import FaceResult


def _rotation_matrix_to_euler(rmat: np.ndarray) -> tuple[float, float, float]:
    """Extract yaw, pitch, roll from a 3x3 rotation matrix.

    Uses Tait-Bryan ZYX convention:
    - Yaw (Z): head turning left/right. Positive = right.
    - Pitch (X): head tilting up/down. Positive = down.
    - Roll (Y): head tilting sideways. Positive = right shoulder.

    MediaPipe uses an OpenGL-like coordinate system, so we adjust
    the sign conventions to match intuitive driver monitoring directions.
    """
    sy = math.sqrt(rmat[0, 0] ** 2 + rmat[1, 0] ** 2)

    if sy > 1e-6:
        x = math.atan2(rmat[2, 1], rmat[2, 2])
        y = math.atan2(-rmat[2, 0], sy)
        z = math.atan2(rmat[1, 0], rmat[0, 0])
    else:
        x = math.atan2(-rmat[1, 2], rmat[1, 1])
        y = math.atan2(-rmat[2, 0], sy)
        z = 0.0

    # Map to driver monitoring conventions:
    # yaw = z rotation, pitch = x rotation, roll = y rotation
    yaw = math.degrees(z)
    pitch = math.degrees(x)
    roll = math.degrees(y)

    return yaw, pitch, roll


class HeadPoseEstimator:
    """Estimates head yaw/pitch/roll from MediaPipe's transformation matrix."""

    def update(
        self,
        face: FaceResult,
        frame_w: int = 0,
        frame_h: int = 0,
    ) -> HeadPoseResult | None:
        """Extract head pose from the facial transformation matrix.

        Args:
            face: FaceResult with transformation_matrix from MediaPipe.
            frame_w: Frame width (unused, kept for API compatibility).
            frame_h: Frame height (unused, kept for API compatibility).

        Returns:
            HeadPoseResult with yaw/pitch/roll in degrees, or None
            if no transformation matrix is available.
        """
        if face.transformation_matrix is None:
            return None

        mat = np.array(face.transformation_matrix)
        if mat.shape != (4, 4):
            return None

        rmat = mat[:3, :3]

        yaw, pitch, roll = _rotation_matrix_to_euler(rmat)

        return HeadPoseResult(
            yaw=round(yaw, 2),
            pitch=round(pitch, 2),
            roll=round(roll, 2),
        )
