"""MediaPipe FaceLandmarker pipeline wrapper.

Uses the MediaPipe Tasks API (mp.tasks.vision.FaceLandmarker) which is the
current API as of mediapipe >= 0.10.14. The legacy mp.solutions API is removed.
"""

from __future__ import annotations

import logging
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np

from dms.config import get_settings
from dms.perception.face_assignment import assign_roles
from dms.perception.schemas import FaceResult, FrameResult, Landmark

logger = logging.getLogger(__name__)

_MODEL_PATH = (
    Path(__file__).resolve().parent.parent.parent
    / "models"
    / "mediapipe"
    / "face_landmarker.task"
)

BaseOptions = mp.tasks.BaseOptions
FaceLandmarker = mp.tasks.vision.FaceLandmarker
FaceLandmarkerOptions = mp.tasks.vision.FaceLandmarkerOptions
RunningMode = mp.tasks.vision.RunningMode


class FaceMeshPipeline:
    """Stateful MediaPipe FaceLandmarker wrapper.

    Must be used as a context manager:
        pipeline = FaceMeshPipeline()
        with pipeline:
            result = pipeline.process(bgr_frame)
    """

    def __init__(self) -> None:
        settings = get_settings()
        self._perception_cfg = settings.perception
        self._landmarker: FaceLandmarker | None = None
        self._frame_seq: int = 0

    def __enter__(self) -> FaceMeshPipeline:
        cfg = self._perception_cfg

        model_path = str(_MODEL_PATH)
        if not _MODEL_PATH.is_file():
            raise FileNotFoundError(
                f"FaceLandmarker model not found at {_MODEL_PATH}. "
                "Download it with:\n"
                "  mkdir -p models/mediapipe && curl -L -o models/mediapipe/face_landmarker.task "
                "https://storage.googleapis.com/mediapipe-models/face_landmarker/"
                "face_landmarker/float16/latest/face_landmarker.task"
            )

        options = FaceLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=model_path),
            running_mode=RunningMode.VIDEO,
            num_faces=cfg.max_faces,
            min_face_detection_confidence=cfg.min_detection_confidence,
            min_tracking_confidence=cfg.min_tracking_confidence,
            output_facial_transformation_matrixes=True,
        )
        self._landmarker = FaceLandmarker.create_from_options(options)
        self._frame_seq = 0
        logger.info(
            "FaceLandmarker initialized: num_faces=%d, model=%s",
            cfg.max_faces,
            model_path,
        )
        return self

    def __exit__(self, *args: object) -> None:
        if self._landmarker is not None:
            self._landmarker.close()
            self._landmarker = None

    def process(self, bgr_frame: np.ndarray) -> FrameResult:
        """Process a single BGR frame and return structured results.

        Args:
            bgr_frame: OpenCV BGR frame (numpy array, shape HxWx3).

        Returns:
            FrameResult with detected faces, landmarks, and role assignments.

        Raises:
            RuntimeError: If called outside a context manager.
        """
        if self._landmarker is None:
            raise RuntimeError(
                "FaceMeshPipeline must be used as a context manager. "
                "Use `with pipeline:` before calling process()."
            )

        self._frame_seq += 1

        rgb_frame = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)

        # timestamp_ms must be monotonically increasing for VIDEO mode
        timestamp_ms = int(self._frame_seq * (1000 / 30))  # approximate at 30fps
        results = self._landmarker.detect_for_video(mp_image, timestamp_ms)

        if not results.face_landmarks:
            return FrameResult(faces=[], frame_seq=self._frame_seq)

        faces: list[FaceResult] = []
        has_matrices = bool(results.facial_transformation_matrixes)

        for idx, face_landmarks in enumerate(results.face_landmarks):
            landmarks = [
                Landmark(x=lm.x, y=lm.y, z=lm.z) for lm in face_landmarks
            ]

            xs = [lm.x for lm in landmarks]
            ys = [lm.y for lm in landmarks]
            center_x = sum(xs) / len(xs)
            center_y = sum(ys) / len(ys)

            # Extract 4x4 transformation matrix if available
            tmat = None
            if has_matrices and idx < len(results.facial_transformation_matrixes):
                raw = results.facial_transformation_matrixes[idx]
                tmat = [list(row) for row in np.array(raw).tolist()]

            faces.append(
                FaceResult(
                    face_detected=True,
                    landmarks=landmarks,
                    bbox_center_x=center_x,
                    bbox_center_y=center_y,
                    transformation_matrix=tmat,
                )
            )

        assigned = assign_roles(
            faces,
            enable_passenger=self._perception_cfg.enable_passenger_tracking,
        )

        return FrameResult(faces=assigned, frame_seq=self._frame_seq)
