"""Tests for driver/passenger face assignment logic."""

from dms.perception.face_assignment import assign_roles
from dms.perception.schemas import FaceResult, FaceRole


def _make_face(center_x: float) -> FaceResult:
    """Create a minimal FaceResult at a given horizontal position."""
    return FaceResult(face_detected=True, bbox_center_x=center_x)


class TestAssignRoles:
    def test_zero_faces(self) -> None:
        assert assign_roles([]) == []

    def test_one_face_is_driver(self) -> None:
        faces = [_make_face(0.5)]
        result = assign_roles(faces)
        assert len(result) == 1
        assert result[0].role == FaceRole.DRIVER

    def test_two_faces_leftmost_is_driver(self) -> None:
        faces = [_make_face(0.7), _make_face(0.3)]
        result = assign_roles(faces)
        assert len(result) == 2
        assert result[0].role == FaceRole.DRIVER
        assert result[0].bbox_center_x == 0.3
        assert result[1].role == FaceRole.PASSENGER
        assert result[1].bbox_center_x == 0.7

    def test_two_faces_passenger_disabled(self) -> None:
        faces = [_make_face(0.3), _make_face(0.7)]
        result = assign_roles(faces, enable_passenger=False)
        assert len(result) == 2
        assert result[0].role == FaceRole.DRIVER
        assert result[1].role == FaceRole.UNKNOWN

    def test_three_faces(self) -> None:
        faces = [_make_face(0.2), _make_face(0.8), _make_face(0.5)]
        result = assign_roles(faces)
        assert len(result) == 3
        assert result[0].role == FaceRole.DRIVER
        assert result[0].bbox_center_x == 0.2
        assert result[1].role == FaceRole.PASSENGER
        assert result[1].bbox_center_x == 0.5
        assert result[2].role == FaceRole.UNKNOWN
        assert result[2].bbox_center_x == 0.8

    def test_skips_undetected_faces(self) -> None:
        detected = FaceResult(face_detected=True, bbox_center_x=0.5)
        not_detected = FaceResult(face_detected=False, bbox_center_x=0.1)
        result = assign_roles([not_detected, detected])
        assert len(result) == 1
        assert result[0].role == FaceRole.DRIVER
