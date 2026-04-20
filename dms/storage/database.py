"""SQLAlchemy engine, session, and base for SQLite.

Uses sync SQLAlchemy (not async) per Architecture doc §1.4 — SQLite on a
single-user device does not benefit from async DB access.

SQLite pragmas: WAL mode for concurrent reads, foreign keys enabled.
"""

from __future__ import annotations

import logging
from pathlib import Path

from sqlalchemy import MetaData, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import NullPool

logger = logging.getLogger(__name__)

_DEFAULT_DB_DIR = Path(__file__).resolve().parent.parent.parent / "data"

# Naming conventions required for Alembic batch mode with SQLite
_NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """SQLAlchemy declarative base for all DMS models."""

    metadata = MetaData(naming_convention=_NAMING_CONVENTION)


def _set_sqlite_pragmas(dbapi_connection, connection_record) -> None:  # noqa: ANN001
    """Set SQLite pragmas on every new connection."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA synchronous=NORMAL")
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA busy_timeout=5000")
    cursor.execute("PRAGMA cache_size=-64000")
    cursor.close()


def create_engine(db_path: Path | None = None) -> Engine:
    """Create a SQLAlchemy engine for SQLite.

    Args:
        db_path: Path to the SQLite database file.
                 Defaults to data/dms.db in the project root.
    """
    from sqlalchemy import create_engine as sa_create_engine

    if db_path is None:
        _DEFAULT_DB_DIR.mkdir(parents=True, exist_ok=True)
        db_path = _DEFAULT_DB_DIR / "dms.db"

    url = f"sqlite:///{db_path}"
    engine = sa_create_engine(
        url,
        connect_args={"check_same_thread": False},
        poolclass=NullPool,
    )

    event.listen(engine, "connect", _set_sqlite_pragmas)
    logger.info("Database engine created: %s", url)
    return engine


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Create a session factory bound to the given engine."""
    return sessionmaker(bind=engine, autocommit=False, autoflush=False)


def init_db(engine: Engine) -> None:
    """Create all tables if they don't exist."""
    Base.metadata.create_all(bind=engine)
    logger.info("Database tables initialized")
