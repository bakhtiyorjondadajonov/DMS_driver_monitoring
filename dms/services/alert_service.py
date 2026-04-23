"""Alert classification service."""

from __future__ import annotations

import logging
import shutil
import time
import uuid
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from dms.api.exceptions import DMSValidationError, NotFoundError
from dms.repositories.user_repository import UserRepository
from dms.runtime.event_bus import EventBus
from dms.storage.models.event import EventModel

logger = logging.getLogger(__name__)

_PHOTOS_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "photos"


class AlertService:
    """Handles alert listing and owner classification responses."""

    def __init__(self, db: Session, event_bus: EventBus | None = None) -> None:
        self._db = db
        self._event_bus = event_bus

    def list_alerts(self, limit: int = 50) -> list[dict]:
        """List recent alerts (auth + safety events)."""
        stmt = (
            select(EventModel)
            .where(EventModel.kind.in_(["safety", "authorization"]))
            .order_by(EventModel.timestamp_ms.desc())
            .limit(limit)
        )
        events = list(self._db.scalars(stmt).all())
        return [self._to_dict(e) for e in events]

    def get_alert(self, event_id: int) -> dict:
        """Get alert details."""
        event = self._db.get(EventModel, event_id)
        if not event:
            raise NotFoundError("Alert", str(event_id))
        return self._to_dict(event)

    def classify(
        self,
        event_id: int,
        action: str,
        name: str | None = None,
    ) -> dict:
        """Owner responds to an alert."""
        event = self._db.get(EventModel, event_id)
        if not event:
            raise NotFoundError("Alert", str(event_id))

        # Prevent duplicate classifications
        if event.classified_action is not None:
            raise DMSValidationError(
                f"Alert {event_id} already classified as '{event.classified_action}'",
            )

        enrolled_user_id = None

        if action in ("enroll_as_friend", "enroll_as_family"):
            if not name:
                raise DMSValidationError("Name is required for enrollment")

            role = "friend" if action == "enroll_as_friend" else "family"
            user_id = str(uuid.uuid4())
            now = time.time()

            repo = UserRepository(self._db)
            repo.create(
                user_id=user_id,
                name=name,
                role=role,
                enrolled_at=now,
                auto_enrolled=1,
            )

            # Copy thumbnail to user's photo directory
            thumb_abs = _PHOTOS_DIR / event.thumbnail_path if event.thumbnail_path else None
            embedding_count = 0
            if thumb_abs and thumb_abs.is_file():
                user_dir = _PHOTOS_DIR / "users" / user_id
                user_dir.mkdir(parents=True, exist_ok=True)
                dest = user_dir / "profile.jpg"
                shutil.copy2(thumb_abs, dest)
                relative_path = f"users/{user_id}/profile.jpg"
                repo.update_photo(user_id, relative_path)

                # Compute embedding so user is recognizable
                from dms.services.user_service import _compute_embedding

                emb_bytes = _compute_embedding(str(dest.resolve()))
                if emb_bytes is not None:
                    repo.add_embedding(user_id, emb_bytes, now)
                    embedding_count = 1
                    logger.info("Embedding computed for %s from alert thumbnail", name)
                else:
                    logger.warning("No face detected in thumbnail for %s", name)
            else:
                logger.warning("No thumbnail available for alert %d", event_id)

            enrolled_user_id = user_id
            logger.info("Enrolled %s as %s from alert %d (embeddings=%d)",
                        name, role, event_id, embedding_count)

            # Notify pipeline to reload enrolled users
            if self._event_bus is not None and embedding_count > 0:
                self._event_bus.publish("user_enrolled", {
                    "user_id": user_id,
                    "name": name,
                })

        # Mark event as classified
        event.classified_action = action
        self._db.flush()

        return {
            "event_id": event_id,
            "action": action,
            "enrolled_user_id": enrolled_user_id,
        }

    @staticmethod
    def _to_dict(event: EventModel) -> dict:
        return {
            "event_id": event.event_id,
            "session_id": event.session_id,
            "timestamp_ms": event.timestamp_ms,
            "kind": event.kind,
            "event_type": event.event_type,
            "level": event.level,
            "payload_json": event.payload_json,
            "thumbnail_url": (
                f"/static/photos/{event.thumbnail_path}"
                if event.thumbnail_path
                else None
            ),
        }
