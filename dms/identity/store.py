"""SQLite storage for enrolled users and face embeddings."""

from __future__ import annotations

import json
import logging
import sqlite3
import time
import uuid
from pathlib import Path

from dms.identity.schemas import EnrolledUser, UserRole

logger = logging.getLogger(__name__)

_DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "users.db"


class UserStore:
    """SQLite-backed storage for enrolled users and their face embeddings."""

    def __init__(self, db_path: Path | None = None) -> None:
        self._db_path = db_path or _DEFAULT_DB_PATH
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self._db_path))
        self._conn.row_factory = sqlite3.Row
        self._create_tables()

    def _create_tables(self) -> None:
        self._conn.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                user_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                role TEXT NOT NULL,
                enrolled_at REAL NOT NULL,
                enrolled_by TEXT,
                auto_enrolled INTEGER DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS embeddings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                embedding_json TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
            );
        """)
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._conn.commit()

    def enroll(
        self,
        name: str,
        role: UserRole,
        embeddings: list[list[float]],
        *,
        enrolled_by: str | None = None,
        auto_enrolled: bool = False,
    ) -> EnrolledUser:
        """Enroll a new user with face embeddings."""
        user_id = str(uuid.uuid4())
        now = time.time()

        self._conn.execute(
            "INSERT INTO users (user_id, name, role, enrolled_at, enrolled_by, auto_enrolled) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, name, role.value, now, enrolled_by, int(auto_enrolled)),
        )

        for emb in embeddings:
            self._conn.execute(
                "INSERT INTO embeddings (user_id, embedding_json) VALUES (?, ?)",
                (user_id, json.dumps(emb)),
            )

        self._conn.commit()
        centroid = _compute_centroid(embeddings)

        logger.info("Enrolled user: %s (%s) with %d embeddings", name, role, len(embeddings))

        return EnrolledUser(
            user_id=user_id,
            name=name,
            role=role,
            embeddings=embeddings,
            centroid=centroid,
            enrolled_at=now,
            enrolled_by=enrolled_by,
            auto_enrolled=auto_enrolled,
        )

    def get_all_users(self) -> list[EnrolledUser]:
        """Load all enrolled users with their embeddings."""
        users = []
        rows = self._conn.execute("SELECT * FROM users").fetchall()

        for row in rows:
            emb_rows = self._conn.execute(
                "SELECT embedding_json FROM embeddings WHERE user_id = ?",
                (row["user_id"],),
            ).fetchall()

            embeddings = [json.loads(e["embedding_json"]) for e in emb_rows]
            if not embeddings:
                continue

            centroid = _compute_centroid(embeddings)

            users.append(
                EnrolledUser(
                    user_id=row["user_id"],
                    name=row["name"],
                    role=UserRole(row["role"]),
                    embeddings=embeddings,
                    centroid=centroid,
                    enrolled_at=row["enrolled_at"],
                    enrolled_by=row["enrolled_by"],
                    auto_enrolled=bool(row["auto_enrolled"]),
                )
            )

        return users

    def add_embedding(self, user_id: str, embedding: list[float]) -> None:
        """Add an additional embedding to an existing user."""
        self._conn.execute(
            "INSERT INTO embeddings (user_id, embedding_json) VALUES (?, ?)",
            (user_id, json.dumps(embedding)),
        )
        self._conn.commit()

    def delete_user(self, user_id: str) -> None:
        """Delete a user and all their embeddings."""
        self._conn.execute("DELETE FROM embeddings WHERE user_id = ?", (user_id,))
        self._conn.execute("DELETE FROM users WHERE user_id = ?", (user_id,))
        self._conn.commit()
        logger.info("Deleted user: %s", user_id)

    def delete_all(self) -> None:
        """Delete all users and embeddings (privacy wipe)."""
        self._conn.execute("DELETE FROM embeddings")
        self._conn.execute("DELETE FROM users")
        self._conn.commit()
        logger.info("All user data deleted")

    def close(self) -> None:
        """Close the database connection."""
        self._conn.close()


def _compute_centroid(embeddings: list[list[float]]) -> list[float]:
    """Compute the average (centroid) of multiple embeddings."""
    n = len(embeddings)
    dim = len(embeddings[0])
    centroid = [0.0] * dim
    for emb in embeddings:
        for i in range(dim):
            centroid[i] += emb[i]
    return [c / n for c in centroid]
