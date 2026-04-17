"""Tests for blink tracker."""

from dms.fatigue.blink_tracker import BlinkTracker


class TestBlinkTracker:
    def test_no_blinks_initially(self) -> None:
        bt = BlinkTracker()
        assert bt.blink_count == 0
        assert bt.blinks_per_minute == 0.0

    def test_single_blink_detected(self) -> None:
        bt = BlinkTracker(ear_closed=0.20, ear_open=0.25)
        # Eyes close then open = 1 blink
        bt.update(0.15, timestamp_s=0.0)  # closed
        bt.update(0.30, timestamp_s=0.2)  # opened
        assert bt.blink_count == 1

    def test_no_blink_on_partial_closure(self) -> None:
        bt = BlinkTracker(ear_closed=0.20, ear_open=0.25)
        bt.update(0.15, timestamp_s=0.0)  # closed
        bt.update(0.22, timestamp_s=0.2)  # between thresholds (not open yet)
        assert bt.blink_count == 0

    def test_hysteresis_prevents_double_count(self) -> None:
        bt = BlinkTracker(ear_closed=0.20, ear_open=0.25)
        # Oscillate near closed threshold
        bt.update(0.19, timestamp_s=0.0)
        bt.update(0.21, timestamp_s=0.1)  # not above ear_open
        bt.update(0.19, timestamp_s=0.2)
        bt.update(0.21, timestamp_s=0.3)
        assert bt.blink_count == 0  # never crossed ear_open

    def test_rolling_window_pruning(self) -> None:
        bt = BlinkTracker(ear_closed=0.20, ear_open=0.25, window_s=60.0)
        # Blink at t=0
        bt.update(0.15, timestamp_s=0.0)
        bt.update(0.30, timestamp_s=0.2)
        assert bt.blink_count == 1

        # Blink at t=65 (first blink should be pruned)
        bt.update(0.15, timestamp_s=65.0)
        bt.update(0.30, timestamp_s=65.2)
        assert bt.blink_count == 1  # old blink pruned

    def test_blinks_per_minute(self) -> None:
        bt = BlinkTracker(ear_closed=0.20, ear_open=0.25, window_s=60.0)
        # 20 blinks in 60s window = 20 BPM
        for i in range(20):
            t = i * 2.5
            bt.update(0.15, timestamp_s=t)
            bt.update(0.30, timestamp_s=t + 0.2)
        rate = bt.blinks_per_minute
        assert 18.0 < rate < 22.0  # 20 blinks / 60s window = 20 BPM

    def test_reset(self) -> None:
        bt = BlinkTracker()
        bt.update(0.15, timestamp_s=0.0)
        bt.update(0.30, timestamp_s=0.2)
        assert bt.blink_count == 1
        bt.reset()
        assert bt.blink_count == 0
