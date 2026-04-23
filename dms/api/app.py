"""FastAPI application factory.

Uses lifespan events (modern pattern) for startup/shutdown.
CORS configured for dashboard development on localhost:5173.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from dms import __version__
from dms.api.dependencies import set_event_bus, set_session_factory
from dms.api.exceptions import DMSError, dms_error_handler
from dms.api.v1.endpoints.status import set_start_time
from dms.api.v1.router import protected_router, v1_router
from dms.api.ws.hub import ConnectionManager
from dms.api.ws.live import router as ws_router
from dms.config import get_settings
from dms.runtime.db_writer import DBWriter
from dms.runtime.event_bus import EventBus
from dms.runtime.pipeline import PipelineRunner
from dms.storage.database import create_engine, create_session_factory, init_db

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):  # noqa: ANN201
    """Application lifespan: startup and shutdown."""
    logger.info("DMS API starting up...")
    settings = get_settings()

    # Database — import models so Base.metadata knows about all tables
    import dms.storage.models  # noqa: F401

    engine = create_engine()
    init_db(engine)
    session_factory = create_session_factory(engine)
    set_session_factory(session_factory)

    # Device pairing
    from dms.repositories.token_repository import TokenRepository
    from dms.services.pairing_service import PairingService

    pairing_service = PairingService()
    # Check if first boot (no tokens / no users)
    from dms.repositories.user_repository import UserRepository

    db = session_factory()
    try:
        has_tokens = TokenRepository(db).has_any_tokens()
        has_users = UserRepository(db).has_any_users()
    finally:
        db.close()

    if not has_tokens:
        code = pairing_service.generate_code()
        print(f"\n{'='*50}")
        print(f"  SETUP CODE: {code}")
        print("  Valid for 10 minutes")
        print("  Enter this code in the dashboard to pair")
        print(f"{'='*50}\n")
    else:
        logger.info("Device already paired (tokens exist)")

    app.state.pairing_service = pairing_service

    # Event bus
    event_bus = EventBus()
    set_event_bus(event_bus)

    # WebSocket connection manager
    ws_hz = settings.network.ws_downsample_hz
    manager = ConnectionManager(downsample_hz=ws_hz)
    app.state.connection_manager = manager

    # Bridge: AI thread → EventBus → async queue → WebSocket broadcast
    loop = asyncio.get_running_loop()

    def _on_telemetry(event_type: str, data: dict) -> None:  # noqa: ARG001
        """Sync handler called from AI thread — enqueues to async broadcast."""
        manager.enqueue_from_thread(data, loop)

    event_bus.subscribe("telemetry", _on_telemetry)

    # DB writer — batched event persistence
    db_writer = DBWriter(session_factory)
    event_bus.subscribe("session_started", db_writer.on_event)
    event_bus.subscribe("session_ended", db_writer.on_event)
    event_bus.subscribe("safety_event", db_writer.on_event)
    event_bus.subscribe("auth_event", db_writer.on_event)
    event_bus.subscribe("minute_aggregation", db_writer.on_event)
    db_writer.start()

    # Push notifications
    notif_service = None
    if settings.notification.enabled:
        from dms.notifications.firebase import FirebaseNotifier

        notifier = FirebaseNotifier(
            settings.notification.firebase_credentials_path,
            ttl_seconds=settings.notification.ttl_seconds,
        )
    else:
        from dms.notifications.mock import MockNotifier

        notifier = MockNotifier()

    from dms.notifications.service import NotificationService

    notif_service = NotificationService(
        notifier, session_factory,
        max_attempts=settings.notification.retry_max_attempts,
    )
    event_bus.subscribe("safety_event", notif_service.on_safety_event)
    event_bus.subscribe("auth_event", notif_service.on_auth_event)
    notif_service.start()

    # Start broadcast background task
    broadcast_task = asyncio.create_task(manager.start_broadcast_loop())

    # Start AI pipeline — only if device is paired and has enrolled users
    import os

    show_preview = os.environ.get("DMS_SHOW_PREVIEW", "") == "1"
    pipeline_runner = PipelineRunner(event_bus, show_preview=show_preview)
    if has_tokens and has_users:
        pipeline_runner.start()
        logger.info("Pipeline auto-started (paired + users enrolled)")
    else:
        logger.info("Pipeline deferred (paired=%s, users=%s)", has_tokens, has_users)

    # Auto-start pipeline when first user enrolls
    def _on_user_enrolled(event_type: str, data: dict) -> None:  # noqa: ARG001
        if not pipeline_runner.is_running:
            logger.info("First user enrolled — starting AI pipeline")
            pipeline_runner.start()

    # Stop pipeline when all users are deleted
    def _on_all_users_deleted(event_type: str, data: dict) -> None:  # noqa: ARG001
        if pipeline_runner.is_running:
            logger.info("All users deleted — stopping AI pipeline")
            pipeline_runner.stop()

    event_bus.subscribe("user_enrolled", _on_user_enrolled)
    event_bus.subscribe("all_users_deleted", _on_all_users_deleted)

    app.state.engine = engine
    app.state.event_bus = event_bus
    app.state.db_writer = db_writer
    app.state.notif_service = notif_service
    app.state.pipeline_runner = pipeline_runner

    set_start_time()
    logger.info("DMS API ready (WS at %d Hz)", ws_hz)
    yield

    # Shutdown
    logger.info("DMS API shutting down...")
    pipeline_runner.stop()
    if notif_service:
        notif_service.stop()
    db_writer.stop()
    broadcast_task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await broadcast_task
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

    # Exception handlers
    app.add_exception_handler(DMSError, dms_error_handler)

    # Routes — public + protected + websocket
    app.include_router(v1_router)          # Public: status, setup
    app.include_router(protected_router)   # Protected: users, permits, etc.
    app.include_router(ws_router)

    # Static files for photos (user profiles, event thumbnails)
    from pathlib import Path

    from fastapi.staticfiles import StaticFiles

    photos_dir = Path(__file__).resolve().parent.parent.parent / "data" / "photos"
    photos_dir.mkdir(parents=True, exist_ok=True)
    app.mount("/static/photos", StaticFiles(directory=str(photos_dir)), name="photos")

    return app
