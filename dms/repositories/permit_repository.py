"""Permit-specific repository."""

from __future__ import annotations

import time

from sqlalchemy import select
from sqlalchemy.orm import Session

from dms.repositories.base import BaseRepository
from dms.storage.models.permit import PermitModel


class PermitRepository(BaseRepository[PermitModel]):
    """Repository for driving permits."""

    def __init__(self, db: Session) -> None:
        super().__init__(PermitModel, db)

    def get_active_for_user(self, user_id: str) -> PermitModel | None:
        """Get the active (non-expired, non-revoked) permit for a user."""
        now = time.time()
        stmt = (
            select(PermitModel)
            .where(
                PermitModel.user_id == user_id,
                PermitModel.revoked == 0,
            )
            .order_by(PermitModel.granted_at.desc())
        )
        for permit in self.db.scalars(stmt).all():
            if permit.expires_at is None or permit.expires_at > now:
                return permit
        return None

    def get_all_permits(self) -> list[PermitModel]:
        """Get all permits ordered by most recent first."""
        stmt = select(PermitModel).order_by(PermitModel.granted_at.desc())
        return list(self.db.scalars(stmt).all())

    def get_by_user(self, user_id: str) -> list[PermitModel]:
        """Get all permits for a user."""
        stmt = (
            select(PermitModel)
            .where(PermitModel.user_id == user_id)
            .order_by(PermitModel.granted_at.desc())
        )
        return list(self.db.scalars(stmt).all())

    def revoke(self, permit_id: str) -> PermitModel | None:
        """Revoke a permit. Returns the permit or None if not found."""
        permit = self.get(permit_id)
        if permit and permit.revoked == 0:
            permit.revoked = 1
            permit.revoked_at = time.time()
            self.db.flush()
            return permit
        return None
