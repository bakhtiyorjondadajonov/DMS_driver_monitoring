"""Tests for perception Pydantic schemas."""

import pytest

from dms.perception.schemas import FaceResult, FaceRole, FrameResult, Landmark


class TestLandmark:
    def test_create(self) -> None:
        lm = Landmark(x=0.5, y=0.3, z=0.1)
        assert lm.x == 0.5
        assert lm.y == 0.3
        assert lm.z == 0.1

    def test_frozen(self) -> None:
        lm = Landmark(x=0.5, y=0.3, z=0.1)
        with pytest.raises(Exception):  # noqa: B017
            lm.x = 0.9  # type: ignore[misc]


class TestFaceResult:
    def test_defaults(self) -> None:
        face = FaceResult(face_detected=True)
        assert face.role == FaceRole.UNKNOWN
        assert face.landmarks == []
        assert face.landmark_count == 0
        assert face.has_iris is False

    def test_has_iris_with_478_landmarks(self) -> None:
        landmarks = [Landmark(x=0.0, y=0.0, z=0.0) for _ in range(478)]
        face = FaceResult(face_detected=True, landmarks=landmarks)
        assert face.has_iris is True
        assert face.landmark_count == 478

    def test_has_iris_with_468_landmarks(self) -> None:
        landmarks = [Landmark(x=0.0, y=0.0, z=0.0) for _ in range(468)]
        face = FaceResult(face_detected=True, landmarks=landmarks)
        assert face.has_iris is False

    def test_frozen(self) -> None:
        face = FaceResult(face_detected=True)
        with pytest.raises(Exception):  # noqa: B017
            face.role = FaceRole.DRIVER  # type: ignore[misc]


class TestFrameResult:
    def test_empty(self) -> None:
        result = FrameResult()
        assert result.faces == []
        assert result.driver is None
        assert result.passenger is None

    def test_driver_property(self) -> None:
        driver = FaceResult(face_detected=True, role=FaceRole.DRIVER)
        passenger = FaceResult(face_detected=True, role=FaceRole.PASSENGER)
        result = FrameResult(faces=[driver, passenger], frame_seq=1)
        assert result.driver is driver
        assert result.passenger is passenger

    def test_no_driver(self) -> None:
        unknown = FaceResult(face_detected=True, role=FaceRole.UNKNOWN)
        result = FrameResult(faces=[unknown])
        assert result.driver is None
        assert result.passenger is None
