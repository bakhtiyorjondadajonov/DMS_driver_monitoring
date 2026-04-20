"""Event-specific repository."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from dms.repositories.base import BaseRepository
from dms.storage.models.event import EventModel


class EventRepository(BaseRepository[EventModel]):
    """Repository for safety/auth/suggestion events."""

    def __init__(self, db: Session) -> None:
        super().__init__(EventModel, db)

    def get_by_session(
        self, session_id: str, *, limit: int = 100,
    ) -> list[EventModel]:
        """Get events for a session, ordered by timestamp."""
        stmt = (
            select(EventModel)
            .where(EventModel.session_id == session_id)
            .order_by(EventModel.timestamp_ms)
            .limit(limit)
        )
        return list(self.db.scalars(stmt).all())

    def get_recent(self, limit: int = 50) -> list[EventModel]:
        """Get recent events across all sessions."""
        stmt = (
            select(EventModel)
            .order_by(EventModel.timestamp_ms.desc())
            .limit(limit)
        )
        return list(self.db.scalars(stmt).all())
