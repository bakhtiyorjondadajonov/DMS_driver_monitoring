"""Identity recognition: face embeddings, matching, liveness detection."""

from dms.identity.debounce import IdentityDebouncer
from dms.identity.embedder import FaceEmbedder
from dms.identity.liveness import LivenessDetector
from dms.identity.matcher import IdentityMatcher
from dms.identity.schemas import EnrolledUser, IdentityResult, MatchResult, MatchTier, UserRole
from dms.identity.store import UserStore

__all__ = [
    "EnrolledUser",
    "FaceEmbedder",
    "IdentityDebouncer",
    "IdentityMatcher",
    "IdentityResult",
    "LivenessDetector",
    "MatchResult",
    "MatchTier",
    "UserRole",
    "UserStore",
]
