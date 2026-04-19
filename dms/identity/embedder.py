"""InsightFace buffalo_l wrapper for face embedding computation.

Produces 512-dimensional normalized face embeddings using ArcFace.
Achieves 91.25% accuracy on MR-ALL benchmark.
"""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np

logger = logging.getLogger(__name__)

_MODEL_ROOT = Path(__file__).resolve().parent.parent.parent / "models" / "insightface"


class FaceEmbedder:
    """Computes 512-dim face embeddings using InsightFace buffalo_l.

    Must be used as a context manager:
        embedder = FaceEmbedder()
        with embedder:
            embedding = embedder.compute(bgr_frame)
    """

    def __init__(self, model_name: str = "buffalo_l") -> None:
        self._model_name = model_name
        self._app = None

    def __enter__(self) -> FaceEmbedder:
        from insightface.app import FaceAnalysis

        model_root = str(_MODEL_ROOT)
        if not (_MODEL_ROOT / "models" / self._model_name).is_dir():
            raise FileNotFoundError(
                f"InsightFace model '{self._model_name}' not found at {_MODEL_ROOT}. "
                "Download with:\n"
                "  python -c \"from insightface.app import FaceAnalysis; "
                f"FaceAnalysis(name='{self._model_name}', root='{model_root}')"
                ".prepare(ctx_id=-1)\""
            )

        self._app = FaceAnalysis(
            name=self._model_name,
            root=model_root,
            providers=["CPUExecutionProvider"],
        )
        self._app.prepare(ctx_id=-1, det_size=(640, 640))
        logger.info("FaceEmbedder initialized: model=%s", self._model_name)
        return self

    def __exit__(self, *args: object) -> None:
        self._app = None

    def compute(self, bgr_frame: np.ndarray) -> list[dict] | None:
        """Detect faces and compute embeddings for all faces in frame.

        Returns list of dicts with keys: 'embedding', 'bbox', 'det_score'.
        Returns None if no faces detected.
        """
        if self._app is None:
            raise RuntimeError("FaceEmbedder must be used as a context manager.")

        faces = self._app.get(bgr_frame)
        if not faces:
            return None

        results = []
        for face in faces:
            embedding = face.normed_embedding.tolist()
            bbox = face.bbox.tolist()
            results.append({
                "embedding": embedding,
                "bbox": bbox,
                "det_score": float(face.det_score),
            })

        return results

    def compute_single(self, bgr_frame: np.ndarray) -> list[float] | None:
        """Compute embedding for the primary (largest) face in frame.

        Returns 512-dim normalized embedding or None if no face detected.
        """
        results = self.compute(bgr_frame)
        if not results:
            return None

        # Return the face with the highest detection score
        best = max(results, key=lambda r: r["det_score"])
        return best["embedding"]
