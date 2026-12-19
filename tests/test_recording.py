"""
tests/test_recording.py — storing finished recordings on sessions.

Covers:
    8.  Session lifecycle — complete_session stores recording_path in DB
    9.  Session lifecycle — minimum duration enforcement in repository
    10. WordService.complete_practice — passes recording_path to DB
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

# ---------------------------------------------------------------------------
# Project imports
# ---------------------------------------------------------------------------
from speakup.config.settings import settings           # noqa: E402
from tests.conftest import make_user, make_word, make_session  # noqa: E402


# ===========================================================================
# 7. Session DB — complete_session stores recording_path
# ===========================================================================

class TestSessionRecordingPath:

    def test_complete_session_stores_recording_path(self, db_session):
        from speakup.database.repository import PracticeSessionRepository
        user = make_user(db_session, "RecPathUser")
        word = make_word(db_session, "RecPathWord")
        ps   = make_session(db_session, user.id, word.id)

        repo = PracticeSessionRepository(db_session)
        repo.complete_session(
            ps.id,
            duration_seconds=75,
            recording_path="/recordings/2026/09/session_1.mp4",
        )
        db_session.commit()

        db_session.refresh(ps)
        assert ps.recording_path == "/recordings/2026/09/session_1.mp4"
        assert ps.duration_seconds == 75

    def test_complete_session_without_recording_path(self, db_session):
        from speakup.database.repository import PracticeSessionRepository
        user = make_user(db_session, "NoPathUser")
        word = make_word(db_session, "NoPathWord")
        ps   = make_session(db_session, user.id, word.id)

        repo = PracticeSessionRepository(db_session)
        repo.complete_session(ps.id, duration_seconds=65)
        db_session.commit()

        db_session.refresh(ps)
        assert ps.recording_path is None
        assert ps.duration_seconds == 65

    def test_complete_session_sets_completed_at(self, db_session):
        from speakup.database.repository import PracticeSessionRepository
        user = make_user(db_session, "CompAtUser")
        word = make_word(db_session, "CompAtWord")
        ps   = make_session(db_session, user.id, word.id)

        repo = PracticeSessionRepository(db_session)
        repo.complete_session(ps.id, duration_seconds=70)
        db_session.commit()

        db_session.refresh(ps)
        assert ps.completed_at is not None

    def test_recording_path_persists_across_session_query(self, db_session):
        from speakup.database.repository import PracticeSessionRepository
        user = make_user(db_session, "PersistUser")
        word = make_word(db_session, "PersistWord")
        ps   = make_session(db_session, user.id, word.id)

        repo = PracticeSessionRepository(db_session)
        expected_path = "/recordings/2026/09/session_999.mp4"
        repo.complete_session(ps.id, duration_seconds=80, recording_path=expected_path)
        db_session.commit()

        # Re-fetch from DB
        fetched = repo.get_by_id(ps.id)
        assert fetched.recording_path == expected_path


# ===========================================================================
# 8. WordService.complete_practice — passes recording_path
# ===========================================================================

class TestWordServiceCompletePractice:

    def test_complete_practice_with_recording_path(self, engine):
        from speakup.services.word_service import WordService
        from speakup.database.connection import get_session
        from speakup.database.models import PracticeSession

        ws = WordService()
        ws.seed_words_if_empty()

        result = ws.assign_topic(user_id=1)
        sid    = result["session_id"]
        ws.start_practice(sid)

        path = "/recordings/2026/09/session_1.mp4"
        ok   = ws.complete_practice(
            session_id=sid,
            duration_seconds=75,
            recording_path=path,
        )
        assert ok is True

        # Verify recording_path was stored
        with get_session() as session:
            ps = session.get(PracticeSession, sid)
            assert ps is not None
            assert ps.recording_path == path
            assert ps.duration_seconds == 75

    def test_complete_practice_without_recording_path(self, engine):
        from speakup.services.word_service import WordService
        ws = WordService()
        ws.seed_words_if_empty()

        result = ws.assign_topic(user_id=1)
        sid    = result["session_id"]
        ws.start_practice(sid)
        ok     = ws.complete_practice(sid, duration_seconds=65)
        assert ok is True
