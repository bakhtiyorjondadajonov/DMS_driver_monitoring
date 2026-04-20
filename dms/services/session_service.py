"""Session query and analytics service."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from dms.api.exceptions import NotFoundError
from dms.repositories.event_repository import EventRepository
from dms.repositories.session_repository import SessionRepository
from dms.storage.models.event import EventModel
from dms.storage.models.minute_aggregation import MinuteAggregationModel
from dms.storage.models.session import SessionModel


class SessionService:
    """Handles session queries and analytics assembly."""

    def __init__(self, db: Session) -> None:
        self._session_repo = SessionRepository(db)
        self._event_repo = EventRepository(db)
        self._db = db

    def list_sessions(
        self, *, page: int = 1, page_size: int = 20,
    ) -> dict:
        """List sessions with pagination."""
        offset = (page - 1) * page_size
        sessions = self._session_repo.get_all(skip=offset, limit=page_size)

        total = self._db.scalar(
            select(func.count()).select_from(SessionModel),
        ) or 0

        total_pages = max(1, -(-total // page_size))

        return {
            "items": [
                {
                    "session_id": s.session_id,
                    "started_at": s.started_at,
                    "ended_at": s.ended_at,
                    "driver_user_id": s.driver_user_id,
                    "status": s.status,
                    "total_duration_s": s.total_duration_s,
                }
                for s in sessions
            ],
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
        }

    def get_session(self, session_id: str) -> dict:
        """Get session details."""
        session = self._session_repo.get(session_id)
        if not session:
            raise NotFoundError("Session", session_id)

        event_count = self._db.scalar(
            select(func.count())
            .select_from(EventModel)
            .where(EventModel.session_id == session_id),
        ) or 0

        return {
            "session_id": session.session_id,
            "started_at": session.started_at,
            "ended_at": session.ended_at,
            "driver_user_id": session.driver_user_id,
            "status": session.status,
            "total_duration_s": session.total_duration_s,
            "summary_json": session.summary_json,
            "event_count": event_count,
        }

    def get_session_events(self, session_id: str, limit: int = 100) -> list[dict]:
        """Get events for a session."""
        session = self._session_repo.get(session_id)
        if not session:
            raise NotFoundError("Session", session_id)

        events = self._event_repo.get_by_session(session_id, limit=limit)
        return [
            {
                "event_id": e.event_id,
                "session_id": e.session_id,
                "timestamp_ms": e.timestamp_ms,
                "kind": e.kind,
                "event_type": e.event_type,
                "level": e.level,
                "payload_json": e.payload_json,
                "thumbnail_path": e.thumbnail_path,
                "thumbnail_url": (
                    f"/static/photos/{e.thumbnail_path}"
                    if e.thumbnail_path
                    else None
                ),
            }
            for e in events
        ]

    def get_session_analytics(self, session_id: str) -> list[dict]:
        """Get per-minute aggregation data for a session (for charts)."""
        session = self._session_repo.get(session_id)
        if not session:
            raise NotFoundError("Session", session_id)

        stmt = (
            select(MinuteAggregationModel)
            .where(MinuteAggregationModel.session_id == session_id)
            .order_by(MinuteAggregationModel.minute_index)
        )
        rows = list(self._db.scalars(stmt).all())

        return [
            {
                "minute_index": r.minute_index,
                "ts_start": r.ts_start,
                "perclos": r.perclos,
                "avg_attention": r.avg_attention,
                "min_attention": r.min_attention,
                "avg_ear": r.avg_ear,
                "blink_rate": r.blink_rate,
                "gaze_forward_pct": r.gaze_forward_pct,
                "drowsy_count": r.drowsy_count,
                "microsleep_count": r.microsleep_count,
                "distraction_count": r.distraction_count,
                "face_detected_pct": r.face_detected_pct,
                "occlusion_pct": r.occlusion_pct,
            }
            for r in rows
        ]
