"""Permit management service."""

from __future__ import annotations

import time
import uuid

from sqlalchemy.orm import Session

from dms.api.exceptions import DMSValidationError, NotFoundError
from dms.authorization.permits import DURATION_MAP
from dms.repositories.permit_repository import PermitRepository
from dms.repositories.user_repository import UserRepository


class PermitService:
    """Handles permit grant, revoke, and listing."""

    def __init__(self, db: Session) -> None:
        self._repo = PermitRepository(db)

    def list_permits(self) -> list[dict]:
        """List all permits."""
        permits = self._repo.get_all_permits()
        return [
            {
                "permit_id": p.permit_id,
                "user_id": p.user_id,
                "granted_at": p.granted_at,
                "expires_at": p.expires_at,
                "duration_label": p.duration_label,
                "granted_by": p.granted_by,
                "revoked": p.revoked,
                "revoked_at": p.revoked_at,
            }
            for p in permits
        ]

    def grant(self, user_id: str, duration_label: str, granted_by: str) -> dict:
        """Grant a new permit."""
        # Validate user exists
        user_repo = UserRepository(self._repo.db)
        if user_repo.get(user_id) is None:
            raise NotFoundError("User", user_id)

        if duration_label not in DURATION_MAP:
            valid = ", ".join(DURATION_MAP.keys())
            raise DMSValidationError(
                f"Invalid duration '{duration_label}'. Must be: {valid}",
            )

        now = time.time()
        duration_s = DURATION_MAP[duration_label]
        expires_at = now + duration_s if duration_s is not None else None

        permit = self._repo.create(
            permit_id=str(uuid.uuid4()),
            user_id=user_id,
            granted_at=now,
            expires_at=expires_at,
            duration_label=duration_label,
            granted_by=granted_by,
        )

        return {
            "permit_id": permit.permit_id,
            "user_id": permit.user_id,
            "granted_at": permit.granted_at,
            "expires_at": permit.expires_at,
            "duration_label": permit.duration_label,
            "granted_by": permit.granted_by,
            "revoked": permit.revoked,
        }

    def revoke(self, permit_id: str) -> dict:
        """Revoke a permit."""
        permit = self._repo.revoke(permit_id)
        if not permit:
            raise NotFoundError("Permit", permit_id)
        return {"permit_id": permit_id, "revoked": True}
