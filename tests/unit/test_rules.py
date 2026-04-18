"""Tests for analytics rule engine."""

from dms.analytics.rules import RuleEngine
from dms.analytics.schemas import MinuteRow, SuggestionKind
from dms.config import AnalyticsConfig


def _cfg(**overrides) -> AnalyticsConfig:  # noqa: ANN003
    return AnalyticsConfig(**overrides)


def _row(
    minute_index: int = 0,
    avg_attention: float | None = 0.8,
    perclos: float = 0.05,
    drowsy_count: int = 0,
    microsleep_count: int = 0,
    distraction_count: int = 0,
    **kwargs,  # noqa: ANN003
) -> MinuteRow:
    return MinuteRow(
        minute_index=minute_index,
        ts_start=float(minute_index * 60),
        frame_count=1800,
        avg_attention=avg_attention,
        perclos=perclos,
        drowsy_count=drowsy_count,
        microsleep_count=microsleep_count,
        distraction_count=distraction_count,
        **kwargs,
    )


class TestBreakSuggestion:
    def test_fires_at_120_min(self) -> None:
        engine = RuleEngine(_cfg(break_suggestion_after_minutes=120))
        history = [_row(minute_index=i) for i in range(120)]
        engine.evaluate(history, 120)
        kinds = [s.kind for s in engine.active_suggestions]
        assert SuggestionKind.BREAK_SUGGESTION in kinds

    def test_not_before_threshold(self) -> None:
        engine = RuleEngine(_cfg(break_suggestion_after_minutes=120))
        history = [_row(minute_index=i) for i in range(119)]
        engine.evaluate(history, 119)
        kinds = [s.kind for s in engine.active_suggestions]
        assert SuggestionKind.BREAK_SUGGESTION not in kinds

    def test_fires_earlier_with_high_perclos(self) -> None:
        engine = RuleEngine(_cfg(break_suggestion_after_minutes=120))
        # High PERCLOS → threshold reduced to 90 min
        history = [_row(minute_index=i, perclos=0.30) for i in range(95)]
        for row in history:
            engine.evaluate(history[:row.minute_index + 1], row.minute_index + 1)
        kinds = [s.kind for s in engine.active_suggestions]
        assert SuggestionKind.BREAK_SUGGESTION in kinds


class TestAttentionDeclining:
    def test_fires_on_low_attention(self) -> None:
        engine = RuleEngine(_cfg())
        history = [_row(minute_index=i, avg_attention=0.45) for i in range(5)]
        # Feed multiple evaluations to build EMA
        for i in range(len(history)):
            engine.evaluate(history[: i + 1], i + 1)
        kinds = [s.kind for s in engine.active_suggestions]
        assert SuggestionKind.ATTENTION_DECLINING in kinds

    def test_resolves_on_recovery(self) -> None:
        engine = RuleEngine(_cfg())
        # Trigger
        low = [_row(minute_index=i, avg_attention=0.40) for i in range(5)]
        for i in range(len(low)):
            engine.evaluate(low[: i + 1], i + 1)
        assert SuggestionKind.ATTENTION_DECLINING in [s.kind for s in engine.active_suggestions]

        # Recover — need sustained high attention for EMA to catch up
        history = list(low)
        for j in range(10):
            history.append(_row(minute_index=5 + j, avg_attention=0.85))
            engine.evaluate(history, 6 + j)
        kinds = [s.kind for s in engine.active_suggestions]
        assert SuggestionKind.ATTENTION_DECLINING not in kinds


class TestMultipleDrowsy:
    def test_fires_on_threshold(self) -> None:
        engine = RuleEngine(_cfg(drowsy_count_threshold=3, drowsy_lookback_minutes=10))
        history = [
            _row(minute_index=0, drowsy_count=1),
            _row(minute_index=1, drowsy_count=1),
            _row(minute_index=2, drowsy_count=1),
        ]
        engine.evaluate(history, 3)
        kinds = [s.kind for s in engine.active_suggestions]
        assert SuggestionKind.MULTIPLE_DROWSY in kinds

    def test_resolves_when_below(self) -> None:
        engine = RuleEngine(_cfg(drowsy_count_threshold=3, drowsy_lookback_minutes=2))
        # Trigger
        history = [_row(minute_index=i, drowsy_count=2) for i in range(2)]
        engine.evaluate(history, 2)
        assert SuggestionKind.MULTIPLE_DROWSY in [s.kind for s in engine.active_suggestions]

        # Old minutes roll off
        history.append(_row(minute_index=2, drowsy_count=0))
        history.append(_row(minute_index=3, drowsy_count=0))
        engine.evaluate(history, 4)
        kinds = [s.kind for s in engine.active_suggestions]
        assert SuggestionKind.MULTIPLE_DROWSY not in kinds


class TestFrequentDistraction:
    def test_fires(self) -> None:
        engine = RuleEngine(_cfg(distraction_count_threshold=4, distraction_lookback_minutes=5))
        history = [_row(minute_index=i, distraction_count=2) for i in range(3)]
        engine.evaluate(history, 3)
        kinds = [s.kind for s in engine.active_suggestions]
        assert SuggestionKind.FREQUENT_DISTRACTION in kinds


