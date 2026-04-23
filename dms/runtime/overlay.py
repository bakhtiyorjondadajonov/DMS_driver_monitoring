"""Shared OpenCV overlay drawing for the AI pipeline preview window."""

from __future__ import annotations


def draw_state_overlay(  # noqa: ANN001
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
            frame, "Press 'q' to close preview", (x, h - 15), font, 0.5, gray, 1,
        )
        return

    ds = driver_state
    cfg = get_settings().thresholds

    # --- Identity ---
    if identity and auth_status:
        auth_label = auth_status.upper().replace("_", " ")
        id_text = f"DRIVER: {identity} ({auth_label})"
        id_color = green if auth_status in ("owner", "authorized") else yellow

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

    # --- Occlusion / Eyes ---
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
            parts = []
            if abs(yaw) >= 15:
                parts.append("RIGHT" if yaw > 0 else "LEFT")
            if abs(pitch) >= 15:
                parts.append("DOWN" if pitch > 0 else "UP")
            direction = " & ".join(parts)
            label = f"HEAD TURNED {direction}"
            color = orange

        cv2_mod.putText(frame, label, (x, y), font, small, color, thick)
        cv2_mod.putText(
            frame, f"  yaw:{yaw:.0f} pitch:{pitch:.0f}", (x, y + 18),
            font, 0.4, gray, 1,
        )
    else:
        cv2_mod.putText(frame, "Head: --", (x, y), font, small, gray, thick)

    # --- Attention Score ---
    y += line_h + 18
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
        frame, "Press 'q' to close preview", (x, h - 15),
        font, 0.45, gray, 1,
    )
