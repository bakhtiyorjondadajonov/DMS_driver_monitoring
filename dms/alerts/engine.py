"""Alert engine with debounce, cooldown, repeat, and sound routing."""

from __future__ import annotations

import logging
from pathlib import Path

from dms.alerts.schemas import STATE_TO_ALERT, AlertEvent, AlertLevel
from dms.fatigue.schemas import SafetyEvent, SafetyState
from dms.hal.sound.base import SoundPlayer

logger = logging.getLogger(__name__)

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

SOUND_FILES: dict[AlertLevel, Path] = {
    AlertLevel.WARNING: _PROJECT_ROOT / "assets" / "sounds" / "drowsy_beep.wav",
    AlertLevel.CRITICAL: _PROJECT_ROOT / "assets" / "sounds" / "microsleep_alarm.wav",
}

_DEFAULT_COOLDOWN_S: float = 5.0

# How often to repeat alert sounds while the dangerous state persists
_REPEAT_INTERVAL: dict[AlertLevel, float] = {
    AlertLevel.WARNING: 3.0,   # DROWSY: beep every 3 seconds
    AlertLevel.CRITICAL: 1.5,  # MICROSLEEP: alarm every 1.5 seconds
}


class AlertEngine:
    """Routes safety events to sound output with debounce, cooldown, and repeat."""

    def __init__(
        self,
        sound_player: SoundPlayer,
        cooldown_s: float = _DEFAULT_COOLDOWN_S,
        *,
        sound_enabled: bool = True,
    ) -> None:
        self._player = sound_player
        self._cooldown_s = cooldown_s
        self._sound_enabled = sound_enabled
        self._last_alert_end: dict[AlertLevel, float] = {}
        self._active_level: AlertLevel | None = None
        self._last_sound_time: float = 0.0

    def process(
        self,
        event: SafetyEvent | None,
        current_state: SafetyState,
        timestamp_s: float,
    ) -> AlertEvent | None:
        """Process a safety event and manage sound.

        Call this every frame. Handles:
        - State change events (play/stop sounds)
        - Repeating sounds while dangerous state persists
        """
        # Handle state change events
        if event is not None:
            return self._handle_event(event, timestamp_s)

        # No state change — but if a dangerous state persists, repeat the sound
        self._repeat_if_active(current_state, timestamp_s)
        return None

    def _handle_event(self, event: SafetyEvent, timestamp_s: float) -> AlertEvent:
        """Handle a state transition event."""
        alert_level = STATE_TO_ALERT.get(event.state, AlertLevel.SILENT)

        # Returning to normal/lower — stop sound, record end time
        if self._active_level is not None and alert_level == AlertLevel.SILENT:
            self._last_alert_end[self._active_level] = timestamp_s
            self._active_level = None
            self._player.stop()
            return AlertEvent(
                safety_state=event.state,
                alert_level=AlertLevel.SILENT,
                sound_played=False,
                timestamp_ms=int(timestamp_s * 1000),
            )

        # Silent events (FATIGUED, DISTRACTED)
        if alert_level == AlertLevel.SILENT:
            return AlertEvent(
                safety_state=event.state,
                alert_level=AlertLevel.SILENT,
                sound_played=False,
                timestamp_ms=int(timestamp_s * 1000),
            )

        # Check cooldown
        last_end = self._last_alert_end.get(alert_level)
        if last_end is not None:
            elapsed = timestamp_s - last_end
            if elapsed < self._cooldown_s:
                # Still track the new level so repeat uses the correct sound
                self._active_level = alert_level
                return AlertEvent(
                    safety_state=event.state,
                    alert_level=alert_level,
                    sound_played=False,
                    timestamp_ms=int(timestamp_s * 1000),
                    cooldown_remaining_s=round(self._cooldown_s - elapsed, 2),
                )

        # Record end time for the previous alert level (escalation case)
        if self._active_level is not None and self._active_level != alert_level:
            self._last_alert_end[self._active_level] = timestamp_s

        # Fire the alert
        sound_played = self._play_sound(alert_level)
        self._active_level = alert_level
        self._last_sound_time = timestamp_s

        return AlertEvent(
            safety_state=event.state,
            alert_level=alert_level,
            sound_played=sound_played,
            timestamp_ms=int(timestamp_s * 1000),
        )

    def _repeat_if_active(self, current_state: SafetyState, timestamp_s: float) -> None:
        """Re-play alert sound at intervals while dangerous state persists."""
        if self._active_level is None:
            return

        interval = _REPEAT_INTERVAL.get(self._active_level)
        if interval is None:
            return

        if timestamp_s - self._last_sound_time >= interval:
            self._play_sound(self._active_level)
            self._last_sound_time = timestamp_s
            logger.debug("Alert repeated: %s (state=%s)", self._active_level, current_state)

    def _play_sound(self, alert_level: AlertLevel) -> bool:
        """Play the sound file for the given alert level."""
        if not self._sound_enabled:
            return False
        sound_path = SOUND_FILES.get(alert_level)
        if sound_path and sound_path.is_file():
            self._player.play(sound_path)
            logger.info("Alert sound: %s -> %s", alert_level, sound_path.name)
            return True
        logger.warning("Sound file not found: %s", sound_path)
        return False

    def reset(self) -> None:
        """Reset all internal state."""
        self._last_alert_end.clear()
        self._active_level = None
        self._last_sound_time = 0.0
        self._player.stop()
