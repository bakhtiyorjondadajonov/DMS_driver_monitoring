"""Batched event bus → SQLite writer.

Subscribes to the event bus, buffers events, and writes to SQLite
in batches for optimal throughput. SQLite handles ~100 transactions/sec,
but thousands of inserts per transaction.
"""

from __future__ import annotations

import json
import logging
import threading
import time
from collections import deque

from sqlalchemy.orm import Session, sessionmaker

logger = logging.getLogger(__name__)


class DBWriter:
    """Buffers events from the event bus and writes to SQLite in batches."""

    def __init__(
        self,
        session_factory: sessionmaker[Session],
        flush_interval_s: float = 2.0,
        max_buffer_size: int = 100,
    ) -> None:
        self._session_factory = session_factory
        self._flush_interval = flush_interval_s
        self._max_buffer = max_buffer_size
        self._buffer: deque[dict] = deque()
        self._lock = threading.Lock()
        self._running = False
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        """Start the background flush loop."""
        self._running = True
        self._thread = threading.Thread(
            target=self._flush_loop, daemon=True, name="db-writer",
        )
        self._thread.start()
        logger.info("DB writer started (interval=%.1fs)", self._flush_interval)

    def stop(self) -> None:
        """Stop the writer and flush remaining events."""
        self._running = False
        if self._thread:
            self._thread.join(timeout=5.0)
        self._flush()
        logger.info("DB writer stopped")

    def on_event(self, event_type: str, data: dict) -> None:
        """Event bus callback. Thread-safe enqueue."""
        with self._lock:
            self._buffer.append({"type": event_type, "data": data})
            if len(self._buffer) >= self._max_buffer:
                self._flush_locked()

    def _flush_loop(self) -> None:
        """Background thread: periodic flush."""
        while self._running:
            time.sleep(self._flush_interval)
            self._flush()

    def _flush(self) -> None:
        """Flush buffer under lock."""
        with self._lock:
            self._flush_locked()

    def _flush_locked(self) -> None:
        """Write buffered events to SQLite. Must hold self._lock."""
        if not self._buffer:
            return

        batch = list(self._buffer)
        self._buffer.clear()

        db = self._session_factory()
        try:
            for item in batch:
                self._write_event(db, item["type"], item["data"])
            db.commit()
        except Exception:
            db.rollback()
            logger.exception("DB writer flush failed (%d events)", len(batch))
        finally:
            db.close()

    def _write_event(self, db: Session, event_type: str, data: dict) -> None:
        """Write a single event to the appropriate table."""
        from dms.storage.models.event import EventModel
        from dms.storage.models.minute_aggregation import MinuteAggregationModel
        from dms.storage.models.session import SessionModel

        if event_type == "session_started":
            db.add(SessionModel(
                session_id=data["session_id"],
                started_at=data["started_at"],
                status="active",
            ))

        elif event_type == "session_ended":
            session = db.get(SessionModel, data["session_id"])
            if session:
                session.status = "ended"
                session.ended_at = data["ended_at"]
                session.total_duration_s = data.get("duration_s")

        elif event_type == "safety_event":
            session_id = data.get("_session_id")
            if session_id:
                db.add(EventModel(
                    session_id=session_id,
                    timestamp_ms=data.get("timestamp_ms", 0),
                    kind="safety",
                    event_type=data.get("state", "unknown"),
                    level=self._event_level(data.get("state", "")),
                    payload_json=json.dumps(data),
                ))

        elif event_type == "auth_event":
            session_id = data.get("_session_id")
            if not session_id:
                logger.warning("auth_event dropped: no session_id (state=%s)", data.get("state"))
            if session_id:
                state = data.get("state", "unknown")
                level = (
                    "critical" if state in ("unknown", "spoof_suspected")
                    else "info"
                )
                db.add(EventModel(
                    session_id=session_id,
                    timestamp_ms=data.get("timestamp_ms", 0),
                    kind="authorization",
                    event_type=state,
                    level=level,
                    payload_json=json.dumps(data),
                    thumbnail_path=data.get("_thumbnail_path"),
                ))

        elif event_type == "minute_aggregation":
            session_id = data.get("_session_id")
            if session_id:
                db.add(MinuteAggregationModel(
                    session_id=session_id,
                    minute_index=data.get("minute_index", 0),
                    ts_start=data.get("ts_start", 0),
                    frame_count=data.get("frame_count", 0),
                    perclos=data.get("perclos", 0),
                    long_blink_pct=data.get("long_blink_pct", 0),
                    avg_blink_duration_ms=data.get("avg_blink_duration_ms", 0),
                    avg_attention=data.get("avg_attention"),
                    min_attention=data.get("min_attention"),
                    avg_ear=data.get("avg_ear"),
                    ear_variance=data.get("ear_variance", 0),
                    blink_count=data.get("blink_count", 0),
                    blink_rate=data.get("blink_rate", 0),
                    gaze_forward_pct=data.get("gaze_forward_pct", 0),
                    event_count=data.get("event_count", 0),
                    drowsy_count=data.get("drowsy_count", 0),
                    microsleep_count=data.get("microsleep_count", 0),
                    distraction_count=data.get("distraction_count", 0),
                    face_detected_pct=data.get("face_detected_pct", 0),
                    occlusion_pct=data.get("occlusion_pct", 0),
                ))

    @staticmethod
    def _event_level(state: str) -> str:
        """Map safety state to event level."""
        if state in ("microsleep",):
            return "critical"
        if state in ("drowsy", "distracted"):
            return "warning"
        return "info"
