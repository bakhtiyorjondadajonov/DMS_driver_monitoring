"""User enrollment and management service."""

from __future__ import annotations

import io
import logging
import shutil
import time
import uuid
from pathlib import Path

from fastapi import UploadFile
from PIL import Image
from sqlalchemy.orm import Session

from dms.api.exceptions import DMSValidationError, NotFoundError
from dms.repositories.user_repository import UserRepository

logger = logging.getLogger(__name__)

_PHOTOS_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "photos"
_ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp"}
_MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB
_PROFILE_SIZE = (640, 640)
_THUMB_SIZE = (160, 160)


class UserService:
    """Handles user enrollment with photo processing."""

    def __init__(self, db: Session) -> None:
        self._repo = UserRepository(db)
        self._db = db

    def list_users(self) -> list[dict]:
        """List all enrolled users."""
        users = self._repo.get_all_users()
        return [
            {
                "user_id": u.user_id,
                "name": u.name,
                "role": u.role,
                "enrolled_at": u.enrolled_at,
                "auto_enrolled": u.auto_enrolled,
                "profile_photo_url": (
                    f"/static/photos/{u.profile_photo_path}"
                    if u.profile_photo_path
                    else None
                ),
            }
            for u in users
        ]

    def get_user(self, user_id: str) -> dict:
        """Get user details."""
        user = self._repo.get(user_id)
        if not user:
            raise NotFoundError("User", user_id)
        return {
            "user_id": user.user_id,
            "name": user.name,
            "role": user.role,
            "enrolled_at": user.enrolled_at,
            "enrolled_by": user.enrolled_by,
            "auto_enrolled": user.auto_enrolled,
            "profile_photo_url": (
                f"/static/photos/{user.profile_photo_path}"
                if user.profile_photo_path
                else None
            ),
            "embedding_count": self._repo.get_embedding_count(user.user_id),
        }

    async def enroll(
        self,
        name: str,
        role: str,
        photos: list[UploadFile],
    ) -> dict:
        """Enroll a new user with face photos."""
        if not (1 <= len(photos) <= 5):
            raise DMSValidationError("Provide 1-5 photos for enrollment")

        user_id = str(uuid.uuid4())
        now = time.time()

        # Create user record
        self._repo.create(
            user_id=user_id,
            name=name,
            role=role,
            enrolled_at=now,
        )

        # Process photos
        user_dir = _PHOTOS_DIR / "users" / user_id
        user_dir.mkdir(parents=True, exist_ok=True)

        embedding_count = 0
        profile_photo_path: str | None = None
        profile_set = False

        # Save all photos first
        saved_paths: list[str] = []
        for i, photo in enumerate(photos):
            saved = await _save_photo(photo, user_dir, f"photo_{i}")
            if saved is None:
                continue
            saved_paths.append(saved["full_path"])

            # First SUCCESSFUL photo becomes profile photo
            if not profile_set:
                profile_photo_path = f"users/{user_id}/{saved['filename']}"
                self._repo.update_photo(user_id, profile_photo_path)
                profile_set = True

        # Compute embeddings in batch (load model once, not per photo)
        if saved_paths:
            import asyncio

            for path in saved_paths:
                emb_bytes = await asyncio.to_thread(_compute_embedding, path)
                if emb_bytes is not None:
                    self._repo.add_embedding(user_id, emb_bytes, now)
                    embedding_count += 1

        if embedding_count == 0:
            logger.warning("No face detected in any photo for user %s", name)

        return {
            "user_id": user_id,
            "name": name,
            "role": role,
            "status": "enrolled" if embedding_count > 0 else "no_face_detected",
            "photo_count": len(photos),
            "embedding_count": embedding_count,
            "profile_photo_url": (
                f"/static/photos/{profile_photo_path}" if profile_photo_path else None
            ),
        }

    def delete_user(self, user_id: str) -> None:
        """Delete a user, their embeddings, and photos."""
        user = self._repo.get(user_id)
        if not user:
            raise NotFoundError("User", user_id)

        # Delete photos from disk
        user_dir = _PHOTOS_DIR / "users" / user_id
        if user_dir.exists():
            shutil.rmtree(user_dir)

        self._repo.delete(user)
        logger.info("Deleted user: %s (%s)", user.name, user_id)

    def delete_all(self) -> int:
        """Privacy wipe — delete all users, embeddings, and photos."""
        count = self._repo.delete_all_users()

        # Delete all user photos
        users_dir = _PHOTOS_DIR / "users"
        if users_dir.exists():
            shutil.rmtree(users_dir)

        logger.info("Privacy wipe: deleted %d users", count)
        return count


async def _save_photo(
    upload: UploadFile,
    dest_dir: Path,
    name_prefix: str,
) -> dict | None:
    """Validate, resize, and save a photo. Returns paths or None on error."""
    if upload.content_type not in _ALLOWED_TYPES:
        logger.warning("Invalid image type: %s", upload.content_type)
        return None

    contents = await upload.read()
    if len(contents) > _MAX_FILE_SIZE:
        logger.warning("File too large: %d bytes", len(contents))
        return None

    try:
        img = Image.open(io.BytesIO(contents))
        img.verify()
        img = Image.open(io.BytesIO(contents))
    except Exception:
        logger.warning("Invalid or corrupted image")
        return None

    img = img.convert("RGB")
    img.thumbnail(_PROFILE_SIZE, Image.LANCZOS)

    filename = f"{name_prefix}.jpg"
    full_path = dest_dir / filename
    img.save(str(full_path), "JPEG", quality=85, optimize=True)

    return {"filename": filename, "full_path": str(full_path)}


_embedder_instance = None


def _get_embedder():
    """Get or create a singleton FaceEmbedder (avoids reloading 326MB model)."""
    global _embedder_instance  # noqa: PLW0603
    if _embedder_instance is None:
        from dms.identity.embedder import FaceEmbedder

        _embedder_instance = FaceEmbedder()
        _embedder_instance.__enter__()
    return _embedder_instance


def _compute_embedding(photo_path: str) -> bytes | None:
    """Compute face embedding from a saved photo. Returns bytes or None."""
    try:
        import struct

        import cv2

        frame = cv2.imread(photo_path)
        if frame is None:
            return None

        embedder = _get_embedder()
        emb = embedder.compute_single(frame)

        if emb is None:
            return None

        return struct.pack(f"<{len(emb)}f", *emb)
    except Exception:
        logger.exception("Embedding computation failed for %s", photo_path)
        return None
