"""Tests for EAR computation and median filter."""

from dms.estimator.ear import EarEstimator
from dms.perception.schemas import FaceResult, Landmark


def _make_face(left_v_gap: float = 0.06, right_v_gap: float = 0.06) -> FaceResult:
    """Create a 468-landmark FaceResult with controlled eye geometry.

    The EAR formula is: (v1 + v2) / (2 * h)
    We set horizontal distance = 0.1 and vertical distances = v_gap.
    So EAR ≈ (v_gap + v_gap) / (2 * 0.1) = v_gap / 0.1
    """
    lms = [Landmark(x=0.5, y=0.5, z=0.0)] * 468

    # Left eye: p1=33, p2=160, p3=158, p4=133, p5=153, p6=144
    h = 0.1
    lms[33] = Landmark(x=0.3, y=0.5, z=0.0)  # p1 (outer)
    lms[133] = Landmark(x=0.3 + h, y=0.5, z=0.0)  # p4 (inner)
    lms[160] = Landmark(x=0.35, y=0.5 - left_v_gap, z=0.0)  # p2 (top)
    lms[144] = Landmark(x=0.35, y=0.5 + left_v_gap, z=0.0)  # p6 (bottom)
    lms[158] = Landmark(x=0.35, y=0.5 - left_v_gap, z=0.0)  # p3 (top)
    lms[153] = Landmark(x=0.35, y=0.5 + left_v_gap, z=0.0)  # p5 (bottom)

    # Right eye: p1=362, p2=385, p3=387, p4=263, p5=373, p6=380
    lms[362] = Landmark(x=0.6, y=0.5, z=0.0)
    lms[263] = Landmark(x=0.6 + h, y=0.5, z=0.0)
    lms[385] = Landmark(x=0.65, y=0.5 - right_v_gap, z=0.0)
    lms[380] = Landmark(x=0.65, y=0.5 + right_v_gap, z=0.0)
    lms[387] = Landmark(x=0.65, y=0.5 - right_v_gap, z=0.0)
    lms[373] = Landmark(x=0.65, y=0.5 + right_v_gap, z=0.0)

    return FaceResult(face_detected=True, landmarks=lms)


class TestEarEstimator:
    def test_open_eyes(self) -> None:
        est = EarEstimator()
        face = _make_face(left_v_gap=0.03, right_v_gap=0.03)
        result = est.update(face)
        assert result is not None
        # EAR = (0.06 + 0.06) / (2 * 0.1) = 0.6 — but with 2D distance
        assert result.average > 0.2
        assert result.filtered > 0.2

    def test_closed_eyes(self) -> None:
        est = EarEstimator()
        face = _make_face(left_v_gap=0.001, right_v_gap=0.001)
        result = est.update(face)
        assert result is not None
        assert result.average < 0.1
        assert result.filtered < 0.1

    def test_median_filter_smoothing(self) -> None:
        est = EarEstimator(filter_size=5)
        open_face = _make_face(left_v_gap=0.03, right_v_gap=0.03)

        # Feed 5 open-eye frames
        for _ in range(5):
            result = est.update(open_face)

        assert result is not None
        baseline = result.filtered

        # One spike (closed eyes) shouldn't change the median much
        closed_face = _make_face(left_v_gap=0.001, right_v_gap=0.001)
        result = est.update(closed_face)
        assert result is not None
        # Median of 4 high + 1 low should still be close to baseline
        assert result.filtered > baseline * 0.5

    def test_reset_clears_buffer(self) -> None:
        est = EarEstimator()
        face = _make_face()
        est.update(face)
        est.update(face)
        est.reset()
        result = est.update(face)
        assert result is not None
        # After reset, only 1 value in buffer, so filtered == average
        assert result.filtered == result.average

    def test_none_for_insufficient_landmarks(self) -> None:
        est = EarEstimator()
        face = FaceResult(
            face_detected=True, landmarks=[Landmark(x=0, y=0, z=0)] * 100
        )
        assert est.update(face) is None
