"""Generic CRUD repository base class."""

from __future__ import annotations

from typing import Generic, TypeVar

from sqlalchemy import select
from sqlalchemy.orm import Session

from dms.storage.database import Base

ModelType = TypeVar("ModelType", bound=Base)


class BaseRepository(Generic[ModelType]):
    """Generic CRUD repository. Subclass for domain-specific queries."""

    def __init__(self, model: type[ModelType], db: Session) -> None:
        self.model = model
        self.db = db

    def get(self, pk: str | int) -> ModelType | None:
        """Get a single record by primary key."""
        return self.db.get(self.model, pk)

    def get_all(self, *, skip: int = 0, limit: int = 100) -> list[ModelType]:
        """Get multiple records with pagination (ordered by PK desc for consistency)."""
        # Get first column as default ordering key for deterministic pagination
        pk_col = list(self.model.__table__.primary_key.columns)[0]
        stmt = select(self.model).order_by(pk_col.desc()).offset(skip).limit(limit)
        return list(self.db.scalars(stmt).all())

    def create(self, **kwargs) -> ModelType:  # noqa: ANN003
        """Create a new record. Flushes but does not commit."""
        obj = self.model(**kwargs)
        self.db.add(obj)
        self.db.flush()
        return obj

    def delete(self, obj: ModelType) -> None:
        """Delete a record. Flushes but does not commit."""
        self.db.delete(obj)
        self.db.flush()
