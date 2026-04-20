"""Session history and analytics endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from dms.api.dependencies import get_db
from dms.api.v1.schemas import (
    EventResponse,
    MinuteAggregationResponse,
    PaginatedResponse,
    SessionDetailResponse,
    SessionResponse,
)
from dms.services.session_service import SessionService

router = APIRouter(prefix="/sessions", tags=["Sessions"])


def _get_service(db: Session = Depends(get_db)) -> SessionService:
    return SessionService(db)


@router.get(
    "",
    response_model=PaginatedResponse[SessionResponse],
    summary="List sessions",
)
async def list_sessions(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100, alias="pageSize"),
    service: SessionService = Depends(_get_service),
):
    """List driving sessions with pagination."""
    return service.list_sessions(page=page, page_size=page_size)


@router.get(
    "/{session_id}",
    response_model=SessionDetailResponse,
    summary="Session details",
)
async def get_session(
    session_id: str,
    service: SessionService = Depends(_get_service),
):
    """Get detailed information about a session."""
    return service.get_session(session_id)


@router.get(
    "/{session_id}/events",
    response_model=list[EventResponse],
    summary="Session events",
)
async def get_session_events(
    session_id: str,
    limit: int = Query(default=100, ge=1, le=500),
    service: SessionService = Depends(_get_service),
):
    """Get all events in a session."""
    return service.get_session_events(session_id, limit=limit)


@router.get(
    "/{session_id}/analytics",
    response_model=list[MinuteAggregationResponse],
    summary="Session analytics",
)
async def get_session_analytics(
    session_id: str,
    service: SessionService = Depends(_get_service),
):
    """Get per-minute aggregated data for charts."""
    return service.get_session_analytics(session_id)
