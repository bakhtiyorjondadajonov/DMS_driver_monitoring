"""Tests for estimator schemas and telemetry JSON shape."""

import json

import pytest

from dms.estimator.schemas import (
    DriverState,
    EarResult,
    FrameTelemetry,
    GazeDirection,
    GazeResult,
    HeadPoseResult,
)


class TestFrameTelemetry:
    def test_serialization_includes_null_placeholders(self) -> None:
        telemetry = FrameTelemetry(
            frame_seq=1, timestamp_ms=33, face_detected=False,
        )
        data = json.loads(telemetry.model_dump_json())
        assert data["safety_state"] is None
        assert data["safety_event"] is None
        assert data["identity"] is None
        assert data["auth_status"] is None
        assert data["liveness"] is None

    def test_full_telemetry_shape(self) -> None:
        state = DriverState(
            ear=EarResult(left=0.3, right=0.3, average=0.3, filtered=0.3),
            gaze=GazeResult(
                direction=GazeDirection.CENTER,
                horizontal_ratio=0.5,
                vertical_ratio=0.5,
            ),
            head_pose=HeadPoseResult(yaw=1.0, pitch=-1.0, roll=0.5),
        )
        telemetry = FrameTelemetry(
            frame_seq=42,
            timestamp_ms=1400,
            face_detected=True,
            driver_state=state,
        )
        data = json.loads(telemetry.model_dump_json())
        assert data["frame_seq"] == 42
        assert data["face_detected"] is True
        assert data["driver_state"]["ear"]["filtered"] == 0.3
        assert data["driver_state"]["gaze"]["direction"] == "center"
        assert data["driver_state"]["head_pose"]["yaw"] == 1.0

    def test_frozen(self) -> None:
        telemetry = FrameTelemetry(frame_seq=1, timestamp_ms=0, face_detected=False)
        with pytest.raises(Exception):  # noqa: B017
            telemetry.frame_seq = 2  # type: ignore[misc]
