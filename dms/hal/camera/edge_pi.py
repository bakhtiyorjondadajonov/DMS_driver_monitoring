"""Raspberry Pi camera source via picamera2. Stub — implemented in Phase 6."""

from __future__ import annotations

import numpy as np

from dms.hal.camera.base import CameraSource


class PiCamera(CameraSource):
    """Raspberry Pi camera using picamera2. Not yet implemented."""

    def read(self) -> np.ndarray | None:
        raise NotImplementedError("Pi camera not implemented yet — see Phase 6")

    def release(self) -> None:
        pass

    def is_opened(self) -> bool:
        return False
