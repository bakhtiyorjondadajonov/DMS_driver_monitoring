"""Desktop sound player using simpleaudio."""

from __future__ import annotations

import logging
from pathlib import Path

import simpleaudio as sa

from dms.hal.sound.base import SoundPlayer

logger = logging.getLogger(__name__)


class DesktopSoundPlayer(SoundPlayer):
    """Plays WAV files using simpleaudio (non-blocking)."""

    def __init__(self) -> None:
        self._play_obj: sa.PlayObject | None = None

    def play(self, sound_path: Path) -> None:
        try:
            wave_obj = sa.WaveObject.from_wave_file(str(sound_path))
            self._play_obj = wave_obj.play()
        except Exception:
            logger.exception("Failed to play sound: %s", sound_path)

    def stop(self) -> None:
        if self._play_obj is not None and self._play_obj.is_playing():
            self._play_obj.stop()
