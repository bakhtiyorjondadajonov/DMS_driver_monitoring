"""Tests for liveness detection."""

from dms.identity.liveness import LivenessDetector


class TestLivenessDetector:
    def test_live_with_blink_and_movement(self) -> None:
        det = LivenessDetector()
        det.feed_blink(timestamp_s=1.0)
        for i in range(30):
            det.feed_head_pose(yaw=i * 0.5, pitch=i * 0.3)
            det.feed_z_value(0.5 + i * 0.001)
        assert det.check(timestamp_s=2.0) is True

    def test_no_blink_no_movement_fails(self) -> None:
        det = LivenessDetector()
        # No blinks, no head movement, no z-variance (like a photo)
        for _ in range(50):
            det.feed_head_pose(yaw=0.0, pitch=0.0)
            det.feed_z_value(0.5)
        result = det.check(timestamp_s=10.0)
        assert result is False

    def test_embedding_consistency_detects_photo(self) -> None:
        det = LivenessDetector(embedding_variance_threshold=0.01)
        # Photo: near-zero embedding differences
        for _ in range(15):
            det.feed_embedding_diff(0.001)
        # Even if Stage A is inconclusive, Stage C catches it
        for _ in range(50):
            det.feed_head_pose(yaw=0.0, pitch=0.0)
            det.feed_z_value(0.5)
        result = det.check(timestamp_s=10.0)
        assert result is False

    def test_reset_clears_state(self) -> None:
        det = LivenessDetector()
        det.feed_blink(1.0)
        det.reset()
        assert det.is_live is None
