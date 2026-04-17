"""Tests for fatigue state machine."""

from dms.config import ThresholdConfig
from dms.estimator.schemas import (
    AttentionResult,
    DriverState,
    EarResult,
    GazeDirection,
    GazeResult,
    HeadPoseResult,
)
from dms.fatigue.schemas import SafetyState
from dms.fatigue.state_machine import FatigueStateMachine


def _ds(
    ear: float = 0.30,
    gaze: GazeDirection = GazeDirection.CENTER,
    yaw: float = 0.0,
    pitch: float = 0.0,
) -> DriverState:
    """Build a DriverState with controlled values."""
    return DriverState(
        ear=EarResult(left=ear, right=ear, average=ear, filtered=ear),
        gaze=GazeResult(direction=gaze, horizontal_ratio=0.5, vertical_ratio=0.5),
        head_pose=HeadPoseResult(yaw=yaw, pitch=pitch, roll=0.0),
        attention=AttentionResult(
            score=0.9, ear_component=1.0, gaze_component=1.0, head_pose_component=1.0,
        ),
    )


def _cfg(**overrides) -> ThresholdConfig:  # noqa: ANN003
    defaults = {
        "ear_open": 0.25,
        "ear_closed": 0.20,
        "drowsy_duration_s": 1.5,
        "microsleep_duration_s": 3.0,
        "fatigue_blink_rate": 25,
        "distraction_duration_s": 2.0,
        "gaze_yaw_limit_deg": 30.0,
        "head_yaw_limit_deg": 30.0,
        "head_pitch_limit_deg": 25.0,
    }
    defaults.update(overrides)
    return ThresholdConfig(**defaults)


class TestFatigueStateMachine:
    def test_starts_normal(self) -> None:
        sm = FatigueStateMachine(thresholds=_cfg())
        assert sm.current_state == SafetyState.NORMAL

    def test_drowsy_after_threshold(self) -> None:
        sm = FatigueStateMachine(thresholds=_cfg(drowsy_duration_s=1.0))
        closed = _ds(ear=0.15)

        # 0.9s — not yet drowsy
        for i in range(27):  # 27 frames at 30fps = 0.9s
            sm.update(closed, timestamp_s=i / 30.0)
        assert sm.current_state == SafetyState.NORMAL

        # Keep feeding until drowsy triggers (up to 2s)
        triggered_event = None
        for i in range(27, 61):
            evt = sm.update(closed, timestamp_s=i / 30.0)
            if evt is not None:
                triggered_event = evt
                break
        assert sm.current_state == SafetyState.DROWSY
        assert triggered_event is not None
        assert triggered_event.state == SafetyState.DROWSY
        assert triggered_event.trigger == "eyes_closed"

    def test_microsleep_after_threshold(self) -> None:
        sm = FatigueStateMachine(
            thresholds=_cfg(drowsy_duration_s=1.0, microsleep_duration_s=2.0),
        )
        closed = _ds(ear=0.15)

        # Run for 2.1 seconds
        for i in range(64):
            sm.update(closed, timestamp_s=i / 30.0)
        assert sm.current_state == SafetyState.MICROSLEEP

    def test_recovery_to_normal(self) -> None:
        sm = FatigueStateMachine(thresholds=_cfg(drowsy_duration_s=0.5))
        closed = _ds(ear=0.15)
        opened = _ds(ear=0.30)

        # Trigger drowsy
        for i in range(20):
            sm.update(closed, timestamp_s=i / 30.0)
        assert sm.current_state == SafetyState.DROWSY

        # Open eyes
        event = sm.update(opened, timestamp_s=1.0)
        assert sm.current_state == SafetyState.NORMAL
        assert event is not None
        assert event.state == SafetyState.NORMAL

    def test_distraction_from_gaze(self) -> None:
        sm = FatigueStateMachine(thresholds=_cfg(distraction_duration_s=1.0))
        looking_left = _ds(gaze=GazeDirection.LEFT)

        for i in range(35):
            sm.update(looking_left, timestamp_s=i / 30.0)
        assert sm.current_state == SafetyState.DISTRACTED

    def test_distraction_from_head_yaw(self) -> None:
        sm = FatigueStateMachine(
            thresholds=_cfg(distraction_duration_s=1.0, head_yaw_limit_deg=20.0),
        )
        head_turned = _ds(yaw=25.0)

        for i in range(35):
            sm.update(head_turned, timestamp_s=i / 30.0)
        assert sm.current_state == SafetyState.DISTRACTED

    def test_distraction_clears(self) -> None:
        sm = FatigueStateMachine(thresholds=_cfg(distraction_duration_s=0.5))
        looking_left = _ds(gaze=GazeDirection.LEFT)
        looking_forward = _ds()

        for i in range(20):
            sm.update(looking_left, timestamp_s=i / 30.0)
        assert sm.current_state == SafetyState.DISTRACTED

        sm.update(looking_forward, timestamp_s=1.0)
        assert sm.current_state == SafetyState.NORMAL

    def test_drowsy_beats_distracted(self) -> None:
        sm = FatigueStateMachine(
            thresholds=_cfg(drowsy_duration_s=0.5, distraction_duration_s=0.5),
        )
        # Eyes closed + looking left
        both = _ds(ear=0.15, gaze=GazeDirection.LEFT)

        for i in range(20):
            sm.update(both, timestamp_s=i / 30.0)

        assert sm.current_state == SafetyState.DROWSY  # higher priority

    def test_no_event_when_state_unchanged(self) -> None:
        sm = FatigueStateMachine(thresholds=_cfg(drowsy_duration_s=0.5))
        closed = _ds(ear=0.15)

        # Trigger drowsy
        for i in range(20):
            sm.update(closed, timestamp_s=i / 30.0)
        assert sm.current_state == SafetyState.DROWSY

        # Continue same state — no event
        event = sm.update(closed, timestamp_s=1.0)
        assert event is None

    def test_reset(self) -> None:
        sm = FatigueStateMachine(thresholds=_cfg(drowsy_duration_s=0.5))
        closed = _ds(ear=0.15)
        for i in range(20):
            sm.update(closed, timestamp_s=i / 30.0)
        assert sm.current_state == SafetyState.DROWSY

        sm.reset()
        assert sm.current_state == SafetyState.NORMAL
