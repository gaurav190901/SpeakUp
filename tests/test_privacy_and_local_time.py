"""
tests/test_privacy_and_local_time.py — personal data stays out of the logs, and
days are counted in the user's own time zone.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta, timezone

import pytest

from speakup.config.settings import settings
from speakup.database.connection import get_session, init_db
from speakup.database.repository import AnalysisResultRepository, PracticeSessionRepository
from speakup.services.auth_service import AuthenticationService
from speakup.services.gamification_service import GamificationService
from speakup.services.progress_service import ProgressService
from speakup.utils import helpers
from tests.conftest import make_user, make_word

INDIA = timezone(timedelta(hours=5, minutes=30))


class TestLogPrivacy:

    @pytest.mark.parametrize("log_sql", [False, True])
    def test_sign_up_details_are_never_logged(self, monkeypatch, caplog, log_sql):
        monkeypatch.setattr(settings, "LOG_SQL", log_sql)
        with caplog.at_level(logging.INFO):
            init_db("sqlite:///:memory:")
            AuthenticationService().register("Asha", "asha@example.com", "GoodPassword123")
        assert ("INSERT INTO user_credentials" in caplog.text) is log_sql
        assert "asha@example.com" not in caplog.text
        assert "pbkdf2_sha256$" not in caplog.text


class TestLocalDays:

    @pytest.fixture(autouse=True)
    def _india(self, monkeypatch):
        # 03:00 on 2 January in India is still 1 January in UTC.
        monkeypatch.setattr(helpers, "_local_tz", lambda: INDIA)
        monkeypatch.setattr(helpers, "_utc_now",
                            lambda: datetime(2026, 1, 1, 21, 30, tzinfo=timezone.utc))

    def _practise(self, db, user, word, when):
        repo = PracticeSessionRepository(db)
        ps = repo.create(user_id=user.id, word_id=word.id)
        repo.update_status(ps.id, "completed", completed_at=when, duration_seconds=60)
        AnalysisResultRepository(db).create(session_id=ps.id, overall_score=70.0)

    def test_conversion(self):
        stored = datetime(2026, 1, 1, 20, 0)      # naive, as SQLite returns it
        assert helpers.format_datetime(stored) == "02 Jan 2026, 01:30"
        assert helpers.local_today() == date(2026, 1, 2)

    def test_yesterday_evening_does_not_count_for_today(self, db_session):
        user, word = make_user(db_session), make_word(db_session)
        with get_session() as db:             # 20:30 on 1 January in India
            self._practise(db, user, word, datetime(2026, 1, 1, 15, 0, tzinfo=timezone.utc))
        snapshot = GamificationService().get_snapshot(user.id)
        assert snapshot.daily_goal.achieved == 0
        assert snapshot.streak.practiced_today is False

    def test_streak_uses_local_days(self, db_session):
        user, word = make_user(db_session), make_word(db_session)
        with get_session() as db:             # 1 January 20:30, then 2 January 01:30
            self._practise(db, user, word, datetime(2026, 1, 1, 15, 0, tzinfo=timezone.utc))
            self._practise(db, user, word, datetime(2026, 1, 1, 20, 0, tzinfo=timezone.utc))
        snapshot = GamificationService().get_snapshot(user.id)
        assert snapshot.streak.current_streak == 2
        assert snapshot.daily_goal.achieved == 1
        assert ProgressService().get_current_streak(user.id) == 2
