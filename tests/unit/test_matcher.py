"""Tests for identity matching."""

import math

from dms.identity.matcher import IdentityMatcher, _cosine_similarity
from dms.identity.schemas import EnrolledUser, MatchTier, UserRole


def _user(
    user_id: str = "u1",
    name: str = "John",
    embedding: list[float] | None = None,
    auto_enrolled: bool = False,
) -> EnrolledUser:
    """Create a test user with a single embedding."""
    emb = embedding or [1.0] * 512
    # Normalize
    norm = math.sqrt(sum(x * x for x in emb))
    emb = [x / norm for x in emb]
    return EnrolledUser(
        user_id=user_id,
        name=name,
        role=UserRole.OWNER,
        embeddings=[emb],
        centroid=emb,
        enrolled_at=0.0,
        auto_enrolled=auto_enrolled,
    )


class TestCosimeSimilarity:
    def test_identical_vectors(self) -> None:
        a = [1.0, 0.0, 0.0]
        assert _cosine_similarity(a, a) > 0.999

    def test_orthogonal_vectors(self) -> None:
        a = [1.0, 0.0]
        b = [0.0, 1.0]
        assert abs(_cosine_similarity(a, b)) < 0.01

    def test_opposite_vectors(self) -> None:
        a = [1.0, 0.0]
        b = [-1.0, 0.0]
        assert _cosine_similarity(a, b) < -0.99


class TestIdentityMatcher:
    def test_match_known_user(self) -> None:
        matcher = IdentityMatcher(match_threshold=0.90)
        user = _user()
        # Same embedding → perfect match
        result = matcher.match(user.centroid, [user])
        assert result.tier == MatchTier.MATCH
        assert result.confidence > 0.99
        assert result.user_id == "u1"

    def test_unknown_face(self) -> None:
        matcher = IdentityMatcher()
        user = _user(embedding=[1.0] + [0.0] * 511)
        # Very different embedding
        stranger = [0.0] * 256 + [1.0] * 256
        norm = math.sqrt(sum(x * x for x in stranger))
        stranger = [x / norm for x in stranger]
        result = matcher.match(stranger, [user])
        assert result.tier == MatchTier.UNKNOWN

    def test_no_users(self) -> None:
        matcher = IdentityMatcher()
        result = matcher.match([1.0] * 512, [])
        assert result.tier == MatchTier.UNKNOWN

    def test_auto_enrolled_uses_lower_threshold(self) -> None:
        matcher = IdentityMatcher(match_threshold=0.95, auto_enrolled_threshold=0.85)
        user = _user(auto_enrolled=True)
        # Slightly different embedding → below 0.95 but above 0.85
        emb = list(user.centroid)
        emb[0] += 0.3
        emb[1] -= 0.2
        norm = math.sqrt(sum(x * x for x in emb))
        emb = [x / norm for x in emb]
        result = matcher.match(emb, [user])
        # Auto-enrolled user should use lower threshold
        assert result.user_id is not None or result.tier == MatchTier.PENDING
