"""Tests for gaze direction classification."""

from dms.estimator.gaze import GazeEstimator
from dms.estimator.schemas import GazeDirection
from dms.perception.schemas import FaceResult, Landmark


def _make_face_with_iris(
    iris_h: float = 0.5,
    iris_v: float = 0.5,
) -> FaceResult:
    """Create a 478-landmark FaceResult with controlled iris position.

    iris_h: 0.0=outer corner, 1.0=inner corner (per eye)
    iris_v: 0.0=top, 1.0=bottom
    """
    lms = [Landmark(x=0.5, y=0.5, z=0.0)] * 478

    # Left eye corners: outer=33, inner=133, top=159, bottom=145
    left_outer_x, left_inner_x = 0.3, 0.4
    left_top_y, left_bottom_y = 0.45, 0.55

    lms[33] = Landmark(x=left_outer_x, y=0.5, z=0.0)
    lms[133] = Landmark(x=left_inner_x, y=0.5, z=0.0)
    lms[159] = Landmark(x=0.35, y=left_top_y, z=0.0)
    lms[145] = Landmark(x=0.35, y=left_bottom_y, z=0.0)

    # Left iris center (473) positioned by ratio
    left_iris_x = left_outer_x + iris_h * (left_inner_x - left_outer_x)
    left_iris_y = left_top_y + iris_v * (left_bottom_y - left_top_y)
    lms[473] = Landmark(x=left_iris_x, y=left_iris_y, z=0.0)

    # Right eye corners: outer=263, inner=362, top=386, bottom=374
    right_outer_x, right_inner_x = 0.6, 0.7
    right_top_y, right_bottom_y = 0.45, 0.55

    lms[263] = Landmark(x=right_outer_x, y=0.5, z=0.0)
    lms[362] = Landmark(x=right_inner_x, y=0.5, z=0.0)
    lms[386] = Landmark(x=0.65, y=right_top_y, z=0.0)
    lms[374] = Landmark(x=0.65, y=right_bottom_y, z=0.0)

    # Right iris center (468)
    right_iris_x = right_outer_x + iris_h * (right_inner_x - right_outer_x)
    right_iris_y = right_top_y + iris_v * (right_bottom_y - right_top_y)
    lms[468] = Landmark(x=right_iris_x, y=right_iris_y, z=0.0)

    return FaceResult(face_detected=True, landmarks=lms)


class TestGazeEstimator:
    def test_center_gaze(self) -> None:
        est = GazeEstimator()
        face = _make_face_with_iris(iris_h=0.5, iris_v=0.5)
        result = est.update(face)
        assert result is not None
        assert result.direction == GazeDirection.CENTER

    def test_left_gaze(self) -> None:
        est = GazeEstimator()
        face = _make_face_with_iris(iris_h=0.1, iris_v=0.5)
        result = est.update(face)
        assert result is not None
        assert result.direction == GazeDirection.LEFT

    def test_right_gaze(self) -> None:
        est = GazeEstimator()
        face = _make_face_with_iris(iris_h=0.9, iris_v=0.5)
        result = est.update(face)
        assert result is not None
        assert result.direction == GazeDirection.RIGHT

    def test_up_gaze(self) -> None:
        est = GazeEstimator()
        face = _make_face_with_iris(iris_h=0.5, iris_v=0.1)
        result = est.update(face)
        assert result is not None
        assert result.direction == GazeDirection.UP

    def test_down_gaze(self) -> None:
        est = GazeEstimator()
        face = _make_face_with_iris(iris_h=0.5, iris_v=0.9)
        result = est.update(face)
        assert result is not None
        assert result.direction == GazeDirection.DOWN

    def test_none_without_iris(self) -> None:
        est = GazeEstimator()
        face = FaceResult(
            face_detected=True,
            landmarks=[Landmark(x=0.5, y=0.5, z=0.0)] * 468,
        )
        assert est.update(face) is None
