"""Authorization state machine for driver identity verification.

7-state machine that determines whether the current driver is
authorized based on face recognition, liveness, and permits.
"""

from __future__ import annotations

import logging

from dms.authorization.permits import PermitManager
from dms.authorization.schemas import AuthEvent, AuthState
from dms.identity.schemas import IdentityResult, MatchTier, UserRole

logger = logging.getLogger(__name__)


class AuthorizationEngine:
    """Determines driver authorization from identity recognition results.

    States: IDENTIFYING → OWNER/AUTHORIZED/UNKNOWN/PENDING_REVIEW/
            SPOOF_SUSPECTED/OCCLUDED_UNVERIFIED/PERMIT_EXPIRED
    """

    def __init__(
        self,
        permit_manager: PermitManager,
        occlusion_timeout_s: float = 90.0,
        identifying_timeout_s: float = 15.0,
    ) -> None:
        self._permits = permit_manager
        self._occlusion_timeout_s = occlusion_timeout_s
        self._identifying_timeout_s = identifying_timeout_s
        self._current_state = AuthState.IDENTIFYING
        self._identified_before_occlusion = False
        self._occlusion_start_s: float | None = None
        self._identifying_since: float | None = None

    @property
    def current_state(self) -> AuthState:
        return self._current_state

    def update(
        self,
        identity: IdentityResult | None,
        committed_user_id: str | None,
        committed_user_role: UserRole | None,
        timestamp_s: float,
        *,
        occlusion: bool = False,
        face_detected: bool = True,
    ) -> AuthEvent | None:
        """Process identity result and return event on state change."""
        new_state = self._resolve_state(
            identity,
            committed_user_id,
            committed_user_role,
            timestamp_s,
            occlusion=occlusion,
            face_detected=face_detected,
        )

        if new_state == self._current_state:
            return None

        previous = self._current_state
        self._current_state = new_state

        trigger = self._describe_trigger(new_state, identity)
        logger.info("Auth state: %s -> %s (%s)", previous, new_state, trigger)

        return AuthEvent(
            state=new_state,
            previous_state=previous,
            user_id=committed_user_id,
            timestamp_ms=int(timestamp_s * 1000),
            trigger=trigger,
        )

    def _resolve_state(
        self,
        identity: IdentityResult | None,
        user_id: str | None,
        user_role: UserRole | None,
        timestamp_s: float,
        *,
        occlusion: bool,
        face_detected: bool,
    ) -> AuthState:
        """Determine the appropriate auth state."""
        # No face → stay in current state
        if not face_detected:
            return self._current_state

        # Occlusion (sunglasses)
        if occlusion:
            if self._occlusion_start_s is None:
                self._occlusion_start_s = timestamp_s
                # If already identified, keep that state
                if self._current_state in (AuthState.OWNER, AuthState.AUTHORIZED):
                    self._identified_before_occlusion = True
                    return self._current_state

            # Behavioral continuity — identified before sunglasses
            if self._identified_before_occlusion:
                return self._current_state

            # Timeout check
            elapsed = timestamp_s - self._occlusion_start_s
            if elapsed >= self._occlusion_timeout_s:
                return AuthState.OCCLUDED_UNVERIFIED

            return self._current_state
        else:
            # Occlusion cleared
            self._occlusion_start_s = None
            self._identified_before_occlusion = False

        # Liveness check
        if identity and identity.liveness is False:
            return AuthState.SPOOF_SUSPECTED

        # No committed identity yet
        if user_id is None:
            if identity and identity.match and identity.match.tier == MatchTier.PENDING:
                self._identifying_since = None
                return AuthState.PENDING_REVIEW
            if identity and identity.match and identity.match.tier == MatchTier.UNKNOWN:
                self._identifying_since = None
                return AuthState.UNKNOWN

            # Track how long we've been identifying without success
            # Only start timer after recognition has had a chance to run
            # (identity result is not None = recognition ran this frame)
            if identity is not None and self._identifying_since is None:
                self._identifying_since = timestamp_s
            elif (
                self._identifying_since is not None
                and timestamp_s - self._identifying_since >= self._identifying_timeout_s
            ):
                # Too long without identification → treat as unknown
                return AuthState.UNKNOWN

            return AuthState.IDENTIFYING

        # Have a committed identity — reset identifying timer
        self._identifying_since = None

        if user_role == UserRole.OWNER:
            return AuthState.OWNER

        # Check permit
        permit = self._permits.check(user_id)
        if permit is not None:
            return AuthState.AUTHORIZED

        # Had a permit but it expired?
        if self._permits.has_expired_permit(user_id):
            return AuthState.PERMIT_EXPIRED

        return AuthState.AUTHORIZED  # Non-owner enrolled users default to authorized

    @staticmethod
    def _describe_trigger(state: AuthState, identity: IdentityResult | None) -> str:
        triggers = {
            AuthState.IDENTIFYING: "face_detected",
            AuthState.OWNER: "owner_recognized",
            AuthState.AUTHORIZED: "authorized_user",
            AuthState.PERMIT_EXPIRED: "permit_expired",
            AuthState.UNKNOWN: "unknown_face",
            AuthState.PENDING_REVIEW: "low_confidence_match",
            AuthState.SPOOF_SUSPECTED: "liveness_failed",
            AuthState.OCCLUDED_UNVERIFIED: "occlusion_timeout",
        }
        return triggers.get(state, "unknown")

    def reset(self) -> None:
        """Reset to initial state."""
        self._current_state = AuthState.IDENTIFYING
        self._identified_before_occlusion = False
        self._occlusion_start_s = None
        self._identifying_since = None
