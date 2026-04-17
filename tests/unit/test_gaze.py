"""Tests for gaze direction classification."""

from dms.estimator.gaze import GazeEstimator
from dms.estimator.schemas import GazeDirection
from dms.perception.schemas import FaceResult, Landmark


def _make_face_with_iris(
    iris_h: float = 0.5,
    iris_v: float = 0.5,
) -> FaceResult:
    """Create a 478-landmark FaceResult with controlled iris position.

    iris_h: 0.0=left corner, 1.0=right corner (in frame coordinates)
    iris_v: 0.0=top, 1.0=bottom
    """
    lms = [Landmark(x=0.5, y=0.5, z=0.0)] * 478

    # Right eye (subject's right): left=33, right=133, top=159, bottom=145
    r_left_x, r_right_x = 0.3, 0.4
    r_top_y, r_bottom_y = 0.45, 0.55
    lms[33] = Landmark(x=r_left_x, y=0.5, z=0.0)
    lms[133] = Landmark(x=r_right_x, y=0.5, z=0.0)
    lms[159] = Landmark(x=0.35, y=r_top_y, z=0.0)
    lms[145] = Landmark(x=0.35, y=r_bottom_y, z=0.0)

    # Right iris (5 points: 468-472) positioned by ratio
    r_iris_x = r_left_x + iris_h * (r_right_x - r_left_x)
    r_iris_y = r_top_y + iris_v * (r_bottom_y - r_top_y)
    for idx in range(468, 473):
        lms[idx] = Landmark(x=r_iris_x, y=r_iris_y, z=0.0)

    # Left eye (subject's left): left=362, right=263, top=386, bottom=374
    l_left_x, l_right_x = 0.6, 0.7
    l_top_y, l_bottom_y = 0.45, 0.55
    lms[362] = Landmark(x=l_left_x, y=0.5, z=0.0)
    lms[263] = Landmark(x=l_right_x, y=0.5, z=0.0)
    lms[386] = Landmark(x=0.65, y=l_top_y, z=0.0)
    lms[374] = Landmark(x=0.65, y=l_bottom_y, z=0.0)

    # Left iris (5 points: 473-477) positioned by ratio
    l_iris_x = l_left_x + iris_h * (l_right_x - l_left_x)
    l_iris_y = l_top_y + iris_v * (l_bottom_y - l_top_y)
    for idx in range(473, 478):
        lms[idx] = Landmark(x=l_iris_x, y=l_iris_y, z=0.0)

    return FaceResult(face_detected=True, landmarks=lms)


class TestGazeEstimator:
    def test_center_gaze(self) -> None:
        est = GazeEstimator()
        face = _make_face_with_iris(iris_h=0.5, iris_v=0.5)
        result = est.update(face)
        assert result is not None
        assert result.direction == GazeDirection.CENTER

    def test_left_gaze(self) -> None:
        """Low h_ratio (iris near left corner in frame) = subject looking right."""
        est = GazeEstimator()
        face = _make_face_with_iris(iris_h=0.1, iris_v=0.5)
        result = est.update(face)
        assert result is not None
        # iris at left of eye = subject looking right (per _classify)
        assert result.direction == GazeDirection.RIGHT

    def test_right_gaze(self) -> None:
        """High h_ratio (iris near right corner in frame) = subject looking left."""
        est = GazeEstimator()
        face = _make_face_with_iris(iris_h=0.9, iris_v=0.5)
        result = est.update(face)
        assert result is not None
        assert result.direction == GazeDirection.LEFT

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
