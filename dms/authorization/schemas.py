"""Pydantic schemas for the authorization state machine."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class AuthState(StrEnum):
    """Driver authorization states."""

    IDENTIFYING = "identifying"
    OWNER = "owner"
    AUTHORIZED = "authorized"
    PERMIT_EXPIRED = "permit_expired"
    UNKNOWN = "unknown"
    PENDING_REVIEW = "pending_review"
    SPOOF_SUSPECTED = "spoof_suspected"
    OCCLUDED_UNVERIFIED = "occluded_unverified"


class AuthEvent(BaseModel):
    """Emitted when authorization state changes."""

    model_config = ConfigDict(frozen=True)

    state: AuthState
    previous_state: AuthState
    user_id: str | None = None
    user_name: str | None = None
    timestamp_ms: int
    trigger: str


class Permit(BaseModel):
    """A time-limited driving permit."""

    model_config = ConfigDict(frozen=True)

    permit_id: str
    user_id: str
    granted_at: float
    expires_at: float | None = None  # None = permanent
    duration_label: str  # "1h" | "8h" | "24h" | "7d" | "permanent"
    granted_by: str
    revoked: bool = False
