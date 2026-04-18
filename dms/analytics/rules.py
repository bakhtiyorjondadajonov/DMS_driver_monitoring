"""Rule engine for behavior analytics suggestions.

Six MVP rules evaluated every minute against aggregated MinuteRow history.
Uses EMA (Exponential Moving Average) on PERCLOS for trend detection.
"""

from __future__ import annotations

import logging

from dms.analytics.schemas import MinuteRow, Suggestion, SuggestionKind
from dms.config import AnalyticsConfig

logger = logging.getLogger(__name__)


class RuleEngine:
    """Evaluates six MVP rules and manages sticky suggestions.

    Thresholds escalate with driving time (inspired by Volvo DAC,
    Mercedes ATTENTION ASSIST):
    - Hour 0-1: normal sensitivity (factor 1.0)
    - Hour 1-2: 15% more sensitive (factor 0.85)
    - Hour 2+:  30% more sensitive (factor 0.70)
    """

    def __init__(self, config: AnalyticsConfig) -> None:
        self._cfg = config
        self._active: dict[SuggestionKind, Suggestion] = {}
        self._ema_perclos: float | None = None
        self._ema_attention: float | None = None
        self._session_minutes: int = 0

    @property
    def active_suggestions(self) -> list[Suggestion]:
        """Currently active (unresolved) suggestions."""
        return [s for s in self._active.values() if s.active]

    @staticmethod
    def _time_factor(session_minutes: int) -> float:
        """Sensitivity multiplier based on driving duration.

        Returns a factor < 1.0 to lower trigger thresholds (= more sensitive).
        Inspired by Volvo DAC and Mercedes ATTENTION ASSIST escalation.
        """
        if session_minutes < 60:
            return 1.0
        if session_minutes < 120:
            return 0.85
        return 0.70

    def evaluate(
        self,
        history: list[MinuteRow],
        session_duration_minutes: int,
    ) -> list[Suggestion]:
        """Run all enabled rules. Returns current active suggestions."""
        if not self._cfg.rules_enabled or not history:
            return self.active_suggestions

        self._session_minutes = session_duration_minutes
        latest = history[-1]

        # Update EMA trackers (initialize from first reading)
        alpha = self._cfg.ema_alpha
        if self._ema_perclos is None:
            self._ema_perclos = latest.perclos
        else:
            self._ema_perclos = alpha * latest.perclos + (1 - alpha) * self._ema_perclos

        if latest.avg_attention is not None:
            if self._ema_attention is None:
                self._ema_attention = latest.avg_attention
            else:
                self._ema_attention = (
                    alpha * latest.avg_attention + (1 - alpha) * self._ema_attention
                )

        # Evaluate each rule
        if self._cfg.rule_break_suggestion:
            self._check_break(history, session_duration_minutes)
        if self._cfg.rule_attention_declining:
            self._check_attention_declining(history)
        if self._cfg.rule_multiple_drowsy:
            self._check_multiple_drowsy(history)
        if self._cfg.rule_frequent_distraction:
            self._check_frequent_distraction(history)
        if self._cfg.rule_high_fatigue:
            self._check_high_fatigue(history)
        if self._cfg.rule_microsleep_alert:
            self._check_microsleep(history)

        return self.active_suggestions

    def _activate(
        self, kind: SuggestionKind, message: str, severity: int, minute: int,
    ) -> None:
        """Add a suggestion if not already active."""
        if kind not in self._active:
            logger.info("Suggestion activated: %s", kind)
            self._active[kind] = Suggestion(
                kind=kind,
                message=message,
                severity=severity,
                triggered_at_minute=minute,
            )

    def _resolve(self, kind: SuggestionKind) -> None:
        """Remove a suggestion (condition resolved)."""
        if kind in self._active:
            logger.info("Suggestion resolved: %s", kind)
            del self._active[kind]

    # --- Rule 1: Break Suggestion (fatigue-adjusted) ---

    def _check_break(
        self, history: list[MinuteRow], session_min: int,
    ) -> None:
        threshold = self._cfg.break_suggestion_after_minutes
        # If PERCLOS is elevated, suggest break earlier
        if (
            self._ema_perclos is not None
            and self._ema_perclos > self._cfg.perclos_fatigue_threshold
        ):
            threshold = int(threshold * 0.75)

        if session_min >= threshold:
            hours = session_min / 60
            self._activate(
                SuggestionKind.BREAK_SUGGESTION,
                f"You've been driving {hours:.1f} hours. Consider a 15-minute break.",
                severity=1,
                minute=history[-1].minute_index,
            )

    # --- Rule 2: Attention Declining ---

    def _check_attention_declining(self, history: list[MinuteRow]) -> None:
        latest = history[-1]
        cfg = self._cfg
        factor = self._time_factor(self._session_minutes)

        attn = latest.avg_attention
        thresh = cfg.attention_declining_threshold * factor
        if attn is not None and attn < thresh:
            if self._ema_attention is not None and self._ema_attention < thresh:
                self._activate(
                    SuggestionKind.ATTENTION_DECLINING,
                    "Your attention is dropping. Rest recommended.",
                    severity=2,
                    minute=latest.minute_index,
                )
        elif (
            self._ema_attention is not None
            and self._ema_attention >= cfg.attention_declining_resolve
        ):
            self._resolve(SuggestionKind.ATTENTION_DECLINING)

    # --- Rule 3: Multiple Drowsy Moments ---

    def _check_multiple_drowsy(self, history: list[MinuteRow]) -> None:
        lookback = self._cfg.drowsy_lookback_minutes
        recent = history[-lookback:]
        total = sum(r.drowsy_count for r in recent)
        factor = self._time_factor(self._session_minutes)
        thresh = max(1, int(self._cfg.drowsy_count_threshold * factor))

        if total >= thresh:
            self._activate(
                SuggestionKind.MULTIPLE_DROWSY,
                "Multiple drowsy moments detected. Please pull over soon.",
                severity=3,
                minute=history[-1].minute_index,
            )
        else:
            self._resolve(SuggestionKind.MULTIPLE_DROWSY)

    # --- Rule 4: Frequent Distraction ---

    def _check_frequent_distraction(self, history: list[MinuteRow]) -> None:
        lookback = self._cfg.distraction_lookback_minutes
        recent = history[-lookback:]
        total = sum(r.distraction_count for r in recent)
        factor = self._time_factor(self._session_minutes)
        thresh = max(1, int(self._cfg.distraction_count_threshold * factor))

        if total >= thresh:
            self._activate(
                SuggestionKind.FREQUENT_DISTRACTION,
                "Frequent distraction detected. Stay focused on the road.",
                severity=2,
                minute=history[-1].minute_index,
            )
        else:
            self._resolve(SuggestionKind.FREQUENT_DISTRACTION)

    # --- Rule 5: High Fatigue (PERCLOS-based) ---

    def _check_high_fatigue(self, history: list[MinuteRow]) -> None:
        latest = history[-1]

        # Don't trigger or resolve during heavy occlusion (sunglasses)
        # PERCLOS reads 0.0 during occlusion — unreliable
        if latest.occlusion_pct > 0.5:
            return

        ema = self._ema_perclos
        factor = self._time_factor(self._session_minutes)
        perclos_thresh = self._cfg.perclos_fatigue_threshold * factor
        if ema is not None and ema > perclos_thresh:
            self._activate(
                SuggestionKind.HIGH_FATIGUE,
                "High fatigue level detected. Consider stopping.",
                severity=2,
                minute=latest.minute_index,
            )
        elif ema is not None and ema < self._cfg.perclos_fatigue_resolve:
            self._resolve(SuggestionKind.HIGH_FATIGUE)

    # --- Rule 6: Microsleep Alert ---

    def _check_microsleep(self, history: list[MinuteRow]) -> None:
        latest = history[-1]

        if latest.microsleep_count >= 1:
            self._activate(
                SuggestionKind.MICROSLEEP_ALERT,
                "Microsleep detected. Stop driving immediately.",
                severity=3,
                minute=latest.minute_index,
            )
        else:
            clear_min = self._cfg.microsleep_clear_minutes
            recent = history[-clear_min:]
            if all(r.microsleep_count == 0 for r in recent) and len(recent) >= clear_min:
                self._resolve(SuggestionKind.MICROSLEEP_ALERT)
