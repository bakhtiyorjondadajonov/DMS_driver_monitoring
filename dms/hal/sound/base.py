"""Abstract base class for sound players."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path


class SoundPlayer(ABC):
    """Abstract sound player for audio alerts."""

    @abstractmethod
    def play(self, sound_path: Path) -> None:
        """Play an audio file (WAV). Non-blocking."""
        ...

    @abstractmethod
    def stop(self) -> None:
        """Stop any currently playing sound."""
        ...
