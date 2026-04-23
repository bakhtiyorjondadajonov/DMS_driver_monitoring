"""AI pipeline runner — runs perception, estimation, fatigue, analytics, identity
in a background thread and publishes telemetry to the event bus.

This extracts the core AI loop from cli.py _run_view_state() into a reusable
component that the API server can start and stop.
"""

from __future__ import annotations

import logging
import queue
import threading
import time

from pathlib import Path

from dms.runtime.event_bus import EventBus

logger = logging.getLogger(__name__)

_THUMBNAIL_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "photos" / "thumbnails"


def _save_thumbnail(frame, timestamp_ms: int) -> str | None:  # noqa: ANN001
    """Save a resized JPEG thumbnail and return the relative path."""
    import cv2

    try:
        _THUMBNAIL_DIR.mkdir(parents=True, exist_ok=True)
        h, w = frame.shape[:2]
        target_w = 320
        scale = target_w / w
        small = cv2.resize(frame, (target_w, int(h * scale)))
        filename = f"{timestamp_ms}.jpg"
        path = _THUMBNAIL_DIR / filename
        cv2.imwrite(str(path), small)
        # Return path relative to data/photos/ for static file serving
        return f"thumbnails/{filename}"
    except Exception:
        logger.exception("Failed to save thumbnail")
        return None


