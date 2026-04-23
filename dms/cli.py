"""Command-line interface for DMS."""

import argparse
import sys


def _setup_camera(source: str, video_path: str | None = None) -> None:
    """Set environment variables for camera source and reset config."""
    import os

    from dms.config import reset_settings

    if source == "video":
        if not video_path:
            print("Error: --video requires a file path. Example:")
            print("  python -m dms test --video tests/fixtures/alert_driving.mp4")
            sys.exit(1)
        os.environ["DMS_PLATFORM"] = "file"
        os.environ["CAMERA_SOURCE"] = video_path
    else:
        os.environ["DMS_PLATFORM"] = "desktop"

    reset_settings()


def _make_recorder(cv2_mod, w: int, h: int):  # noqa: ANN001, ANN201
    """Create a VideoWriter for recording sessions."""
    import os
    from datetime import datetime

    os.makedirs("recordings", exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = f"recordings/session_{ts}.mp4"
    fourcc = cv2_mod.VideoWriter_fourcc(*"mp4v")
    writer = cv2_mod.VideoWriter(path, fourcc, 30, (w, h))
    print(f"Recording to: {path}", file=sys.stderr)
    return writer, path


def _run_camera_test(source: str, video_path: str | None = None) -> None:
    """Run a visual camera test with OpenCV window."""
    import cv2

    _setup_camera(source, video_path)

    from dms.hal import get_platform

    camera = get_platform().camera

    if not camera.is_opened():
        print(f"Error: Could not open camera (source={source})")
        sys.exit(1)

    mode_label = "LIVE (webcam)" if source == "live" else f"VIDEO ({video_path})"
    print(f"Camera test: {mode_label}")
    print("Press 'q' to quit, 's' to take a screenshot")

    frame_count = 0
    with camera:
        while True:
            frame = camera.read()
            if frame is None:
                if source == "video":
                    print(f"Video ended after {frame_count} frames.")
                else:
                    print("Error: No frame received from camera.")
                break

            if source == "live":
                frame = cv2.flip(frame, 1)

            frame_count += 1
            h, w = frame.shape[:2]
            cv2.putText(
                frame, f"{mode_label} | {w}x{h} | Frame {frame_count}",
                (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2,
            )
            cv2.putText(
                frame, "Press 'q' to quit | 's' to screenshot",
                (10, h - 15), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1,
            )
            cv2.imshow("DMS Camera Test", frame)

            key = cv2.waitKey(1) & 0xFF
            if key == ord("q"):
                break
            if key == ord("s"):
                filename = f"screenshot_{frame_count}.png"
                cv2.imwrite(filename, frame)
                print(f"Screenshot saved: {filename}")

    cv2.destroyAllWindows()
    print(f"Test complete. Total frames: {frame_count}")


def _draw_landmarks(  # noqa: ANN001
    frame, face, w, h, cv2_mod, *, mirror: bool = False,
) -> None:
    """Draw face and iris landmarks on frame."""
    from dms.perception import FaceRole

    def px(x: float) -> int:
        return int((1.0 - x) * w) if mirror else int(x * w)

    for lm in face.landmarks[:468]:
        cv2_mod.circle(frame, (px(lm.x), int(lm.y * h)), 1, (0, 255, 0), -1)

    if face.has_iris:
        for lm in face.landmarks[468:478]:
            cv2_mod.circle(frame, (px(lm.x), int(lm.y * h)), 2, (0, 0, 255), -1)

    role_color = (0, 255, 0) if face.role == FaceRole.DRIVER else (255, 165, 0)
    top_y = min(lm.y for lm in face.landmarks)
    label_x = px(face.bbox_center_x) - 30
    label_y = max(20, int(top_y * h) - 60)
    cv2_mod.putText(
        frame, face.role.value.upper(), (label_x, label_y),
        cv2_mod.FONT_HERSHEY_SIMPLEX, 0.7, role_color, 2,
    )


def _run_view_landmarks(source: str, video_path: str | None = None) -> None:
    """Run the landmark debug viewer with OpenCV window."""
    import time

    import cv2

    _setup_camera(source, video_path)

    from dms.hal import get_platform
    from dms.perception import FaceMeshPipeline

    camera = get_platform().camera

    if not camera.is_opened():
        print(f"Error: Could not open camera (source={source})")
        sys.exit(1)

    mode_label = "LIVE" if source == "live" else f"VIDEO ({video_path})"
    print(f"Landmark viewer: {mode_label}")
    print("Press 'q' to quit")

    pipeline = FaceMeshPipeline()
    frame_count = 0
    fps_start = time.monotonic()
    fps_display = 0.0

    mirror = source == "live"

    with camera, pipeline:
        while True:
            frame = camera.read()
            if frame is None:
                if source == "video":
                    print(f"Video ended after {frame_count} frames.")
                else:
                    print("Error: No frame received from camera.")
                break

            frame_count += 1
            # Process original frame, then flip for display
            result = pipeline.process(frame)

            if mirror:
                frame = cv2.flip(frame, 1)

            elapsed = time.monotonic() - fps_start
            if elapsed >= 1.0:
                fps_display = frame_count / elapsed
                frame_count = 0
                fps_start = time.monotonic()

            h, w = frame.shape[:2]

            for face in result.faces:
                if face.face_detected:
                    _draw_landmarks(frame, face, w, h, cv2, mirror=mirror)

            if not result.faces:
                status = "face_detected: false"
                status_color = (0, 0, 255)
            else:
                roles = ", ".join(f.role.value for f in result.faces)
                status = f"faces: {len(result.faces)} ({roles})"
                status_color = (0, 255, 0)

            cv2.putText(
                frame, f"{mode_label} | FPS: {fps_display:.1f} | {status}",
                (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, status_color, 2,
            )
            cv2.putText(
                frame, "Press 'q' to quit", (10, h - 15),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1,
            )
            cv2.imshow("DMS Landmark Viewer", frame)

            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

    cv2.destroyAllWindows()
    print("Viewer closed.")


def _run_view_state(
    source: str,
    video_path: str | None = None,
    *,
    show_landmarks: bool = False,
    record: bool = False,
) -> None:
    """Run the state estimation debug viewer."""
    import time

    import cv2

    _setup_camera(source, video_path)

    from dms.alerts import AlertEngine
    from dms.analytics import FrameSample, MinuteAggregator, RuleEngine, TelemetryRingBuffer
    from dms.authorization import AuthorizationEngine, PermitManager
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
        IdentityResult,
        UserStore,
    )
    from dms.identity.liveness import LivenessDetector
    from dms.perception import FaceMeshPipeline

    platform = get_platform()
    camera = platform.camera

    if not camera.is_opened():
        print(f"Error: Could not open camera (source={source})", file=sys.stderr)
        sys.exit(1)

    mode_label = "LIVE" if source == "live" else f"VIDEO ({video_path})"
    print(f"State viewer: {mode_label}", file=sys.stderr)
    print("Press 'q' to quit", file=sys.stderr)

    pipeline = FaceMeshPipeline()
    ear_est = EarEstimator()
    gaze_est = GazeEstimator()
    head_est = HeadPoseEstimator()
    cfg_occ = get_settings().occlusion
    occlusion_det = OcclusionDetector(
        window_size=cfg_occ.window_size,
        occluded_threshold=cfg_occ.occluded_threshold,
        clear_threshold=cfg_occ.clear_threshold,
    )
    fatigue_sm = FatigueStateMachine()
    alert_engine = AlertEngine(
        sound_player=platform.sound,
        sound_enabled=get_settings().sound.enabled,
    )

    settings = get_settings()
    ring_buffer = TelemetryRingBuffer(window_s=60.0)
    minute_agg = MinuteAggregator(ring_buffer)
    rule_engine = RuleEngine(settings.analytics)
    ear_closed_thresh = settings.thresholds.ear_closed

    # Identity recognition
    user_store = UserStore()
    enrolled_users = user_store.get_all_users()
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
    permit_mgr = PermitManager()
    auth_engine = AuthorizationEngine(permit_mgr)
    identity_frame_interval = 15  # run recognition every 15th frame (~2 Hz)

    if enrolled_users:
        print(
            f"Loaded {len(enrolled_users)} enrolled user(s)", file=sys.stderr,
        )
    else:
        print("No enrolled users. Run: python scripts/enroll_cli.py", file=sys.stderr)

    total_frames = 0
    fps_frame_count = 0
    fps_start = time.monotonic()
    fps_display = 0.0
    pipeline_start = time.monotonic()
    writer = None
    record_path = None

    mirror = source == "live"

    with camera, pipeline, embedder:
        while True:
            frame = camera.read()
            if frame is None:
                if source == "video":
                    print(f"Video ended after {total_frames} frames.", file=sys.stderr)
                else:
                    print("Error: No frame received.", file=sys.stderr)
                break

            total_frames += 1
            fps_frame_count += 1
            h, w = frame.shape[:2]

            # Process the ORIGINAL frame (AI needs correct geometry)
            result = pipeline.process(frame)

            # Flip for display only (after AI processing)
            if mirror:
                frame = cv2.flip(frame, 1)

            # Init recorder on first frame (need dimensions)
            if record and writer is None:
                writer, record_path = _make_recorder(cv2, w, h)

            # FPS
            elapsed = time.monotonic() - fps_start
            if elapsed >= 1.0:
                fps_display = fps_frame_count / elapsed
                fps_frame_count = 0
                fps_start = time.monotonic()

            # Timestamps
            timestamp_ms = int((time.monotonic() - pipeline_start) * 1000)
            timestamp_s = timestamp_ms / 1000.0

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
                    # Reset EAR buffer so stale noisy values don't pollute
                    # readings when sunglasses are removed
                    ear_est.reset()

                state = DriverState(ear=ear, gaze=gaze, head_pose=head)
                attn = compute_attention(state)
                driver_state = state.model_copy(update={"attention": attn})

                if show_landmarks:
                    _draw_landmarks(frame, driver, w, h, cv2, mirror=mirror)

                # Feed liveness signals every frame (free — already computed)
                if head:
                    liveness_det.feed_head_pose(head.yaw, head.pitch)
                avg_z = sum(lm.z for lm in driver.landmarks[:468]) / 468
                liveness_det.feed_z_value(avg_z)

                # Identity recognition at 2 Hz (every 15th frame)
                last_match = None
                if total_frames % identity_frame_interval == 0 and enrolled_users:
                    original_frame = cv2.flip(frame, 1) if mirror else frame
                    emb = embedder.compute_single(original_frame)
                    if emb is not None:
                        last_match = matcher.match(emb, enrolled_users)

                        # Feed embedding diff for liveness Stage C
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
                        occlusion=occluded,
                        face_detected=True,
                    )

            # Feed blink events to liveness (from fatigue blink tracker)
            if (
                driver_state is not None
                and driver_state.ear is not None
                and driver_state.ear.filtered >= ear_closed_thresh
                and hasattr(fatigue_sm, "_blink_tracker")
                and fatigue_sm.blink_tracker.blink_count > 0
            ):
                liveness_det.feed_blink(timestamp_s)

            # Tell debouncer when face disappears
            if not face_detected:
                debouncer.update(None, timestamp_s, face_detected=False)

            # Resolve identity and auth state
            committed_id = debouncer.committed_identity
            committed_name = debouncer.committed_name
            committed_role = None
            if committed_id:
                for u in enrolled_users:
                    if u.user_id == committed_id:
                        committed_role = u.role
                        break

            identity_str = committed_name if committed_id else None
            auth_status_str: str | None = None

            # Run auth engine
            id_result = IdentityResult(
                match=last_match,
                occlusion_blocked=occlusion_det.is_occluded,
                liveness=liveness_det.is_live,
            )
            auth_engine.update(
                id_result,
                committed_user_id=committed_id,
                committed_user_role=committed_role,
                timestamp_s=timestamp_s,
                occlusion=occlusion_det.is_occluded,
                face_detected=face_detected,
            )
            auth_status_str = auth_engine.current_state.value

            # Run fatigue state machine and alert engine
            safety_state_str: str | None = None
            safety_event_dict: dict | None = None

            if driver_state is not None:
                event = fatigue_sm.update(driver_state, timestamp_s)
                safety_state_str = fatigue_sm.current_state.value
                alert_engine.process(event, fatigue_sm.current_state, timestamp_s)
                if event is not None:
                    safety_event_dict = event.model_dump()
            else:
                # No face → reset timers to prevent false alerts on reappearance
                fatigue_sm.reset()

            # Compute occlusion state for analytics and telemetry
            is_occluded = occlusion_det.is_occluded if driver else False

            # Analytics: feed ring buffer and check minute boundary
            sample = FrameSample(
                timestamp_s=timestamp_s,
                attention_score=(
                    driver_state.attention.score
                    if driver_state and driver_state.attention
                    else None
                ),
                ear_filtered=(
                    driver_state.ear.filtered if driver_state and driver_state.ear else None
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
                occlusion_detected=is_occluded if driver else False,
                safety_state=safety_state_str,
            )
            ring_buffer.append(sample)

            minute_row = minute_agg.tick(timestamp_s)
            if minute_row is not None:
                rule_engine.evaluate(
                    minute_agg.history, minute_agg.session_duration_minutes,
                )

            suggestions_list = (
                [s.model_dump() for s in rule_engine.active_suggestions]
                if rule_engine.active_suggestions
                else None
            )

            # Telemetry JSON to stdout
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
                auth_status=auth_status_str,
            )
            print(telemetry.model_dump_json())

            # Draw overlay
            _draw_state_overlay(
                frame, driver_state, face_detected, fps_display, cv2,
                safety_state=safety_state_str,
                occlusion_detected=is_occluded,
                suggestions=suggestions_list,
                identity=identity_str,
                auth_status=auth_status_str,
                confidence_status=debouncer.confidence_status.value,
            )

            # Record frame (with overlay)
            if writer is not None:
                writer.write(frame)

            cv2.imshow("DMS State Viewer", frame)

            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

    if writer is not None:
        writer.release()
        print(f"Recording saved: {record_path}", file=sys.stderr)

    cv2.destroyAllWindows()
    print("Viewer closed.", file=sys.stderr)


def _draw_state_overlay(  # noqa: ANN001
    frame, driver_state, face_detected, fps, cv2_mod,
    safety_state: str | None = None,
    occlusion_detected: bool = False,
    suggestions: list[dict] | None = None,
    identity: str | None = None,
    auth_status: str | None = None,
    confidence_status: str | None = None,
) -> None:
    """Draw human-readable state labels on the frame."""
    from dms.config import get_settings

    h, w = frame.shape[:2]
    x = 10
    y = 30
    line_h = 32
    font = cv2_mod.FONT_HERSHEY_SIMPLEX
    small = 0.55
    thick = 2

    green = (0, 255, 0)
    yellow = (0, 255, 255)
    red = (0, 0, 255)
    orange = (0, 165, 255)
    amber = (0, 200, 255)
    gray = (160, 160, 160)
    white = (255, 255, 255)

    # No face
    if not face_detected or driver_state is None:
        cv2_mod.putText(
            frame, "NO FACE DETECTED", (x, y), font, 0.7, red, thick,
        )
        cv2_mod.putText(
            frame, f"FPS: {fps:.1f}", (x, y + line_h), font, small, gray, 1,
        )
        cv2_mod.putText(
            frame, "Press 'q' to quit", (x, h - 15), font, 0.5, gray, 1,
        )
        return

    ds = driver_state
    cfg = get_settings().thresholds

    # --- Identity ---
    if identity and auth_status:
        auth_label = auth_status.upper().replace("_", " ")
        id_text = f"DRIVER: {identity} ({auth_label})"
        id_color = green if auth_status in ("owner", "authorized") else yellow

        # Confidence warning overrides color
        if confidence_status == "weakening":
            id_text += " - VERIFICATION WEAKENING"
            id_color = yellow
        elif confidence_status == "lost":
            id_text = "IDENTITY LOST - RE-VERIFYING"
            id_color = red

        cv2_mod.putText(frame, id_text, (x, y), font, 0.55, id_color, thick)
    elif auth_status == "unknown":
        cv2_mod.putText(frame, "UNKNOWN DRIVER", (x, y), font, 0.7, red, thick)
    elif auth_status == "spoof_suspected":
        cv2_mod.putText(
            frame, "SPOOF SUSPECTED", (x, y), font, 0.7, red, thick,
        )
    elif auth_status == "occluded_unverified":
        cv2_mod.putText(
            frame, "OCCLUDED - UNVERIFIED", (x, y), font, 0.6, amber, thick,
        )
    else:
        cv2_mod.putText(
            frame, "Identifying...", (x, y), font, small, yellow, thick,
        )
    y += line_h

    # --- Occlusion warning / Eyes ---
    if occlusion_detected:
        cv2_mod.putText(
            frame, "SUNGLASSES DETECTED", (x, y), font, small, amber, thick,
        )
        y += line_h
        cv2_mod.putText(
            frame, "Eye tracking disabled - head pose only", (x, y),
            font, 0.4, amber, 1,
        )
    elif ds.ear:
        val = ds.ear.filtered
        if val >= cfg.ear_open:
            label, color = "EYES OPEN", green
        elif val <= cfg.ear_closed:
            label, color = "EYES CLOSED", red
        else:
            label, color = "EYES DROOPING", yellow
        cv2_mod.putText(frame, f"{label} ({val:.3f})", (x, y), font, small, color, thick)
    else:
        cv2_mod.putText(frame, "Eyes: --", (x, y), font, small, gray, thick)

    # --- Gaze ---
    y += line_h
    if ds.gaze:
        d = ds.gaze.direction.value.upper()
        if d == "CENTER":
            label, color = "LOOKING FORWARD", green
        else:
            label, color = f"LOOKING {d}", orange
        cv2_mod.putText(frame, label, (x, y), font, small, color, thick)
    else:
        cv2_mod.putText(frame, "Gaze: --", (x, y), font, small, gray, thick)

    # --- Head Pose ---
    y += line_h
    if ds.head_pose:
        yaw = ds.head_pose.yaw
        pitch = ds.head_pose.pitch

        if abs(yaw) < 15 and abs(pitch) < 15:
            label, color = "HEAD FORWARD", green
        else:
            # Determine dominant direction
            parts = []
            if abs(yaw) >= 15:
                parts.append("RIGHT" if yaw > 0 else "LEFT")
            if abs(pitch) >= 15:
                parts.append("DOWN" if pitch > 0 else "UP")
            direction = " & ".join(parts)
            label = f"HEAD TURNED {direction}"
            color = orange

        cv2_mod.putText(frame, label, (x, y), font, small, color, thick)
        # Small angle readout
        cv2_mod.putText(
            frame, f"  yaw:{yaw:.0f} pitch:{pitch:.0f}", (x, y + 18),
            font, 0.4, gray, 1,
        )
    else:
        cv2_mod.putText(frame, "Head: --", (x, y), font, small, gray, thick)

    # --- Attention Score (big) ---
    y += line_h + 18  # extra space for angle readout
    if ds.attention:
        score = ds.attention.score
        if score >= 0.7:
            label, color = "ATTENTIVE", green
        elif score >= 0.4:
            label, color = "DISTRACTED", yellow
        else:
            label, color = "DANGER", red

        cv2_mod.putText(
            frame, f"{label} ({score:.0%})", (x, y), font, 0.8, color, thick,
        )
    else:
        cv2_mod.putText(frame, "Attention: --", (x, y), font, 0.7, gray, thick)

    # --- Safety Alert ---
    if safety_state and safety_state != "normal":
        y += line_h + 8
        alert_colors = {
            "drowsy": yellow,
            "microsleep": red,
            "distracted": orange,
            "fatigued": yellow,
        }
        ac = alert_colors.get(safety_state, white)
        cv2_mod.putText(
            frame, f"ALERT: {safety_state.upper()}", (x, y), font, 0.9, ac, 3,
        )

    # --- Suggestions ---
    if suggestions:
        sev_colors = {1: (200, 200, 100), 2: yellow, 3: red}
        for sug in suggestions:
            y += line_h
            sc = sev_colors.get(sug.get("severity", 1), white)
            msg = sug.get("message", "")
            cv2_mod.putText(frame, msg, (x, y), font, 0.4, sc, 1)

    # --- FPS ---
    y += line_h + 4
    cv2_mod.putText(frame, f"FPS: {fps:.1f}", (x, y), font, small, white, 1)

    # --- Quit hint ---
    cv2_mod.putText(
        frame, "Press 'q' to quit | 'r' = recording", (x, h - 15),
        font, 0.45, gray, 1,
    )


def _run_preview_loop(app, server) -> None:  # noqa: ANN001
    """Run OpenCV preview window on the main thread (macOS requirement).

    Reads annotated frames from the pipeline's preview_queue and displays them.
    Press 'q' to close the preview (server keeps running).
    Press Ctrl+C to stop everything.
    """
    import queue
    import time

    import cv2

    try:
        # Wait for the pipeline_runner to be available on app.state
        # (it's set during lifespan startup)
        for _ in range(100):
            runner = getattr(app.state, "pipeline_runner", None)
            if runner is not None and runner.preview_queue is not None:
                break
            time.sleep(0.1)
        else:
            print("Preview: pipeline not available, running without preview.")
            # Just block until server stops
            while server.started:
                time.sleep(0.5)
            return

        preview_q: queue.Queue = runner.preview_queue
        print("Preview: waiting for pipeline to start...")

        while server.started:
            try:
                frame = preview_q.get(timeout=0.5)
            except queue.Empty:
                # Show a waiting screen if pipeline not yet running
                if not runner.is_running:
                    import numpy as np

                    blank = np.zeros((480, 640, 3), dtype=np.uint8)
                    cv2.putText(
                        blank,
                        "Waiting for pipeline to start...",
                        (40, 240),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.7,
                        (100, 100, 100),
                        2,
                    )
                    cv2.putText(
                        blank,
                        "Pair device + enroll a user in the dashboard",
                        (40, 280),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.5,
                        (80, 80, 80),
                        1,
                    )
                    cv2.imshow("DMS Preview", blank)
                    key = cv2.waitKey(500) & 0xFF
                    if key == ord("q"):
                        print("Preview: closed by user")
                        break
                continue

            cv2.imshow("DMS Preview", frame)
            key = cv2.waitKey(1) & 0xFF
            if key == ord("q"):
                print("Preview: closed by user (server still running)")
                break

    except KeyboardInterrupt:
        print("\nShutting down...")
        server.should_exit = True
    finally:
        cv2.destroyAllWindows()


def main() -> None:
    """DMS CLI entry point."""
    parser = argparse.ArgumentParser(
        prog="dms",
        description="AI Driver Monitoring System",
    )
    parser.add_argument("--version", action="store_true", help="Show version and exit")

    subparsers = parser.add_subparsers(dest="command")
    subparsers.add_parser("run", help="Start the DMS pipeline")

    # View command
    view_parser = subparsers.add_parser("view", help="Open debug viewer")
    view_parser.add_argument("--landmarks", action="store_true", help="Draw face landmarks")
    view_parser.add_argument(
        "--state", action="store_true",
        help="Show state estimation (EAR, gaze, head, attention)",
    )
    view_parser.add_argument("--record", action="store_true", help="Record session to video")
    view_mode = view_parser.add_mutually_exclusive_group(required=True)
    view_mode.add_argument("--live", action="store_true", help="View with live webcam")
    view_mode.add_argument("--video", type=str, metavar="PATH", help="View with a video file")

    # Serve command
    serve_parser = subparsers.add_parser("serve", help="Start the API server")
    serve_parser.add_argument("--port", type=int, default=None, help="Port (default from config)")
    serve_parser.add_argument("--host", type=str, default="0.0.0.0", help="Host to bind")
    serve_parser.add_argument(
        "--preview", action="store_true",
        help="Open a live camera preview window showing AI state",
    )

    # Test command
    test_parser = subparsers.add_parser("test", help="Test camera HAL")
    test_mode = test_parser.add_mutually_exclusive_group(required=True)
    test_mode.add_argument("--live", action="store_true", help="Test with live webcam")
    test_mode.add_argument("--video", type=str, metavar="PATH", help="Test with a video file")

    args = parser.parse_args()

    if args.version:
        from dms import __version__

        print(f"DMS v{__version__}")
        sys.exit(0)

    if args.command is None:
        parser.print_help()
        sys.exit(0)

    if args.command == "serve":
        import os

        import uvicorn

        from dms.api.app import create_app
        from dms.config import get_settings

        if args.preview:
            os.environ["DMS_SHOW_PREVIEW"] = "1"

        settings = get_settings()
        port = args.port or settings.network.api_port
        app = create_app()
        print(f"Starting DMS API on {args.host}:{port}")
        print(f"Docs: http://localhost:{port}/docs")

        if args.preview:
            print("Preview window: enabled (press 'q' to close preview)")
            # macOS requires cv2.imshow on the main thread.
            # Run uvicorn in a background thread, keep main for OpenCV.
            import threading

            server = uvicorn.Server(
                uvicorn.Config(app, host=args.host, port=port, log_level="info"),
            )
            server_thread = threading.Thread(target=server.run, daemon=True)
            server_thread.start()

            _run_preview_loop(app, server)
        else:
            uvicorn.run(app, host=args.host, port=port, log_level="info")
        return

    if args.command == "test":
        source = "live" if args.live else "video"
        video_path = None if args.live else args.video
        _run_camera_test(source, video_path)
        return

    if args.command == "view":
        source = "live" if args.live else "video"
        video_path = None if args.live else args.video
        if args.state:
            _run_view_state(
                source, video_path,
                show_landmarks=args.landmarks,
                record=args.record,
            )
        elif args.landmarks:
            _run_view_landmarks(source, video_path)
        else:
            print("Use --landmarks or --state.")
        return

    print(f"Command '{args.command}' not yet implemented.")
