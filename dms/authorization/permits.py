"""Time-limited driving permit management."""

from __future__ import annotations

import logging
import time
import uuid

from dms.authorization.schemas import Permit

logger = logging.getLogger(__name__)

# Duration presets in seconds
DURATION_MAP: dict[str, float | None] = {
    "1h": 3600,
    "8h": 28800,
    "24h": 86400,
    "7d": 604800,
    "permanent": None,
}

# Grace period after expiry before re-alerting
_GRACE_PERIOD_S = 300.0  # 5 minutes


class PermitManager:
    """Manages time-limited driving permits.

    For Phase 1.6, permits are stored in-memory.
    Phase 2 will persist to SQLite.
    """

    def __init__(self) -> None:
        self._permits: list[Permit] = []

    def grant(
        self,
        user_id: str,
        duration_label: str,
        granted_by: str,
    ) -> Permit:
        """Grant a new permit to a user."""
        if duration_label not in DURATION_MAP:
            valid = ", ".join(DURATION_MAP.keys())
            raise ValueError(
                f"Invalid duration '{duration_label}'. Must be one of: {valid}"
            )
        now = time.time()
        duration_s = DURATION_MAP[duration_label]
        expires_at = now + duration_s if duration_s is not None else None

        permit = Permit(
            permit_id=str(uuid.uuid4()),
            user_id=user_id,
            granted_at=now,
            expires_at=expires_at,
            duration_label=duration_label,
            granted_by=granted_by,
        )
        self._permits.append(permit)
        logger.info(
            "Permit granted: user=%s, duration=%s, expires=%s",
            user_id,
            duration_label,
            expires_at,
        )
        return permit

    def check(self, user_id: str) -> Permit | None:
        """Check if a user has an active (non-expired, non-revoked) permit.

        Returns the active permit or None.
        """
        now = time.time()
        for permit in reversed(self._permits):
            if permit.user_id != user_id:
                continue
            if permit.revoked:
                continue
            if permit.expires_at is not None and now > permit.expires_at:
                continue
            return permit
        return None

    def has_expired_permit(self, user_id: str) -> bool:
        """Check if a user has any expired (but not revoked) permits."""
        now = time.time()
        for permit in self._permits:
            if permit.user_id != user_id:
                continue
            if permit.revoked:
                continue
            if permit.expires_at is not None and now > permit.expires_at:
                return True
        return False

    def revoke(self, permit_id: str) -> bool:
        """Revoke a permit by ID. Returns True if found and revoked."""
        for i, permit in enumerate(self._permits):
            if permit.permit_id == permit_id and not permit.revoked:
                self._permits[i] = permit.model_copy(update={"revoked": True})
                logger.info("Permit revoked: %s", permit_id)
                return True
        return False

    def get_all(self) -> list[Permit]:
        """Return all permits (for display/debugging)."""
        return list(self._permits)
