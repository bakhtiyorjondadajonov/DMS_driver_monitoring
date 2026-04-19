"""Tests for identity debouncing."""

from dms.identity.debounce import IdentityDebouncer
from dms.identity.schemas import MatchResult, MatchTier


def _match(user_id: str = "u1", name: str = "John") -> MatchResult:
    return MatchResult(
        user_id=user_id, user_name=name, confidence=0.95, tier=MatchTier.MATCH,
    )


class TestIdentityDebouncer:
    def test_commits_after_debounce(self) -> None:
        db = IdentityDebouncer(debounce_duration_s=2.0)
        m = _match()
        # Feed same identity for 2.5 seconds
        for i in range(25):
            db.update(m, timestamp_s=i * 0.1)
        assert db.committed_identity == "u1"
        assert db.committed_name == "John"

    def test_does_not_commit_before_debounce(self) -> None:
        db = IdentityDebouncer(debounce_duration_s=5.0)
        m = _match()
        for i in range(40):  # 4 seconds
            db.update(m, timestamp_s=i * 0.1)
        assert db.committed_identity is None

    def test_flickering_identity_does_not_commit(self) -> None:
        db = IdentityDebouncer(debounce_duration_s=2.0)
        m1 = _match("u1", "John")
        m2 = _match("u2", "Jane")
        # Alternate between two identities
        for i in range(30):
            m = m1 if i % 2 == 0 else m2
            db.update(m, timestamp_s=i * 0.1)
        assert db.committed_identity is None

    def test_occlusion_freezes_identity(self) -> None:
        db = IdentityDebouncer(debounce_duration_s=1.0)
        m = _match()
        # Commit identity
        for i in range(15):
            db.update(m, timestamp_s=i * 0.1)
        assert db.committed_identity == "u1"

        # Occlusion starts — identity should stay
        for i in range(20):
            db.update(None, timestamp_s=2.0 + i * 0.1, occlusion=True)
        assert db.committed_identity == "u1"

    def test_face_gone_timeout_resets(self) -> None:
        db = IdentityDebouncer(debounce_duration_s=1.0, face_gone_timeout_s=5.0)
        m = _match()
        # Commit identity
        for i in range(15):
            db.update(m, timestamp_s=i * 0.1)
        assert db.committed_identity == "u1"

        # Face disappears for 6 seconds
        db.update(None, timestamp_s=2.0, face_detected=False)
        db.update(None, timestamp_s=8.0, face_detected=False)
        assert db.committed_identity is None

    def test_unknown_keeps_committed(self) -> None:
        db = IdentityDebouncer(debounce_duration_s=1.0)
        m = _match()
        # Commit identity
        for i in range(15):
            db.update(m, timestamp_s=i * 0.1)
        assert db.committed_identity == "u1"

        # Unknown frames don't clear committed identity
        unknown = MatchResult(tier=MatchTier.UNKNOWN)
        for i in range(10):
            db.update(unknown, timestamp_s=2.0 + i * 0.1)
        # Short burst of UNKNOWN keeps committed identity (within timeout)
        assert db.committed_identity == "u1"


class TestConfidenceMonitoring:
    def test_strong_after_commit(self) -> None:
        db = IdentityDebouncer(debounce_duration_s=1.0)
        m = _match()
        for i in range(15):
            db.update(m, timestamp_s=i * 0.1)
        assert db.committed_identity == "u1"
        assert db.confidence_status.value == "strong"

    def test_weakening_on_unknown(self) -> None:
        db = IdentityDebouncer(debounce_duration_s=1.0, weakening_timeout_s=5.0)
        m = _match()
        for i in range(15):
            db.update(m, timestamp_s=i * 0.1)
        assert db.committed_identity == "u1"

        # Face covered → recognition returns UNKNOWN
        unknown = MatchResult(tier=MatchTier.UNKNOWN, confidence=0.1)
        db.update(unknown, timestamp_s=2.0)
        assert db.confidence_status.value == "weakening"
        # Identity still committed during weakening
        assert db.committed_identity == "u1"

    def test_lost_after_timeout(self) -> None:
        db = IdentityDebouncer(debounce_duration_s=1.0, weakening_timeout_s=5.0)
        m = _match()
        for i in range(15):
            db.update(m, timestamp_s=i * 0.1)
        assert db.committed_identity == "u1"

        # UNKNOWN for 6 seconds → identity lost
        unknown = MatchResult(tier=MatchTier.UNKNOWN, confidence=0.1)
        lost_seen = False
        for i in range(20):
            db.update(unknown, timestamp_s=2.0 + i * 0.5)
            if db.confidence_status.value == "lost":
                lost_seen = True
                break
        assert lost_seen, "LOST status should be observable"
        assert db.committed_identity is None

    def test_recovers_when_face_returns(self) -> None:
        db = IdentityDebouncer(debounce_duration_s=1.0, weakening_timeout_s=10.0)
        m = _match()
        for i in range(15):
            db.update(m, timestamp_s=i * 0.1)

        # Brief UNKNOWN → weakening
        unknown = MatchResult(tier=MatchTier.UNKNOWN, confidence=0.1)
        db.update(unknown, timestamp_s=3.0)
        assert db.confidence_status.value == "weakening"

        # Face comes back → strong again
        db.update(m, timestamp_s=4.0)
        assert db.confidence_status.value == "strong"
        assert db.committed_identity == "u1"
