"""FastAPI dependency injection for database sessions and event bus."""

from __future__ import annotations

from collections.abc import Generator

from sqlalchemy.orm import Session

from dms.runtime.event_bus import EventBus

# These are set by the app lifespan and used by Depends()
_session_factory = None
_event_bus: EventBus | None = None


def set_session_factory(factory) -> None:  # noqa: ANN001
    """Called by lifespan to register the session factory."""
    global _session_factory  # noqa: PLW0603
    _session_factory = factory


def set_event_bus(bus: EventBus) -> None:
    """Called by lifespan to register the event bus."""
    global _event_bus  # noqa: PLW0603
    _event_bus = bus


def get_db() -> Generator[Session]:
    """Yield a SQLAlchemy session, auto-commit on success, rollback on error."""
    if _session_factory is None:
        raise RuntimeError("Database not initialized")
    db = _session_factory()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def get_event_bus() -> EventBus:
    """Return the singleton event bus."""
    if _event_bus is None:
        raise RuntimeError("Event bus not initialized")
    return _event_bus
