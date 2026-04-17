"""Tests for head pose estimation."""

import math

from dms.estimator.head_pose import HeadPoseEstimator
from dms.perception.schemas import FaceResult, Landmark


def _identity_matrix() -> list[list[float]]:
    """4x4 identity matrix (forward-facing, no rotation)."""
    return [
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 0.0, 0.0],
        [0.0, 0.0, 1.0, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]


def _rotated_y_matrix(angle_deg: float) -> list[list[float]]:
    """4x4 matrix with rotation around Y axis (yaw)."""
    a = math.radians(angle_deg)
    return [
        [math.cos(a), 0.0, math.sin(a), 0.0],
        [0.0, 1.0, 0.0, 0.0],
        [-math.sin(a), 0.0, math.cos(a), 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]


class TestHeadPoseEstimator:
    def test_forward_facing_near_zero(self) -> None:
        est = HeadPoseEstimator()
        face = FaceResult(
            face_detected=True,
            landmarks=[Landmark(x=0.5, y=0.5, z=0.0)] * 468,
            transformation_matrix=_identity_matrix(),
        )
        result = est.update(face)
        assert result is not None
        assert abs(result.yaw) < 1.0
        assert abs(result.pitch) < 1.0
        assert abs(result.roll) < 1.0

    def test_returns_none_without_matrix(self) -> None:
        est = HeadPoseEstimator()
        face = FaceResult(
            face_detected=True,
            landmarks=[Landmark(x=0.5, y=0.5, z=0.0)] * 468,
            transformation_matrix=None,
        )
        assert est.update(face) is None

    def test_rotation_produces_nonzero_angles(self) -> None:
        est = HeadPoseEstimator()
        face = FaceResult(
            face_detected=True,
            landmarks=[Landmark(x=0.5, y=0.5, z=0.0)] * 468,
            transformation_matrix=_rotated_y_matrix(30.0),
        )
        result = est.update(face)
        assert result is not None
        # At least one angle should be significantly non-zero
        assert abs(result.yaw) > 5 or abs(result.pitch) > 5 or abs(result.roll) > 5
