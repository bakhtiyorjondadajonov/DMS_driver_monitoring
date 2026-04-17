"""Tests for attention score computation."""

from dms.estimator.attention import compute_attention
from dms.estimator.schemas import (
    DriverState,
    EarResult,
    GazeDirection,
    GazeResult,
    HeadPoseResult,
)


def _ear(filtered: float = 0.30) -> EarResult:
    return EarResult(left=filtered, right=filtered, average=filtered, filtered=filtered)


def _gaze(direction: GazeDirection = GazeDirection.CENTER) -> GazeResult:
    h_map = {GazeDirection.CENTER: 0.5, GazeDirection.LEFT: 0.2}
    h = h_map.get(direction, 0.8)
    return GazeResult(direction=direction, horizontal_ratio=h, vertical_ratio=0.5)


def _head(yaw: float = 0.0, pitch: float = 0.0) -> HeadPoseResult:
    return HeadPoseResult(yaw=yaw, pitch=pitch, roll=0.0)


class TestAttentionScore:
    def test_full_attention(self) -> None:
        state = DriverState(
            ear=_ear(0.30), gaze=_gaze(), head_pose=_head(),
        )
        result = compute_attention(state)
        assert result.score >= 0.85

    def test_eyes_closed_drops_score(self) -> None:
        state = DriverState(
            ear=_ear(0.10), gaze=_gaze(), head_pose=_head(),
        )
        result = compute_attention(state)
        assert result.score < 0.75
        assert result.ear_component < 0.5

    def test_looking_away_drops_score(self) -> None:
        state = DriverState(
            ear=_ear(0.30),
            gaze=_gaze(GazeDirection.LEFT),
            head_pose=_head(),
        )
        result = compute_attention(state)
        assert result.score < 0.9
        assert result.gaze_component < 1.0

    def test_head_turned_drops_score(self) -> None:
        state = DriverState(
            ear=_ear(0.30), gaze=_gaze(), head_pose=_head(yaw=40.0),
        )
        result = compute_attention(state)
        assert result.score < 0.75
        assert result.head_pose_component < 0.5

    def test_missing_gaze_redistributes_weight(self) -> None:
        state = DriverState(
            ear=_ear(0.30), gaze=None, head_pose=_head(),
        )
        result = compute_attention(state)
        # Should still score high with remaining components
        assert result.score >= 0.8
        assert result.gaze_component == 0.0

    def test_all_none_returns_zero(self) -> None:
        state = DriverState()
        result = compute_attention(state)
        assert result.score == 0.0
