"""Abstract base class for camera sources."""

from __future__ import annotations

from abc import ABC, abstractmethod

import numpy as np


class CameraSource(ABC):
    """Abstract camera source for capturing video frames."""

    @abstractmethod
    def read(self) -> np.ndarray | None:
        """Return a BGR frame (numpy array) or None if no frame available."""
        ...

    @abstractmethod
    def release(self) -> None:
        """Release camera resources."""
        ...

    @abstractmethod
    def is_opened(self) -> bool:
        """Return True if the camera is ready to read frames."""
        ...

    def __enter__(self) -> CameraSource:
        return self

    def __exit__(self, *args: object) -> None:
        self.release()
