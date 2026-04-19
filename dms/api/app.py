"""FastAPI application factory.

Uses lifespan events (modern pattern) for startup/shutdown.
CORS configured for dashboard development on localhost:5173.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from dms import __version__
from dms.api.dependencies import set_event_bus, set_session_factory
from dms.api.exceptions import DMSError, dms_error_handler
from dms.api.v1.endpoints.status import set_start_time
from dms.api.v1.router import v1_router
from dms.runtime.event_bus import EventBus
from dms.storage.database import create_engine, create_session_factory, init_db

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):  # noqa: ANN201
    """Application lifespan: startup and shutdown."""
    logger.info("DMS API starting up...")

    # Database
    engine = create_engine()
    init_db(engine)
    session_factory = create_session_factory(engine)
    set_session_factory(session_factory)

    # Event bus
    event_bus = EventBus()
    set_event_bus(event_bus)

    app.state.engine = engine
    app.state.event_bus = event_bus

    set_start_time()
    logger.info("DMS API ready")
    yield

    # Shutdown
    logger.info("DMS API shutting down...")
    event_bus.clear()
    engine.dispose()
    logger.info("DMS API stopped")


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title="DMS — Driver Monitoring System",
        description="AI-powered driver safety monitoring and authorization API",
        version=__version__,
        lifespan=lifespan,
    )

    # CORS for dashboard development
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Exception handlers (only DMS errors — let FastAPI handle its own 404/422)
    app.add_exception_handler(DMSError, dms_error_handler)

    # Routes
    app.include_router(v1_router)

    return app
