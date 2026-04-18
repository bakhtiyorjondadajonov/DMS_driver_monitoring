"""Per-minute aggregation of telemetry data.

Computes PERCLOS, long blink percentage, attention stats, and safety
event counts from the ring buffer every 60 seconds.
"""

from __future__ import annotations

from statistics import mean, variance

from dms.analytics.ring_buffer import TelemetryRingBuffer
from dms.analytics.schemas import FrameSample, MinuteRow

# Blinks longer than this are "long blinks" — highly predictive of drowsiness
# (Schleicher 2008, Caffier 2003)
_LONG_BLINK_THRESHOLD_S = 0.3  # 300ms


class MinuteAggregator:
    """Computes per-minute statistics from ring buffer contents.

    Carries state across minute boundaries for correct event counting
    and blink detection.
    """

    def __init__(self, ring_buffer: TelemetryRingBuffer) -> None:
        self._ring = ring_buffer
        self._minute_index: int = 0
        self._minute_start_s: float | None = None
        self._history: list[MinuteRow] = []

        # State carried across minute boundaries
        self._prev_safety_state: str | None = None
        self._blink_start_s: float | None = None  # tracks in-progress blink

    @property
    def minute_index(self) -> int:
        return self._minute_index

    @property
    def history(self) -> list[MinuteRow]:
        return self._history

    @property
    def session_duration_minutes(self) -> int:
        return len(self._history)

    def tick(self, timestamp_s: float) -> MinuteRow | None:
        """Call every frame. Returns MinuteRow on minute boundary."""
        if self._minute_start_s is None:
            self._minute_start_s = timestamp_s
            return None

        elapsed = timestamp_s - self._minute_start_s
        if elapsed < 60.0:
            return None

        # Minute boundary crossed — aggregate and reset
        samples = self._ring.drain_and_reset()
        if not samples:
            self._minute_start_s = timestamp_s
            self._minute_index += 1
            return None

        row = self._aggregate(
            samples,
            self._minute_index,
            self._minute_start_s,
            self._prev_safety_state,
            self._blink_start_s,
        )

        # Carry state forward
        self._prev_safety_state = samples[-1].safety_state
        self._blink_start_s = row._blink_carry if hasattr(row, "_blink_carry") else None

        self._history.append(row)
        self._minute_index += 1
        self._minute_start_s = timestamp_s
        return row

    @staticmethod
    def _aggregate(
        samples: list[FrameSample],
        minute_index: int,
        ts_start: float,
        prev_safety_state: str | None = None,
        blink_carry_start: float | None = None,
    ) -> MinuteRow:
        """Compute MinuteRow from a list of FrameSamples."""
        n = len(samples)
        if n == 0:
            return MinuteRow(minute_index=minute_index, ts_start=ts_start, frame_count=0)

        # Face detection and occlusion
        face_frames = [s for s in samples if s.face_detected]
        face_count = len(face_frames)
        occlusion_count = sum(1 for s in samples if s.occlusion_detected)

        # PERCLOS: % of face-detected frames where eyes are closed
        eye_closed_count = sum(1 for s in face_frames if s.eye_closed)
        perclos = eye_closed_count / face_count if face_count > 0 else 0.0

        # Blink detection with carry-over from previous minute
        blink_durations, blink_carry = _detect_closure_episodes(
            samples, blink_carry_start,
        )
        blink_count = len(blink_durations)
        long_blinks = [d for d in blink_durations if d >= _LONG_BLINK_THRESHOLD_S]
        long_blink_pct = len(long_blinks) / blink_count if blink_count > 0 else 0.0
        avg_blink_dur = mean(blink_durations) * 1000 if blink_durations else 0.0

        # Attention stats
        attn_values = [s.attention_score for s in samples if s.attention_score is not None]
        avg_attention = mean(attn_values) if attn_values else None
        min_attention = min(attn_values) if attn_values else None

        # EAR stats
        ear_values = [s.ear_filtered for s in samples if s.ear_filtered is not None]
        avg_ear = mean(ear_values) if ear_values else None
        ear_var = variance(ear_values) if len(ear_values) >= 2 else 0.0

        # Gaze forward percentage (exclude occluded frames)
        gaze_eligible = [s for s in samples if s.face_detected and not s.occlusion_detected]
        gaze_fwd = sum(1 for s in gaze_eligible if s.gaze_center)
        gaze_forward_pct = gaze_fwd / len(gaze_eligible) if gaze_eligible else 0.0

        # Safety event counting with carry-over
        drowsy_runs, microsleep_runs, distraction_runs = _count_event_runs(
            samples, prev_safety_state,
        )
        event_total = drowsy_runs + microsleep_runs + distraction_runs

        row = MinuteRow(
            minute_index=minute_index,
            ts_start=ts_start,
            frame_count=n,
            perclos=round(perclos, 4),
            long_blink_pct=round(long_blink_pct, 4),
            avg_blink_duration_ms=round(avg_blink_dur, 1),
            avg_attention=round(avg_attention, 4) if avg_attention is not None else None,
            min_attention=round(min_attention, 4) if min_attention is not None else None,
            avg_ear=round(avg_ear, 4) if avg_ear is not None else None,
            ear_variance=round(ear_var, 6),
            blink_count=blink_count,
            blink_rate=float(blink_count),
            gaze_forward_pct=round(gaze_forward_pct, 4),
            event_count=event_total,
            drowsy_count=drowsy_runs,
            microsleep_count=microsleep_runs,
            distraction_count=distraction_runs,
            face_detected_pct=round(face_count / n, 4) if n > 0 else 0.0,
            occlusion_pct=round(occlusion_count / n, 4) if n > 0 else 0.0,
        )

        # Attach blink carry-over as a temporary attribute (not serialized)
        object.__setattr__(row, "_blink_carry", blink_carry)

        return row


def _detect_closure_episodes(
    samples: list[FrameSample],
    carry_start: float | None = None,
) -> tuple[list[float], float | None]:
    """Detect eye closure episodes, returning durations and carry-over state.

    Args:
        samples: Frame samples for this minute.
        carry_start: Start time of a blink that began in the previous minute.

    Returns:
        (durations, carry_start_for_next_minute)
    """
    durations: list[float] = []
    episode_start = carry_start

    for s in samples:
        if s.eye_closed and s.face_detected:
            if episode_start is None:
                episode_start = s.timestamp_s
        else:
            if episode_start is not None:
                durations.append(s.timestamp_s - episode_start)
                episode_start = None

    # If episode extends to end of window, carry it to next minute
    return durations, episode_start


def _count_event_runs(
    samples: list[FrameSample],
    prev_state: str | None = None,
) -> tuple[int, int, int]:
    """Count contiguous runs of each safety state with carry-over.

    Args:
        samples: Frame samples for this minute.
        prev_state: Last safety state from previous minute (for continuity).

    Returns:
        (drowsy_runs, microsleep_runs, distraction_runs)
    """
    drowsy = 0
    microsleep = 0
    distraction = 0
    current = prev_state

    for s in samples:
        state = s.safety_state
        if state != current:
            if state == "drowsy":
                drowsy += 1
            elif state == "microsleep":
                microsleep += 1
            elif state == "distracted":
                distraction += 1
        current = state

    return drowsy, microsleep, distraction
