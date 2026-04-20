"""AI pipeline runner — runs perception, estimation, fatigue, analytics, identity
in a background thread and publishes telemetry to the event bus.

This extracts the core AI loop from cli.py _run_view_state() into a reusable
component that the API server can start and stop.
"""

from __future__ import annotations

import logging
import threading
import time

from dms.runtime.event_bus import EventBus

logger = logging.getLogger(__name__)


class PipelineRunner:
    """Runs the full AI pipeline in a background thread.

    Publishes telemetry to the EventBus at every frame.
    The API server consumes events via the event bus.
    """

    def __init__(self, event_bus: EventBus) -> None:
        self._event_bus = event_bus
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()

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

        # Identity
        user_store = UserStore()
        enrolled_users = user_store.get_all_users()
        user_store.close()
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

        # Session tracking
        from dms.runtime.session_tracker import SessionTracker

        session_tracker = SessionTracker()

        pipeline_start = time.monotonic()
        total_frames = 0

        logger.info("AI pipeline loop starting (enrolled users: %d)", len(enrolled_users))

        with camera, pipeline, embedder:
            while not self._stop_event.is_set():
                frame = camera.read()
                if frame is None:
                    time.sleep(0.1)
                    continue

                total_frames += 1
                h, w = frame.shape[:2]
                timestamp_ms = int((time.monotonic() - pipeline_start) * 1000)
                timestamp_s = timestamp_ms / 1000.0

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

                # Identity resolution
                committed_id = debouncer.committed_identity
                committed_name = debouncer.committed_name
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
                    self._event_bus.publish("auth_event", {
                        "state": auth_evt.state.value,
                        "previous_state": auth_evt.previous_state.value,
                        "user_id": auth_evt.user_id,
                        "user_name": committed_name,
                        "timestamp_ms": auth_evt.timestamp_ms,
                        "trigger": auth_evt.trigger,
                    })

                # Session tracking (MUST run before events so session_id is available)
                session_event = session_tracker.update(face_detected, timestamp_s)
                if session_event is not None:
                    self._event_bus.publish(session_event["event"], session_event)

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
