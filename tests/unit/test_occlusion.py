"""Tests for eye occlusion (sunglasses) detection."""

from dms.estimator.occlusion import OcclusionDetector
from dms.perception.schemas import FaceResult, Landmark


def _face(with_iris: bool) -> FaceResult:
    """Create a FaceResult with or without iris landmarks."""
    count = 478 if with_iris else 468
    return FaceResult(
        face_detected=True,
        landmarks=[Landmark(x=0.5, y=0.5, z=0.0)] * count,
    )


class TestOcclusionDetector:
    def test_clear_with_iris_present(self) -> None:
        det = OcclusionDetector(window_size=10)
        for _ in range(20):
            det.update(_face(with_iris=True))
        assert not det.is_occluded

    def test_occluded_with_iris_absent(self) -> None:
        det = OcclusionDetector(window_size=10, occluded_threshold=0.80)
        for _ in range(20):
            det.update(_face(with_iris=False))
        assert det.is_occluded

    def test_hysteresis_prevents_flapping(self) -> None:
        det = OcclusionDetector(window_size=10, occluded_threshold=0.80, clear_threshold=0.80)
        # Fill with absent → occluded
        for _ in range(15):
            det.update(_face(with_iris=False))
        assert det.is_occluded

        # Add 2 present frames — not enough to clear (need 80% = 8 of 10)
        for _ in range(2):
            det.update(_face(with_iris=True))
        assert det.is_occluded  # still occluded

    def test_recovery_after_sustained_clear(self) -> None:
        det = OcclusionDetector(window_size=10, occluded_threshold=0.80, clear_threshold=0.80)
        # Trigger occlusion
        for _ in range(15):
            det.update(_face(with_iris=False))
        assert det.is_occluded

        # Sustained iris present → should clear
        for _ in range(15):
            det.update(_face(with_iris=True))
        assert not det.is_occluded

    def test_no_trigger_on_partial_buffer(self) -> None:
        det = OcclusionDetector(window_size=15)
        # Only 5 frames (buffer not full yet)
        for _ in range(5):
            det.update(_face(with_iris=False))
        assert not det.is_occluded  # won't flip until buffer is full

    def test_mixed_below_threshold(self) -> None:
        det = OcclusionDetector(window_size=10, occluded_threshold=0.80)
        # 7 absent + 3 present = 70% absent (below 80% threshold)
        for _ in range(7):
            det.update(_face(with_iris=False))
        for _ in range(3):
            det.update(_face(with_iris=True))
        assert not det.is_occluded

    def test_reset(self) -> None:
        det = OcclusionDetector(window_size=10)
        for _ in range(15):
            det.update(_face(with_iris=False))
        assert det.is_occluded
        det.reset()
        assert not det.is_occluded
