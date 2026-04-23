"""Identity debouncing with confidence monitoring.

Requires consistent recognition before committing identity.
After commitment, monitors confidence and resets if it drops.
"""

from __future__ import annotations

import logging
from collections import deque
from enum import StrEnum

from dms.identity.schemas import MatchResult, MatchTier

logger = logging.getLogger(__name__)


class ConfidenceStatus(StrEnum):
    """Status of identity verification confidence."""

    STRONG = "strong"
    WEAKENING = "weakening"
    LOST = "lost"
    NONE = "none"  # no identity committed


class IdentityDebouncer:
    """Requires sustained identity match before committing.

    After commitment, continuously monitors recognition confidence.
    If confidence drops (face covered, different person), warns then resets.
    """

    def __init__(
        self,
        debounce_duration_s: float = 5.0,
        face_gone_timeout_s: float = 10.0,
        weakening_timeout_s: float = 5.0,
    ) -> None:
        self._debounce_s = debounce_duration_s
        self._face_gone_timeout_s = face_gone_timeout_s
        self._weakening_timeout_s = weakening_timeout_s

        self._candidate_id: str | None = None
        self._candidate_since: float | None = None
        self._committed_id: str | None = None
        self._committed_name: str | None = None
        self._last_face_seen: float | None = None

        # Confidence monitoring
        self._confidence_buffer: deque[float] = deque(maxlen=10)
        self._low_confidence_since: float | None = None
        self._confidence_status = ConfidenceStatus.NONE
        self._unknown_streak: int = 0

    @property
    def committed_identity(self) -> str | None:
        return self._committed_id

    @property
    def committed_name(self) -> str | None:
        return self._committed_name

    @property
    def is_unknown_persistent(self) -> bool:
        """True if we've seen 3+ consecutive unknown matches with no committed identity."""
        return self._committed_id is None and self._unknown_streak >= 3

    @property
    def confidence_status(self) -> ConfidenceStatus:
        """Current verification confidence status."""
        return self._confidence_status

    def update(
        self,
        match: MatchResult | None,
        timestamp_s: float,
        *,
        occlusion: bool = False,
        face_detected: bool = True,
    ) -> str | None:
        """Process a match result and return committed identity."""
        # No face → check timeout
        if not face_detected:
            if self._last_face_seen is not None:
                gone = timestamp_s - self._last_face_seen
                if gone >= self._face_gone_timeout_s:
                    self._reset_all()
            return self._committed_id

        self._last_face_seen = timestamp_s

        # Occlusion → freeze identity
        if occlusion:
            return self._committed_id

        # No match result this frame
        if match is None:
            return self._committed_id

        # Track confidence for committed identity
        if self._committed_id is not None:
            self._update_confidence(match, timestamp_s)

        # Unknown match — if no one is committed, track unknown streak
        if match.tier == MatchTier.UNKNOWN:
            self._candidate_id = None
            self._candidate_since = None
            # If no committed identity, count consecutive unknowns
            if self._committed_id is None:
                self._unknown_streak += 1
            return self._committed_id

        # Got a candidate — reset unknown streak
        self._unknown_streak = 0
        user_id = match.user_id

        if user_id != self._candidate_id:
            self._candidate_id = user_id
            self._candidate_since = timestamp_s
        elif self._candidate_since is not None:
            elapsed = timestamp_s - self._candidate_since
            if elapsed >= self._debounce_s:
                if self._committed_id != user_id:
                    logger.info("Identity committed: %s (%s)", match.user_name, user_id)
                self._committed_id = user_id
                self._committed_name = match.user_name
                self._confidence_status = ConfidenceStatus.STRONG
                self._low_confidence_since = None
                self._confidence_buffer.clear()

        return self._committed_id

    def _update_confidence(self, match: MatchResult, timestamp_s: float) -> None:
        """Monitor confidence after identity is committed."""
        self._confidence_buffer.append(match.confidence)

        # Check if the matched user is still the committed user
        is_same_user = match.user_id == self._committed_id and match.tier == MatchTier.MATCH
        is_unknown = match.tier == MatchTier.UNKNOWN

        if is_same_user:
            # Still recognized — confidence is strong
            self._low_confidence_since = None
            self._confidence_status = ConfidenceStatus.STRONG
        elif is_unknown or match.confidence < 0.70:
            # Can't recognize or low confidence
            if self._low_confidence_since is None:
                self._low_confidence_since = timestamp_s
                self._confidence_status = ConfidenceStatus.WEAKENING
                logger.info("Verification weakening for %s", self._committed_name)
            else:
                elapsed = timestamp_s - self._low_confidence_since
                if elapsed >= self._weakening_timeout_s:
                    # Too long without verification — reset identity
                    logger.warning(
                        "Identity lost: %s (no verification for %.1fs)",
                        self._committed_name, elapsed,
                    )
                    # Set LOST before reset so callers see the transition
                    self._committed_id = None
                    self._committed_name = None
                    self._candidate_id = None
                    self._candidate_since = None
                    self._confidence_buffer.clear()
                    self._low_confidence_since = None
                    self._confidence_status = ConfidenceStatus.LOST
                else:
                    self._confidence_status = ConfidenceStatus.WEAKENING

    def _reset_all(self) -> None:
        self._candidate_id = None
        self._candidate_since = None
        self._committed_id = None
        self._committed_name = None
        self._last_face_seen = None
        self._confidence_buffer.clear()
        self._low_confidence_since = None
        self._confidence_status = ConfidenceStatus.NONE
        self._unknown_streak = 0
        logger.info("Identity reset")

    def reset(self) -> None:
        self._reset_all()
