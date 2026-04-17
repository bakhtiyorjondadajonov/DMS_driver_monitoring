"""Video file camera source for replay testing."""

from __future__ import annotations

import os
from pathlib import Path

import cv2
import numpy as np

from dms.hal.camera.base import CameraSource


class VideoFileSource(CameraSource):
    """Reads frames from a video file specified by CAMERA_SOURCE env var."""

    def __init__(self) -> None:
        path = os.environ.get("CAMERA_SOURCE", "")
        if not path or not Path(path).is_file():
            raise FileNotFoundError(
                f"CAMERA_SOURCE not set or file not found: {path!r}. "
                "Set CAMERA_SOURCE=/path/to/video.mp4"
            )
        self._cap = cv2.VideoCapture(path)

    def read(self) -> np.ndarray | None:
        ret, frame = self._cap.read()
        return frame if ret else None

    def release(self) -> None:
        if self._cap.isOpened():
            self._cap.release()

    def is_opened(self) -> bool:
        return self._cap.isOpened()
