"""Tests for permit management."""

import time

from dms.authorization.permits import PermitManager


class TestPermitManager:
    def test_grant_and_check(self) -> None:
        pm = PermitManager()
        pm.grant("u1", "24h", "owner")
        permit = pm.check("u1")
        assert permit is not None
        assert permit.user_id == "u1"
        assert permit.duration_label == "24h"

    def test_permanent_permit(self) -> None:
        pm = PermitManager()
        pm.grant("u1", "permanent", "owner")
        permit = pm.check("u1")
        assert permit is not None
        assert permit.expires_at is None

    def test_no_permit_returns_none(self) -> None:
        pm = PermitManager()
        assert pm.check("u1") is None

    def test_revoke(self) -> None:
        pm = PermitManager()
        permit = pm.grant("u1", "24h", "owner")
        assert pm.revoke(permit.permit_id)
        assert pm.check("u1") is None

    def test_expired_permit(self) -> None:
        pm = PermitManager()
        # Grant a permit (not the one we're testing)
        pm.grant("u1", "1h", "owner")
        # Manually create an expired permit
        from dms.authorization.schemas import Permit

        expired = Permit(
            permit_id="expired-1",
            user_id="u2",
            granted_at=time.time() - 7200,
            expires_at=time.time() - 3600,
            duration_label="1h",
            granted_by="owner",
        )
        pm._permits.append(expired)
        assert pm.check("u2") is None
        assert pm.has_expired_permit("u2")
