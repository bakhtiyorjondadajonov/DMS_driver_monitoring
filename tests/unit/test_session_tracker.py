"""Tests for session auto-tracking state machine."""

from dms.runtime.session_tracker import SessionState, SessionTracker


class TestSessionTracker:
    def test_starts_idle(self) -> None:
        st = SessionTracker()
        assert st.state == SessionState.IDLE

    def test_starts_session_after_threshold(self) -> None:
        st = SessionTracker(start_threshold=3)
        assert st.update(True, 0.0) is None
        assert st.update(True, 0.1) is None
        result = st.update(True, 0.2)
        assert result is not None
        assert result["event"] == "session_started"
        assert result["session_id"] is not None
        assert st.state == SessionState.ACTIVE

    def test_no_start_without_consecutive(self) -> None:
        st = SessionTracker(start_threshold=3)
        st.update(True, 0.0)
        st.update(False, 0.1)
        st.update(True, 0.2)
        st.update(True, 0.3)
        assert st.state == SessionState.IDLE

    def test_enters_ending_on_face_lost(self) -> None:
        st = SessionTracker(start_threshold=1)
        st.update(True, 0.0)
        assert st.state == SessionState.ACTIVE
        st.update(False, 1.0)
        assert st.state == SessionState.ENDING

    def test_resumes_if_face_returns(self) -> None:
        st = SessionTracker(start_threshold=1, end_grace_period_s=10.0)
        st.update(True, 0.0)
        st.update(False, 1.0)
        assert st.state == SessionState.ENDING
        st.update(True, 5.0)
        assert st.state == SessionState.ACTIVE

    def test_ends_after_grace_period(self) -> None:
        st = SessionTracker(start_threshold=1, end_grace_period_s=5.0)
        st.update(True, 0.0)
        st.update(False, 1.0)
        result = st.update(False, 7.0)
        assert result is not None
        assert result["event"] == "session_ended"
        assert result["session_id"] is not None
        assert result["duration_s"] > 0
        assert st.state == SessionState.IDLE
        assert st.current_session_id is None

    def test_reset(self) -> None:
        st = SessionTracker(start_threshold=1)
        st.update(True, 0.0)
        assert st.state == SessionState.ACTIVE
        st.reset()
        assert st.state == SessionState.IDLE
