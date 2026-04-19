"""Pydantic schemas for identity recognition."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class MatchTier(StrEnum):
    """Confidence tier for face matching."""

    MATCH = "match"
    PENDING = "pending"
    UNKNOWN = "unknown"


class UserRole(StrEnum):
    """Role of an enrolled user."""

    OWNER = "owner"
    FAMILY = "family"
    FRIEND = "friend"
    OTHER = "other"


class EnrolledUser(BaseModel):
    """A user enrolled in the face recognition system."""

    model_config = ConfigDict(frozen=True)

    user_id: str
    name: str
    role: UserRole
    embeddings: list[list[float]]  # 3-5 embeddings of 512 floats each
    centroid: list[float]  # average embedding for fast comparison
    enrolled_at: float
    enrolled_by: str | None = None
    auto_enrolled: bool = False


class MatchResult(BaseModel):
    """Result of matching a face against enrolled users."""

    model_config = ConfigDict(frozen=True)

    user_id: str | None = None
    user_name: str | None = None
    confidence: float = 0.0
    tier: MatchTier = MatchTier.UNKNOWN


class IdentityResult(BaseModel):
    """Complete identity recognition result for a frame."""

    model_config = ConfigDict(frozen=True)

    match: MatchResult | None = None
    liveness: bool | None = None
    occlusion_blocked: bool = False
