"""Pydantic schemas for perception module output."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class FaceRole(StrEnum):
    """Role assigned to a detected face based on horizontal position."""

    DRIVER = "driver"
    PASSENGER = "passenger"
    UNKNOWN = "unknown"


class Landmark(BaseModel):
    """A single normalized face landmark (x, y, z in 0-1 range)."""

    model_config = ConfigDict(frozen=True)

    x: float
    y: float
    z: float


class FaceResult(BaseModel):
    """Detection result for a single face in a frame."""

    model_config = ConfigDict(frozen=True)

    face_detected: bool
    role: FaceRole = FaceRole.UNKNOWN
    landmarks: list[Landmark] = []
    bbox_center_x: float = 0.0
    bbox_center_y: float = 0.0
    transformation_matrix: list[list[float]] | None = None  # 4x4 from MediaPipe

    @property
    def landmark_count(self) -> int:
        """Number of landmarks detected."""
        return len(self.landmarks)

    @property
    def has_iris(self) -> bool:
        """True if iris landmarks (indices 468-477) are present."""
        return len(self.landmarks) >= 478


class FrameResult(BaseModel):
    """Perception output for a single video frame."""

    model_config = ConfigDict(frozen=True)

    faces: list[FaceResult] = []
    frame_seq: int = 0

    @property
    def driver(self) -> FaceResult | None:
        """Return the face assigned as driver, or None."""
        for f in self.faces:
            if f.role == FaceRole.DRIVER:
                return f
        return None

    @property
    def passenger(self) -> FaceResult | None:
        """Return the face assigned as passenger, or None."""
        for f in self.faces:
            if f.role == FaceRole.PASSENGER:
                return f
        return None
