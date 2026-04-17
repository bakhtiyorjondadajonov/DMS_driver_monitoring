"""Tests for alert engine."""

from pathlib import Path

from dms.alerts.engine import AlertEngine
from dms.alerts.schemas import AlertLevel
from dms.fatigue.schemas import SafetyEvent, SafetyState
from dms.hal.sound.base import SoundPlayer


class MockSoundPlayer(SoundPlayer):
    def __init__(self) -> None:
        self.played: list[Path] = []
        self.stopped: int = 0

    def play(self, sound_path: Path) -> None:
        self.played.append(sound_path)

    def stop(self) -> None:
        self.stopped += 1


def _event(
    state: SafetyState,
    previous: SafetyState = SafetyState.NORMAL,
    ts_ms: int = 1000,
) -> SafetyEvent:
    return SafetyEvent(
        state=state,
        previous_state=previous,
        timestamp_ms=ts_ms,
        duration_s=1.5,
        trigger="eyes_closed",
    )


class TestAlertEngine:
    def test_drowsy_plays_warning(self) -> None:
        player = MockSoundPlayer()
        engine = AlertEngine(player)
        evt = _event(SafetyState.DROWSY)
        result = engine.process(evt, SafetyState.DROWSY, 1.0)
        assert result is not None
        assert result.alert_level == AlertLevel.WARNING
        assert result.sound_played is True
        assert len(player.played) == 1
        assert "drowsy" in player.played[0].name

    def test_microsleep_plays_critical(self) -> None:
        player = MockSoundPlayer()
        engine = AlertEngine(player)
        evt = _event(SafetyState.MICROSLEEP)
        result = engine.process(evt, SafetyState.MICROSLEEP, 1.0)
        assert result is not None
        assert result.alert_level == AlertLevel.CRITICAL
        assert result.sound_played is True
        assert "microsleep" in player.played[0].name

    def test_distracted_is_silent(self) -> None:
        player = MockSoundPlayer()
        engine = AlertEngine(player)
        evt = _event(SafetyState.DISTRACTED)
        result = engine.process(evt, SafetyState.DISTRACTED, 1.0)
        assert result is not None
        assert result.alert_level == AlertLevel.SILENT
        assert result.sound_played is False
        assert len(player.played) == 0

    def test_fatigued_is_silent(self) -> None:
        player = MockSoundPlayer()
        engine = AlertEngine(player)
        evt = _event(SafetyState.FATIGUED)
        result = engine.process(evt, SafetyState.FATIGUED, 1.0)
        assert result is not None
        assert result.sound_played is False

    def test_no_event_returns_none(self) -> None:
        player = MockSoundPlayer()
        engine = AlertEngine(player)
        result = engine.process(None, SafetyState.NORMAL, 1.0)
        assert result is None

    def test_stop_called_on_recovery(self) -> None:
        player = MockSoundPlayer()
        engine = AlertEngine(player)
        # Fire drowsy
        engine.process(_event(SafetyState.DROWSY), SafetyState.DROWSY, 1.0)
        # Recover to normal
        recovery = _event(SafetyState.NORMAL, previous=SafetyState.DROWSY)
        engine.process(recovery, SafetyState.NORMAL, 3.0)
        assert player.stopped >= 1

    def test_cooldown_suppresses_refire(self) -> None:
        player = MockSoundPlayer()
        engine = AlertEngine(player, cooldown_s=5.0)

        # Fire drowsy at t=1
        engine.process(_event(SafetyState.DROWSY), SafetyState.DROWSY, 1.0)
        # Recover at t=3
        recovery = _event(SafetyState.NORMAL, previous=SafetyState.DROWSY)
        engine.process(recovery, SafetyState.NORMAL, 3.0)

        # Try to fire drowsy again at t=5 (within 5s cooldown)
        result = engine.process(_event(SafetyState.DROWSY), SafetyState.DROWSY, 5.0)
        assert result is not None
        assert result.sound_played is False
        assert result.cooldown_remaining_s > 0

    def test_cooldown_expires(self) -> None:
        player = MockSoundPlayer()
        engine = AlertEngine(player, cooldown_s=5.0)

        engine.process(_event(SafetyState.DROWSY), SafetyState.DROWSY, 1.0)
        recovery = _event(SafetyState.NORMAL, previous=SafetyState.DROWSY)
        engine.process(recovery, SafetyState.NORMAL, 3.0)

        # Fire again at t=10 (after cooldown)
        result = engine.process(_event(SafetyState.DROWSY), SafetyState.DROWSY, 10.0)
        assert result is not None
        assert result.sound_played is True

    def test_sound_disabled(self) -> None:
        player = MockSoundPlayer()
        engine = AlertEngine(player, sound_enabled=False)
        result = engine.process(_event(SafetyState.DROWSY), SafetyState.DROWSY, 1.0)
        assert result is not None
        assert result.sound_played is False
        assert len(player.played) == 0
