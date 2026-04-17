"""Tests for head pose estimation."""

from dms.estimator.head_pose import HeadPoseEstimator
from dms.perception.schemas import FaceResult, Landmark


class TestHeadPoseEstimator:
    def test_returns_result_with_enough_landmarks(self) -> None:
        est = HeadPoseEstimator()
        # Create 468 landmarks with the 6 solvePnP points in reasonable positions
        lms = [Landmark(x=0.5, y=0.5, z=0.0)] * 468

        # Place key points in a roughly centered forward-facing arrangement
        lms[1] = Landmark(x=0.5, y=0.47, z=0.0)  # nose tip
        lms[152] = Landmark(x=0.5, y=0.75, z=0.0)  # chin
        lms[33] = Landmark(x=0.38, y=0.38, z=0.0)  # left eye
        lms[263] = Landmark(x=0.62, y=0.38, z=0.0)  # right eye
        lms[61] = Landmark(x=0.42, y=0.62, z=0.0)  # left mouth
        lms[291] = Landmark(x=0.58, y=0.62, z=0.0)  # right mouth

        face = FaceResult(face_detected=True, landmarks=lms)
        result = est.update(face, frame_w=640, frame_h=480)
        assert result is not None
        # Forward-facing should have moderate angles
        assert abs(result.yaw) < 45
        assert abs(result.pitch) < 45

    def test_returns_none_for_insufficient_landmarks(self) -> None:
        est = HeadPoseEstimator()
        face = FaceResult(
            face_detected=True,
            landmarks=[Landmark(x=0.5, y=0.5, z=0.0)] * 100,
        )
        assert est.update(face, 640, 480) is None
