"""Token-specific repository."""

from __future__ import annotations

import time

from sqlalchemy import select
from sqlalchemy.orm import Session

from dms.repositories.base import BaseRepository
from dms.storage.models.token import TokenModel


class TokenRepository(BaseRepository[TokenModel]):
    """Repository for API authentication tokens."""

    def __init__(self, db: Session) -> None:
        super().__init__(TokenModel, db)

    def validate_token(self, token_hash: str) -> TokenModel | None:
        """Find a token by its SHA-256 hash. Updates last_used_at."""
        stmt = select(TokenModel).where(TokenModel.token_hash == token_hash)
        token = self.db.scalars(stmt).first()
        if token:
            token.last_used_at = time.time()
            self.db.flush()
        return token

    def has_any_tokens(self) -> bool:
        """Check if any tokens exist (for first-boot detection)."""
        stmt = select(TokenModel).limit(1)
        return self.db.scalars(stmt).first() is not None

    def create_token(
        self, token_id: str, token_hash: str, label: str | None = None,
    ) -> TokenModel:
        """Create a new token record."""
        return self.create(
            token_id=token_id,
            token_hash=token_hash,
            created_at=time.time(),
            label=label,
        )
