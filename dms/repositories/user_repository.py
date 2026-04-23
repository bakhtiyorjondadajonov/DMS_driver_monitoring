"""User-specific repository."""

from __future__ import annotations

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from dms.repositories.base import BaseRepository
from dms.storage.models.user import UserEmbeddingModel, UserModel


class UserRepository(BaseRepository[UserModel]):
    """Repository for enrolled users."""

    def __init__(self, db: Session) -> None:
        super().__init__(UserModel, db)

    def has_any_users(self) -> bool:
        """Check if at least one user is enrolled."""
        stmt = select(UserModel).limit(1)
        return self.db.scalars(stmt).first() is not None

    def get_all_users(self) -> list[UserModel]:
        """Get all enrolled users."""
        stmt = select(UserModel).order_by(UserModel.enrolled_at.desc())
        return list(self.db.scalars(stmt).all())

    def add_embedding(
        self, user_id: str, embedding: bytes, created_at: float,
    ) -> UserEmbeddingModel:
        """Add a face embedding for a user."""
        emb = UserEmbeddingModel(
            user_id=user_id, embedding=embedding, created_at=created_at,
        )
        self.db.add(emb)
        self.db.flush()
        return emb

    def update_photo(self, user_id: str, photo_path: str) -> None:
        """Update a user's profile photo path."""
        user = self.get(user_id)
        if user:
            user.profile_photo_path = photo_path
            self.db.flush()

    def get_embedding_count(self, user_id: str) -> int:
        """Count embeddings for a user (efficient SQL COUNT)."""
        stmt = (
            select(func.count())
            .select_from(UserEmbeddingModel)
            .where(UserEmbeddingModel.user_id == user_id)
        )
        return self.db.scalar(stmt) or 0

    def delete_all_users(self) -> int:
        """Delete all users and their embeddings (bulk delete)."""
        count = self.db.scalar(
            select(func.count()).select_from(UserModel),
        ) or 0
        self.db.execute(delete(UserEmbeddingModel))
        self.db.execute(delete(UserModel))
        self.db.flush()
        return count
