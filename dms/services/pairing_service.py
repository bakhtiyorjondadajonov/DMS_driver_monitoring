"""Device pairing service — setup code generation and token exchange.

Simple device pairing flow (inspired by RFC 8628):
1. First boot generates 8-char setup code
2. User enters code → gets long-lived bearer token
3. No JWT, no passwords — just token-based access
"""

from __future__ import annotations

import hashlib
import logging
import secrets
import string
import time
import uuid

from sqlalchemy.orm import Session

from dms.api.exceptions import DMSValidationError
from dms.repositories.token_repository import TokenRepository

logger = logging.getLogger(__name__)

_CODE_LENGTH = 8
_CODE_TTL_S = 600  # 10 minutes
_CODE_CHARS = string.ascii_uppercase + string.digits


class PairingService:
    """Handles setup code generation and token exchange."""

    def __init__(self) -> None:
        self._setup_code: str | None = None
        self._code_created_at: float = 0.0
        self._code_used: bool = False

    @property
    def setup_code(self) -> str | None:
        """Current setup code (None if expired or already used)."""
        if self._code_used:
            return None
        if self._setup_code and time.time() - self._code_created_at > _CODE_TTL_S:
            self._setup_code = None
            return None
        return self._setup_code

    def generate_code(self) -> str:
        """Generate a new setup code."""
        self._setup_code = "".join(
            secrets.choice(_CODE_CHARS) for _ in range(_CODE_LENGTH)
        )
        self._code_created_at = time.time()
        self._code_used = False
        logger.info(
            "Setup code generated: %s (valid for %d min)",
            self._setup_code, _CODE_TTL_S // 60,
        )
        return self._setup_code

    def exchange_code(self, code: str, db: Session, label: str | None = None) -> dict:
        """Exchange a setup code for a bearer token.

        Args:
            code: The setup code entered by the user.
            db: Database session.
            label: Optional device label ("Phone", "Laptop").

        Returns:
            Dict with token and token_id.

        Raises:
            DMSValidationError: If code is wrong or expired.
        """
        if self._code_used:
            raise DMSValidationError("Setup code already used. Restart server for a new code.")

        if self._setup_code is None:
            raise DMSValidationError("No setup code available. Restart server.")

        if time.time() - self._code_created_at > _CODE_TTL_S:
            self._setup_code = None
            raise DMSValidationError("Setup code expired. Restart server for a new code.")

        if code != self._setup_code:
            raise DMSValidationError("Invalid setup code.")

        # Generate token
        raw_token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
        token_id = str(uuid.uuid4())

        # Store in DB
        repo = TokenRepository(db)
        repo.create_token(token_id, token_hash, label)

        # Invalidate setup code
        self._code_used = True
        self._setup_code = None

        logger.info("Token issued: %s (label=%s)", token_id, label)

        return {
            "token": raw_token,
            "token_id": token_id,
        }

    @staticmethod
    def hash_token(raw_token: str) -> str:
        """Hash a raw token for DB lookup."""
        return hashlib.sha256(raw_token.encode()).hexdigest()
