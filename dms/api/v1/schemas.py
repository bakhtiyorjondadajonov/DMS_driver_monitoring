"""API response and request schemas for all v1 endpoints."""

from __future__ import annotations

from enum import StrEnum
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class UserRole(StrEnum):
    """Valid user roles for enrollment."""

    OWNER = "owner"
    FAMILY = "family"
    FRIEND = "friend"
    OTHER = "other"


# --- Pagination ---


class PaginatedResponse(BaseModel, Generic[T]):
    """Paginated response wrapper."""

    items: list[T]
    total: int
    page: int
    page_size: int
    total_pages: int


# --- Users ---


class UserResponse(BaseModel):
    """User summary for list views."""

    model_config = ConfigDict(from_attributes=True)

    user_id: str
    name: str
    role: str
    enrolled_at: float
    auto_enrolled: bool = False
    profile_photo_url: str | None = None


class UserDetailResponse(BaseModel):
    """Detailed user response."""

    model_config = ConfigDict(from_attributes=True)

    user_id: str
    name: str
    role: str
    enrolled_at: float
    enrolled_by: str | None = None
    auto_enrolled: bool = False
    profile_photo_url: str | None = None
    embedding_count: int = 0


class EnrollmentResponse(BaseModel):
    """Response after enrolling a new user."""

    user_id: str
    name: str
    role: str
    status: str  # "enrolled" | "failed"
    photo_count: int
    embedding_count: int
    profile_photo_url: str | None = None


# --- Permits ---


class PermitCreateRequest(BaseModel):
    """Request to grant a new permit."""

    user_id: str
    duration_label: str = Field(description="1h | 8h | 24h | 7d | permanent")
    granted_by: str = "owner"


class PermitResponse(BaseModel):
    """Permit details."""

    model_config = ConfigDict(from_attributes=True)

    permit_id: str
    user_id: str
    granted_at: float
    expires_at: float | None = None
    duration_label: str
    granted_by: str
    revoked: bool = False
    revoked_at: float | None = None


# --- Sessions ---


class SessionResponse(BaseModel):
    """Session summary for list views."""

    model_config = ConfigDict(from_attributes=True)

    session_id: str
    started_at: float
    ended_at: float | None = None
    driver_user_id: str | None = None
    status: str
    total_duration_s: float | None = None


class SessionDetailResponse(SessionResponse):
    """Detailed session with summary stats."""

    event_count: int = 0
    summary_json: str | None = None


class MinuteAggregationResponse(BaseModel):
    """Per-minute aggregation data for charts."""

    model_config = ConfigDict(from_attributes=True)

    minute_index: int
    ts_start: float
    perclos: float = 0.0
    avg_attention: float | None = None
    min_attention: float | None = None
    avg_ear: float | None = None
    blink_rate: float = 0.0
    gaze_forward_pct: float = 0.0
    drowsy_count: int = 0
    microsleep_count: int = 0
    distraction_count: int = 0
    face_detected_pct: float = 0.0
    occlusion_pct: float = 0.0


# --- Events / Alerts ---


class EventResponse(BaseModel):
    """Event summary."""

    model_config = ConfigDict(from_attributes=True)

    event_id: int
    session_id: str
    timestamp_ms: int
    kind: str
    event_type: str
    level: str
    payload_json: str | None = None
    thumbnail_url: str | None = None


class ClassifyAction(StrEnum):
    """Owner actions when classifying an alert."""

    ENROLL_AS_FRIEND = "enroll_as_friend"
    ENROLL_AS_FAMILY = "enroll_as_family"
    MARK_STRANGER = "mark_stranger"
    DISMISS = "dismiss"


class AlertClassifyRequest(BaseModel):
    """Request to classify an alert."""

    action: ClassifyAction
    name: str | None = Field(
        default=None,
        description="Required for enroll_as_friend/family",
    )


class AlertClassifyResult(BaseModel):
    """Result of classifying an alert."""

    event_id: int
    action: ClassifyAction
    enrolled_user_id: str | None = None


# --- Suggestions ---


class SuggestionResponse(BaseModel):
    """Active suggestion."""

    kind: str
    message: str
    severity: int
    triggered_at_minute: int
    active: bool = True


# --- Devices ---


class DeviceRegisterRequest(BaseModel):
    """Request to register an FCM device."""

    fcm_token: str
    label: str | None = None


class DeviceResponse(BaseModel):
    """FCM device details."""

    model_config = ConfigDict(from_attributes=True)

    device_id: str
    label: str | None = None
    registered_at: float
