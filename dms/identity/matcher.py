"""Face embedding matching with confidence tiers.

Uses cosine similarity against enrolled user centroids (fast),
then individual embeddings for close matches (precise).
"""

from __future__ import annotations

import math

from dms.identity.schemas import EnrolledUser, MatchResult, MatchTier


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    """Compute cosine similarity between two normalized vectors."""
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(x * x for x in b))
    if norm_a < 1e-8 or norm_b < 1e-8:
        return 0.0
    return dot / (norm_a * norm_b)


class IdentityMatcher:
    """Matches face embeddings against enrolled users.

    Two-stage matching:
    1. Compare against each user's centroid (fast screening)
    2. For close matches, compare against individual embeddings (precise)
    """

    def __init__(
        self,
        match_threshold: float = 0.90,
        pending_threshold: float = 0.70,
        auto_enrolled_threshold: float = 0.88,
    ) -> None:
        self._match_thresh = match_threshold
        self._pending_thresh = pending_threshold
        self._auto_thresh = auto_enrolled_threshold

    def match(
        self,
        embedding: list[float],
        users: list[EnrolledUser],
    ) -> MatchResult:
        """Match an embedding against all enrolled users.

        Returns the best match with confidence and tier.
        """
        if not users:
            return MatchResult(tier=MatchTier.UNKNOWN)

        best_user: EnrolledUser | None = None
        best_score: float = 0.0

        # Stage 1: centroid screening
        for user in users:
            score = _cosine_similarity(embedding, user.centroid)
            if score > best_score:
                best_score = score
                best_user = user

        # Stage 2: if close to pending threshold, check individual embeddings
        if best_user and best_score >= self._pending_thresh * 0.9:
            max_individual = max(
                _cosine_similarity(embedding, emb)
                for emb in best_user.embeddings
            )
            if max_individual > best_score:
                best_score = max_individual

        if best_user is None:
            return MatchResult(tier=MatchTier.UNKNOWN)

        # Determine tier
        thresh = (
            self._auto_thresh if best_user.auto_enrolled else self._match_thresh
        )
        if best_score >= thresh:
            tier = MatchTier.MATCH
        elif best_score >= self._pending_thresh:
            tier = MatchTier.PENDING
        else:
            tier = MatchTier.UNKNOWN

        return MatchResult(
            user_id=best_user.user_id if tier != MatchTier.UNKNOWN else None,
            user_name=best_user.name if tier != MatchTier.UNKNOWN else None,
            confidence=round(best_score, 4),
            tier=tier,
        )
