"""Tests for per-minute aggregation."""

from dms.analytics.aggregator import MinuteAggregator
from dms.analytics.ring_buffer import TelemetryRingBuffer
from dms.analytics.schemas import FrameSample


def _sample(
    ts: float,
    attention: float | None = 0.8,
    ear: float | None = 0.30,
    eye_closed: bool = False,
    gaze_center: bool = True,
    face: bool = True,
    safety: str | None = "normal",
) -> FrameSample:
    return FrameSample(
        timestamp_s=ts,
        attention_score=attention,
        ear_filtered=ear,
        eye_closed=eye_closed,
        gaze_center=gaze_center,
        face_detected=face,
        safety_state=safety,
    )


class TestMinuteAggregator:
    def test_no_row_before_minute(self) -> None:
        buf = TelemetryRingBuffer()
        agg = MinuteAggregator(buf)
        for i in range(59):
            buf.append(_sample(float(i)))
            assert agg.tick(float(i)) is None

    def test_row_at_minute_boundary(self) -> None:
        buf = TelemetryRingBuffer()
        agg = MinuteAggregator(buf)
        # First tick sets the start time
        buf.append(_sample(0.0))
        agg.tick(0.0)
        # Fill a minute
        for i in range(1, 60):
            buf.append(_sample(float(i)))
        row = agg.tick(60.0)
        assert row is not None
        assert row.minute_index == 0
        assert row.frame_count > 0

    def test_five_minute_session(self) -> None:
        buf = TelemetryRingBuffer()
        agg = MinuteAggregator(buf)
        for i in range(301):
            buf.append(_sample(float(i)))
            agg.tick(float(i))
        assert len(agg.history) == 5
        assert agg.session_duration_minutes == 5

    def test_perclos_computation(self) -> None:
        buf = TelemetryRingBuffer()
        agg = MinuteAggregator(buf)
        buf.append(_sample(0.0))
        agg.tick(0.0)
        # 30 frames open, 30 frames closed = 50% PERCLOS
        for i in range(1, 61):
            buf.append(_sample(float(i), eye_closed=(i > 30)))
        row = agg.tick(61.0)
        assert row is not None
        assert 0.45 <= row.perclos <= 0.55

    def test_gaze_forward_pct(self) -> None:
        buf = TelemetryRingBuffer()
        agg = MinuteAggregator(buf)
        buf.append(_sample(0.0))
        agg.tick(0.0)
        # 80% looking forward
        for i in range(1, 61):
            buf.append(_sample(float(i), gaze_center=(i <= 48)))
        row = agg.tick(61.0)
        assert row is not None
        assert 0.75 <= row.gaze_forward_pct <= 0.85

    def test_event_counting(self) -> None:
        buf = TelemetryRingBuffer()
        agg = MinuteAggregator(buf)
        buf.append(_sample(0.0))
        agg.tick(0.0)
        # 2 drowsy runs + 1 microsleep run
        states = (
            ["normal"] * 10
            + ["drowsy"] * 5
            + ["normal"] * 10
            + ["drowsy"] * 5
            + ["microsleep"] * 5
            + ["normal"] * 25
        )
        for i, s in enumerate(states):
            buf.append(_sample(float(i + 1), safety=s))
        row = agg.tick(61.0)
        assert row is not None
        assert row.drowsy_count == 2
        assert row.microsleep_count == 1

    def test_occlusion_handling(self) -> None:
        buf = TelemetryRingBuffer()
        agg = MinuteAggregator(buf)
        # First tick with occluded data
        buf.append(FrameSample(
            timestamp_s=0.0, face_detected=True, occlusion_detected=True,
            attention_score=None, ear_filtered=None,
        ))
        agg.tick(0.0)
        # All occluded — no attention or EAR data
        for i in range(1, 61):
            buf.append(FrameSample(
                timestamp_s=float(i), face_detected=True, occlusion_detected=True,
                attention_score=None, ear_filtered=None,
            ))
        row = agg.tick(61.0)
        assert row is not None
        assert row.avg_attention is None
        assert row.avg_ear is None
        assert row.occlusion_pct > 0.9