class PipelineRunner:
    """Runs the full AI pipeline in a background thread.

    Publishes telemetry to the EventBus at every frame.
    The API server consumes events via the event bus.
    """

    def __init__(self, event_bus: EventBus, show_preview: bool = False) -> None:
        self._event_bus = event_bus
        self._show_preview = show_preview
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        # Preview frame queue — main thread reads, pipeline thread writes
        self.preview_queue: queue.Queue | None = (
            queue.Queue(maxsize=2) if show_preview else None
        )

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self) -> None:
        """Start the AI pipeline in a background thread."""
        if self.is_running:
            logger.warning("Pipeline already running")
            return

        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, daemon=True, name="ai-pipeline")
        self._thread.start()
        logger.info("AI pipeline started")

    def stop(self) -> None:
        """Stop the AI pipeline."""
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=5.0)
            self._thread = None
        logger.info("AI pipeline stopped")

    def _run(self) -> None:
        """Main AI pipeline loop (runs in background thread)."""
        from dms.alerts import AlertEngine
        from dms.analytics import FrameSample, MinuteAggregator, RuleEngine, TelemetryRingBuffer
        from dms.config import get_settings
        from dms.estimator import (
            DriverState,
            EarEstimator,
            FrameTelemetry,
            GazeEstimator,
            HeadPoseEstimator,
            OcclusionDetector,
            compute_attention,
        )
        from dms.fatigue import FatigueStateMachine
        from dms.hal import get_platform
        from dms.identity import (
            FaceEmbedder,
            IdentityDebouncer,
            IdentityMatcher,
            UserStore,
        )
        from dms.identity.liveness import LivenessDetector
        from dms.perception import FaceMeshPipeline

        import cv2

        settings = get_settings()
        platform = get_platform()
        camera = platform.camera

        if not camera.is_opened():
            logger.error("Could not open camera")
            return

        # Initialize all components
        pipeline = FaceMeshPipeline()
        ear_est = EarEstimator()
        gaze_est = GazeEstimator()
        head_est = HeadPoseEstimator()
        cfg_occ = settings.occlusion
        occlusion_det = OcclusionDetector(
            window_size=cfg_occ.window_size,
            occluded_threshold=cfg_occ.occluded_threshold,
            clear_threshold=cfg_occ.clear_threshold,
        )
        fatigue_sm = FatigueStateMachine()
        alert_engine = AlertEngine(
            sound_player=platform.sound,
            sound_enabled=settings.sound.enabled,
        )

        ring_buffer = TelemetryRingBuffer(window_s=60.0)
        minute_agg = MinuteAggregator(ring_buffer)
        rule_engine = RuleEngine(settings.analytics)
        ear_closed_thresh = settings.thresholds.ear_closed

        # Identity — hot-reload enrolled users when new user enrolled
        user_store = UserStore()
        enrolled_users = user_store.get_all_users()
        user_store.close()
        _reload_users = threading.Event()

        def _on_user_change(event_type: str, data: dict) -> None:  # noqa: ARG001
            _reload_users.set()

        self._event_bus.subscribe("user_enrolled", _on_user_change)
        self._event_bus.subscribe("all_users_deleted", _on_user_change)

        embedder = FaceEmbedder()
        matcher = IdentityMatcher(
            match_threshold=settings.recognition.confidence_match,
            pending_threshold=settings.recognition.confidence_pending,
        )
        debouncer = IdentityDebouncer(
            debounce_duration_s=settings.recognition.debounce_duration_s,
            weakening_timeout_s=settings.recognition.confidence_weakening_timeout_s,
        )
        liveness_det = LivenessDetector()
        identity_interval = 15

        # Authorization
        from dms.authorization import AuthorizationEngine, PermitManager

        permit_mgr = PermitManager()
        auth_engine = AuthorizationEngine(permit_mgr)

        # Unknown person capture tracking
        unknown_captures: list[str] = []  # thumbnail paths
        unknown_last_capture_s: float = 0.0
        _MAX_UNKNOWN_CAPTURES = 5
        _UNKNOWN_CAPTURE_INTERVAL_S = 2.0

        # Session tracking
        from dms.runtime.session_tracker import SessionTracker

        session_tracker = SessionTracker()

        pipeline_start = time.monotonic()
        # Unix epoch offset so all timestamps are wall-clock time
        epoch_offset_s = time.time() - pipeline_start
        total_frames = 0
        fps_counter = 0
        fps_start = time.monotonic()
        fps_display = 0.0

        if self._show_preview:
            from dms.runtime.overlay import draw_state_overlay
            logger.info("Preview window enabled — press 'q' in the window to close it")

        logger.info("AI pipeline loop starting (enrolled users: %d)", len(enrolled_users))

        with camera, pipeline, embedder:
            while not self._stop_event.is_set():
                frame = camera.read()
                if frame is None:
                    time.sleep(0.1)
                    continue

                total_frames += 1
                h, w = frame.shape[:2]
                now_mono = time.monotonic()
                # Wall-clock Unix timestamps
                timestamp_s = (now_mono - pipeline_start) + epoch_offset_s
                timestamp_ms = int(timestamp_s * 1000)

                result = pipeline.process(frame)
                driver = result.driver
                driver_state = None
                face_detected = driver is not None
                occluded = False
                last_match = None

                if driver:
                    ear = ear_est.update(driver)
                    gaze = gaze_est.update(driver)
                    head = head_est.update(driver, w, h)

                    occluded = occlusion_det.update(driver)
                    if occluded:
                        ear = None
                        gaze = None
                        ear_est.reset()

                    state = DriverState(ear=ear, gaze=gaze, head_pose=head)
                    attn = compute_attention(state)
                    driver_state = state.model_copy(update={"attention": attn})

                    # Liveness signals
                    if head:
                        liveness_det.feed_head_pose(head.yaw, head.pitch)
                    avg_z = sum(lm.z for lm in driver.landmarks[:468]) / 468
                    liveness_det.feed_z_value(avg_z)

                    # Hot-reload enrolled users if changed
                    if _reload_users.is_set():
                        _reload_users.clear()
                        us = UserStore()
                        enrolled_users = us.get_all_users()
                        us.close()
                        logger.info("Enrolled users reloaded: %d", len(enrolled_users))

                    # Identity recognition (every 15th frame)
                    if total_frames % identity_interval == 0 and enrolled_users:
                        emb = embedder.compute_single(frame)
                        if emb is not None:
                            last_match = matcher.match(emb, enrolled_users)
                            if hasattr(embedder, "_last_emb"):
                                diff = 1.0 - sum(
                                    a * b
                                    for a, b in zip(
                                        emb, embedder._last_emb, strict=False,
                                    )
                                )
                                liveness_det.feed_embedding_diff(abs(diff))
                            embedder._last_emb = emb  # type: ignore[attr-defined]

                        debouncer.update(
                            last_match, timestamp_s,
                            occlusion=occluded, face_detected=True,
                        )

                # Blink liveness feed
                if (
                    driver_state is not None
                    and driver_state.ear is not None
                    and driver_state.ear.filtered >= ear_closed_thresh
                    and fatigue_sm.blink_tracker.blink_count > 0
                ):
                    liveness_det.feed_blink(timestamp_s)

                if not face_detected:
                    debouncer.update(None, timestamp_s, face_detected=False)

                # Session tracking — MUST run before auth/safety events
                session_event = session_tracker.update(face_detected, timestamp_s)
                if session_event is not None:
                    self._event_bus.publish(session_event["event"], session_event)

                # Identity resolution — if debouncer sees persistent unknowns,
                # override committed_id so auth engine transitions to UNKNOWN
                committed_id = debouncer.committed_identity
                committed_name = debouncer.committed_name
                if debouncer.is_unknown_persistent:
                    committed_id = None
                    committed_name = None
                identity_str = committed_name if committed_id else None

                # Authorization — publish auth events for notifications
                committed_role = None
                if committed_id:
                    for u in enrolled_users:
                        if u.user_id == committed_id:
                            committed_role = u.role
                            break

                from dms.identity.schemas import IdentityResult

                id_result = IdentityResult(
                    occlusion_blocked=occlusion_det.is_occluded,
                    liveness=liveness_det.is_live,
                    match=last_match,
                )
                auth_evt = auth_engine.update(
                    id_result,
                    committed_user_id=committed_id,
                    committed_user_role=committed_role,
                    timestamp_s=timestamp_s,
                    occlusion=occluded,
                    face_detected=face_detected,
                )
                if auth_evt is not None:
                    auth_data: dict = {
                        "state": auth_evt.state.value,
                        "previous_state": auth_evt.previous_state.value,
                        "user_id": auth_evt.user_id,
                        "user_name": committed_name,
                        "timestamp_ms": timestamp_ms,
                        "trigger": auth_evt.trigger,
                        "_session_id": session_tracker.current_session_id,
                    }
                    # Capture thumbnail for unknown/spoof events
                    if auth_evt.state.value in ("unknown", "spoof_suspected"):
                        thumb = _save_thumbnail(frame, timestamp_ms)
                        if thumb:
                            auth_data["_thumbnail_path"] = thumb
                            unknown_captures.append(thumb)
                            unknown_last_capture_s = timestamp_s
                    elif auth_evt.state.value not in ("unknown", "spoof_suspected"):
                        # Reset captures when person identified
                        unknown_captures.clear()
                    self._event_bus.publish("auth_event", auth_data)

                # Periodic unknown captures (even without state change)
                if (
                    auth_engine.current_state.value in ("unknown", "spoof_suspected")
                    and len(unknown_captures) < _MAX_UNKNOWN_CAPTURES
                    and timestamp_s - unknown_last_capture_s >= _UNKNOWN_CAPTURE_INTERVAL_S
                    and face_detected
                ):
                    thumb = _save_thumbnail(frame, timestamp_ms)
                    if thumb:
                        unknown_captures.append(thumb)
                        unknown_last_capture_s = timestamp_s
                        logger.info(
                            "Unknown person capture %d/%d",
                            len(unknown_captures), _MAX_UNKNOWN_CAPTURES,
                        )

                # Fatigue
                safety_state_str: str | None = None
                safety_event_dict: dict | None = None
                if driver_state is not None:
                    event = fatigue_sm.update(driver_state, timestamp_s)
                    safety_state_str = fatigue_sm.current_state.value
                    alert_engine.process(event, fatigue_sm.current_state, timestamp_s)
                    if event is not None:
                        safety_event_dict = event.model_dump()
                        safety_event_dict["_session_id"] = (
                            session_tracker.current_session_id
                        )
                        self._event_bus.publish("safety_event", safety_event_dict)
                else:
                    fatigue_sm.reset()
                    alert_engine.reset()

                # Analytics
                is_occluded = occlusion_det.is_occluded if driver else False
                sample = FrameSample(
                    timestamp_s=timestamp_s,
                    attention_score=(
                        driver_state.attention.score
                        if driver_state and driver_state.attention
                        else None
                    ),
                    ear_filtered=(
                        driver_state.ear.filtered
                        if driver_state and driver_state.ear
                        else None
                    ),
                    eye_closed=(
                        driver_state is not None
                        and driver_state.ear is not None
                        and driver_state.ear.filtered <= ear_closed_thresh
                    ),
                    gaze_center=(
                        driver_state is not None
                        and driver_state.gaze is not None
                        and driver_state.gaze.direction.value == "center"
                    ),
                    face_detected=face_detected,
                    occlusion_detected=is_occluded,
                    safety_state=safety_state_str,
                )
                ring_buffer.append(sample)
                minute_row = minute_agg.tick(timestamp_s)
                if minute_row is not None:
                    rule_engine.evaluate(
                        minute_agg.history, minute_agg.session_duration_minutes,
                    )
                    # Publish minute aggregation for DB persistence
                    agg_data = minute_row.model_dump()
                    agg_data["_session_id"] = session_tracker.current_session_id
                    self._event_bus.publish("minute_aggregation", agg_data)

                suggestions_list = (
                    [s.model_dump() for s in rule_engine.active_suggestions]
                    if rule_engine.active_suggestions
                    else None
                )

                # Build and publish telemetry
                telemetry = FrameTelemetry(
                    frame_seq=result.frame_seq,
                    timestamp_ms=timestamp_ms,
                    face_detected=face_detected,
                    driver_state=driver_state,
                    occlusion_detected=is_occluded,
                    safety_state=safety_state_str,
                    safety_event=safety_event_dict,
                    active_suggestions=suggestions_list,
                    identity=identity_str,
                    auth_status=debouncer.confidence_status.value,
                )
                self._event_bus.publish(
                    "telemetry", telemetry.model_dump(),
                )

                # FPS calculation
                fps_counter += 1
                elapsed = time.monotonic() - fps_start
                if elapsed >= 1.0:
                    fps_display = fps_counter / elapsed
                    fps_counter = 0
                    fps_start = time.monotonic()

                # Preview — put annotated frame into queue for main thread
                if self._show_preview and self.preview_queue is not None:
                    display_frame = cv2.flip(frame, 1)
                    draw_state_overlay(
                        display_frame, driver_state, face_detected, fps_display, cv2,
                        safety_state=safety_state_str,
                        occlusion_detected=is_occluded,
                        suggestions=suggestions_list,
                        identity=identity_str,
                        auth_status=debouncer.confidence_status.value,
                        confidence_status=debouncer.confidence_status.value,
                    )
                    # Drop old frame if queue full (non-blocking)
                    try:
                        self.preview_queue.put_nowait(display_frame)
                    except queue.Full:
                        try:
                            self.preview_queue.get_nowait()
                        except queue.Empty:
                            pass
                        self.preview_queue.put_nowait(display_frame)

        # Close any active session on shutdown
        if session_tracker.current_session_id is not None:
            end_time = time.monotonic() - pipeline_start
            start = (
                session_tracker.session_start_time
                if session_tracker.session_start_time is not None
                else end_time
            )
            duration = end_time - start
            self._event_bus.publish("session_ended", {
                "event": "session_ended",
                "session_id": session_tracker.current_session_id,
                "ended_at": end_time,
                "duration_s": duration,
            })

        logger.info("AI pipeline loop ended (total frames: %d)", total_frames)
