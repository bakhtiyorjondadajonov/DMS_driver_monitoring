"""Desktop camera source using OpenCV."""

from __future__ import annotations

import cv2
import numpy as np

from dms.config import get_settings
from dms.hal.camera.base import CameraSource


class DesktopCamera(CameraSource):
    """Captures frames from a webcam via OpenCV VideoCapture."""

    def __init__(self) -> None:
        settings = get_settings()
        self._cap = cv2.VideoCapture(settings.camera.device_index)
        self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, settings.camera.width)
        self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, settings.camera.height)
        self._cap.set(cv2.CAP_PROP_FPS, settings.camera.fps)

    def read(self) -> np.ndarray | None:
        ret, frame = self._cap.read()
        return frame if ret else None

    def release(self) -> None:
        if self._cap.isOpened():
            self._cap.release()

    def is_opened(self) -> bool:
        return self._cap.isOpened()
