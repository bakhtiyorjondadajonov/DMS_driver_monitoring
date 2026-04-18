"""Tests for telemetry ring buffer."""

from dms.analytics.ring_buffer import TelemetryRingBuffer
from dms.analytics.schemas import FrameSample


def _sample(ts: float) -> FrameSample:
    return FrameSample(timestamp_s=ts, face_detected=True)


class TestTelemetryRingBuffer:
    def test_append_and_count(self) -> None:
        buf = TelemetryRingBuffer(window_s=60.0)
        for i in range(10):
            buf.append(_sample(float(i)))
        assert buf.count == 10

    def test_auto_prune_by_timestamp(self) -> None:
        buf = TelemetryRingBuffer(window_s=60.0)
        # Add samples spanning 90 seconds
        for i in range(90):
            buf.append(_sample(float(i)))
        # Only last ~60 seconds should remain (includes boundary frame)
        assert 59 <= buf.count <= 61

    def test_variable_frame_rate(self) -> None:
        buf = TelemetryRingBuffer(window_s=10.0)
        # Irregular intervals
        for t in [0.0, 0.5, 1.0, 5.0, 8.0, 11.0, 15.0]:
            buf.append(_sample(t))
        # Only samples within last 10s of 15.0 → [5.0, 8.0, 11.0, 15.0]
        assert buf.count == 4

    def test_drain_and_reset(self) -> None:
        buf = TelemetryRingBuffer(window_s=60.0)
        for i in range(5):
            buf.append(_sample(float(i)))
        samples = buf.drain_and_reset()
        assert len(samples) == 5
        assert buf.count == 0

    def test_drain_empty(self) -> None:
        buf = TelemetryRingBuffer()
        assert buf.drain_and_reset() == []
