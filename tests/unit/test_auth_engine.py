"""Tests for authorization engine."""

from dms.authorization.engine import AuthorizationEngine
from dms.authorization.permits import PermitManager
from dms.authorization.schemas import AuthState
from dms.identity.schemas import IdentityResult, MatchResult, MatchTier, UserRole


class TestAuthorizationEngine:
    def test_starts_identifying(self) -> None:
        pm = PermitManager()
        engine = AuthorizationEngine(pm)
        assert engine.current_state == AuthState.IDENTIFYING

    def test_owner_recognized(self) -> None:
        pm = PermitManager()
        engine = AuthorizationEngine(pm)
        identity = IdentityResult(
            match=MatchResult(
                user_id="u1", user_name="Owner", confidence=0.95, tier=MatchTier.MATCH,
            ),
            liveness=True,
        )
        event = engine.update(
            identity, committed_user_id="u1",
            committed_user_role=UserRole.OWNER, timestamp_s=1.0,
        )
        assert engine.current_state == AuthState.OWNER
        assert event is not None
        assert event.state == AuthState.OWNER

    def test_unknown_driver(self) -> None:
        pm = PermitManager()
        engine = AuthorizationEngine(pm)
        identity = IdentityResult(
            match=MatchResult(confidence=0.3, tier=MatchTier.UNKNOWN),
        )
        engine.update(
            identity, committed_user_id=None,
            committed_user_role=None, timestamp_s=1.0,
        )
        assert engine.current_state == AuthState.UNKNOWN

    def test_spoof_suspected(self) -> None:
        pm = PermitManager()
        engine = AuthorizationEngine(pm)
        identity = IdentityResult(liveness=False)
        engine.update(
            identity, committed_user_id=None,
            committed_user_role=None, timestamp_s=1.0,
        )
        assert engine.current_state == AuthState.SPOOF_SUSPECTED

    def test_occlusion_timeout(self) -> None:
        pm = PermitManager()
        engine = AuthorizationEngine(pm, occlusion_timeout_s=5.0)
        # Start identifying, then sunglasses
        for i in range(10):
            engine.update(
                None, committed_user_id=None,
                committed_user_role=None, timestamp_s=float(i),
                occlusion=True,
            )
        assert engine.current_state == AuthState.OCCLUDED_UNVERIFIED

    def test_behavioral_continuity(self) -> None:
        """Identified before sunglasses → keeps identity."""
        pm = PermitManager()
        engine = AuthorizationEngine(pm)

        # First: recognize as owner
        identity = IdentityResult(
            match=MatchResult(
                user_id="u1", user_name="Owner", confidence=0.95, tier=MatchTier.MATCH,
            ),
            liveness=True,
        )
        engine.update(
            identity, committed_user_id="u1",
            committed_user_role=UserRole.OWNER, timestamp_s=1.0,
        )
        assert engine.current_state == AuthState.OWNER

        # Then: sunglasses on — should stay OWNER
        for i in range(20):
            engine.update(
                None, committed_user_id="u1",
                committed_user_role=UserRole.OWNER, timestamp_s=2.0 + float(i),
                occlusion=True,
            )
        assert engine.current_state == AuthState.OWNER

    def test_authorized_with_permit(self) -> None:
        pm = PermitManager()
        pm.grant("u2", "24h", "u1")
        engine = AuthorizationEngine(pm)
        identity = IdentityResult(
            match=MatchResult(
                user_id="u2", user_name="Friend", confidence=0.92, tier=MatchTier.MATCH,
            ),
            liveness=True,
        )
        engine.update(
            identity, committed_user_id="u2",
            committed_user_role=UserRole.FRIEND, timestamp_s=1.0,
        )
        assert engine.current_state == AuthState.AUTHORIZED