class TestHighFatigue:
    def test_fires_on_high_perclos(self) -> None:
        engine = RuleEngine(_cfg(perclos_fatigue_threshold=0.25))
        history = [_row(minute_index=i, perclos=0.35) for i in range(5)]
        for i in range(len(history)):
            engine.evaluate(history[: i + 1], i + 1)
        kinds = [s.kind for s in engine.active_suggestions]
        assert SuggestionKind.HIGH_FATIGUE in kinds

    def test_resolves_on_low_perclos(self) -> None:
        engine = RuleEngine(_cfg(perclos_fatigue_threshold=0.25, perclos_fatigue_resolve=0.15))
        # Trigger
        high = [_row(minute_index=i, perclos=0.35) for i in range(5)]
        for i in range(len(high)):
            engine.evaluate(high[: i + 1], i + 1)
        assert SuggestionKind.HIGH_FATIGUE in [s.kind for s in engine.active_suggestions]

        # Recover with sustained low PERCLOS
        for j in range(10):
            high.append(_row(minute_index=5 + j, perclos=0.02))
            engine.evaluate(high, 6 + j)
        kinds = [s.kind for s in engine.active_suggestions]
        assert SuggestionKind.HIGH_FATIGUE not in kinds


class TestMicrosleepAlert:
    def test_fires(self) -> None:
        engine = RuleEngine(_cfg())
        history = [_row(minute_index=0, microsleep_count=1)]
        engine.evaluate(history, 1)
        kinds = [s.kind for s in engine.active_suggestions]
        assert SuggestionKind.MICROSLEEP_ALERT in kinds

    def test_resolves_after_clear_minutes(self) -> None:
        engine = RuleEngine(_cfg(microsleep_clear_minutes=2))
        # Trigger
        history = [_row(minute_index=0, microsleep_count=1)]
        engine.evaluate(history, 1)

        # 2 clean minutes
        history.append(_row(minute_index=1, microsleep_count=0))
        history.append(_row(minute_index=2, microsleep_count=0))
        engine.evaluate(history, 3)
        kinds = [s.kind for s in engine.active_suggestions]
        assert SuggestionKind.MICROSLEEP_ALERT not in kinds


class TestRuleToggles:
    def test_rule_disabled(self) -> None:
        engine = RuleEngine(_cfg(rule_microsleep_alert=False))
        history = [_row(minute_index=0, microsleep_count=5)]
        engine.evaluate(history, 1)
        kinds = [s.kind for s in engine.active_suggestions]
        assert SuggestionKind.MICROSLEEP_ALERT not in kinds

    def test_all_rules_disabled(self) -> None:
        engine = RuleEngine(_cfg(rules_enabled=False))
        history = [_row(minute_index=0, microsleep_count=5, drowsy_count=10)]
        engine.evaluate(history, 1)
        assert len(engine.active_suggestions) == 0

    def test_suggestions_are_sticky(self) -> None:
        engine = RuleEngine(_cfg())
        history = [_row(minute_index=0, microsleep_count=1)]
        engine.evaluate(history, 1)
        assert SuggestionKind.MICROSLEEP_ALERT in [s.kind for s in engine.active_suggestions]

        # Neutral minute — should NOT resolve (need 2 clean minutes)
        history.append(_row(minute_index=1, microsleep_count=0))
        engine.evaluate(history, 2)
        assert SuggestionKind.MICROSLEEP_ALERT in [s.kind for s in engine.active_suggestions]


class TestTimeEscalation:
    """Test that thresholds become more sensitive with driving duration."""

    def test_time_factor_values(self) -> None:
        assert RuleEngine._time_factor(0) == 1.0
        assert RuleEngine._time_factor(30) == 1.0
        assert RuleEngine._time_factor(59) == 1.0
        assert RuleEngine._time_factor(60) == 0.85
        assert RuleEngine._time_factor(90) == 0.85
        assert RuleEngine._time_factor(119) == 0.85
        assert RuleEngine._time_factor(120) == 0.70
        assert RuleEngine._time_factor(300) == 0.70

    def test_fatigue_easier_to_trigger_after_2_hours(self) -> None:
        """PERCLOS 0.20 should NOT trigger at minute 30 but SHOULD at minute 150."""
        engine = RuleEngine(_cfg(perclos_fatigue_threshold=0.25))

        # At minute 30 (factor=1.0): threshold=0.25, PERCLOS=0.20 → no trigger
        history = [_row(minute_index=i, perclos=0.20) for i in range(30)]
        for i in range(len(history)):
            engine.evaluate(history[: i + 1], i + 1)
        kinds = [s.kind for s in engine.active_suggestions]
        assert SuggestionKind.HIGH_FATIGUE not in kinds

        # At minute 150 (factor=0.70): threshold=0.175, PERCLOS=0.20 → triggers
        for i in range(30, 155):
            history.append(_row(minute_index=i, perclos=0.20))
            engine.evaluate(history, i + 1)
        kinds = [s.kind for s in engine.active_suggestions]
        assert SuggestionKind.HIGH_FATIGUE in kinds

    def test_drowsy_count_lower_after_2_hours(self) -> None:
        """At 2+ hours, drowsy_count_threshold of 3 becomes 2."""
        engine = RuleEngine(_cfg(drowsy_count_threshold=3))

        # 2 drowsy events at minute 130 (factor=0.70): thresh=max(1, 3*0.70)=2
        history = [_row(minute_index=i) for i in range(128)]
        history.append(_row(minute_index=128, drowsy_count=1))
        history.append(_row(minute_index=129, drowsy_count=1))
        engine.evaluate(history, 130)
        kinds = [s.kind for s in engine.active_suggestions]
        assert SuggestionKind.MULTIPLE_DROWSY in kinds

    def test_distraction_count_lower_after_2_hours(self) -> None:
        """At 2+ hours, distraction_count_threshold of 4 becomes 2."""
        engine = RuleEngine(_cfg(distraction_count_threshold=4))

        history = [_row(minute_index=i) for i in range(128)]
        history.append(_row(minute_index=128, distraction_count=1))
        history.append(_row(minute_index=129, distraction_count=2))
        engine.evaluate(history, 130)
        kinds = [s.kind for s in engine.active_suggestions]
        assert SuggestionKind.FREQUENT_DISTRACTION in kinds
