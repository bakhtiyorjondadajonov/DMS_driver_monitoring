"""Session-specific repository with domain queries."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from dms.repositories.base import BaseRepository
from dms.storage.models.session import SessionModel


class SessionRepository(BaseRepository[SessionModel]):
    """Repository for driving sessions."""

    def __init__(self, db: Session) -> None:
        super().__init__(SessionModel, db)

    def get_active(self) -> SessionModel | None:
        """Get the currently active session, if any."""
        stmt = select(SessionModel).where(SessionModel.status == "active")
        return self.db.scalars(stmt).first()

    def get_recent(self, limit: int = 20) -> list[SessionModel]:
        """Get recent sessions ordered by start time descending."""
        stmt = (
            select(SessionModel)
            .order_by(SessionModel.started_at.desc())
            .limit(limit)
        )
        return list(self.db.scalars(stmt).all())

    def end_session(
        self, session: SessionModel, ended_at: float, duration_s: float,
    ) -> SessionModel:
        """Mark a session as ended."""
        session.status = "ended"
        session.ended_at = ended_at
        session.total_duration_s = duration_s
        self.db.flush()
        return session
