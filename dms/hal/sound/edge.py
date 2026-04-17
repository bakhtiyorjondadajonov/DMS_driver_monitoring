"""Edge sound player via ALSA/pygame. Stub — implemented in Phase 6."""

from __future__ import annotations

from pathlib import Path

from dms.hal.sound.base import SoundPlayer


class EdgeSoundPlayer(SoundPlayer):
    """Edge sound player using ALSA or pygame.mixer. Not yet implemented."""

    def play(self, sound_path: Path) -> None:
        raise NotImplementedError("Edge sound player not implemented yet — see Phase 6")

    def stop(self) -> None:
        pass
