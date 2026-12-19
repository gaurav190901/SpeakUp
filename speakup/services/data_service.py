"""
Export, backup and deletion of locally stored data.

Exports and deletions only ever touch one profile. A backup copies the whole
database, so it is written to a folder on this computer instead of being
offered as a download to whichever profile is signed in.
"""

from __future__ import annotations

import csv
import io
import json
import logging
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

from speakup.config.settings import settings
from speakup.database.connection import get_session
from speakup.database.repository import (
    AnalysisResultRepository,
    PracticeSessionRepository,
    UserRepository,
)
from speakup.utils.helpers import to_local

logger = logging.getLogger(__name__)

EXPORT_FIELDS = (
    "session_id", "date", "topic", "category", "difficulty", "duration_seconds",
    "overall_score", "fluency_score", "vocabulary_score", "grammar_score",
    "confidence_score", "words_per_minute", "filler_word_count", "transcript",
)


class DataService:
    """Data controls for one profile."""

    def __init__(self, user_id: int) -> None:
        self._user_id = user_id

    # ---- export -----------------------------------------------------------

    def export_rows(self) -> list[dict]:
        """Every scored session, newest first."""
        with get_session() as db:
            rows = AnalysisResultRepository(db).get_rich_history_for_user(
                self._user_id, limit=None
            )
        for row in rows:
            row["date"] = to_local(row["completed_at"]).strftime("%Y-%m-%d %H:%M")
            row["topic"] = row["word"]
        return [{field: row[field] for field in EXPORT_FIELDS} for row in rows]

    def export_csv(self) -> bytes:
        buffer = io.StringIO(newline="")
        writer = csv.DictWriter(buffer, fieldnames=EXPORT_FIELDS)
        writer.writeheader()
        writer.writerows(self.export_rows())
        return buffer.getvalue().encode("utf-8-sig")   # BOM so Excel reads UTF-8

    def export_json(self) -> bytes:
        return json.dumps(self.export_rows(), indent=2, ensure_ascii=False).encode("utf-8")

    # ---- backup -----------------------------------------------------------

    def create_backup(self) -> Path:
        """Copy the live database (all profiles) into the backups folder."""
        folder = Path(settings.BACKUPS_DIR)
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / f"speakup_backup_{datetime.now():%Y%m%d_%H%M%S_%f}.db"
        # SQLite's backup API includes recent changes still in the WAL file,
        # which a plain file copy would miss.
        with get_session() as db, closing(sqlite3.connect(target)) as copy:
            db.connection().connection.driver_connection.backup(copy)
        logger.info("Database backed up to %s", target)
        return target

    # ---- deletion ---------------------------------------------------------

    def session_ids(self) -> list[int]:
        with get_session() as db:
            return [ps.id for ps in PracticeSessionRepository(db).get_by_user(self._user_id)]

    def recording_files(self) -> list[Path]:
        """This profile's recordings. Files outside the recordings folder are ignored."""
        with get_session() as db:
            paths = [Path(ps.recording_path)
                     for ps in PracticeSessionRepository(db).get_by_user(self._user_id)
                     if ps.recording_path]
        root = Path(settings.RECORDINGS_DIR).resolve()
        files = {
            candidate
            for path in paths
            for candidate in (path.resolve(), path.resolve().with_suffix(".wav"))
            if candidate.is_relative_to(root) and candidate.is_file()
        }
        return sorted(files)

    def delete_recordings(self) -> tuple[int, int]:
        """Delete recordings but keep scores. Returns (deleted, failed)."""
        deleted = failed = 0
        for path in self.recording_files():
            try:
                path.unlink()
                deleted += 1
            except OSError as exc:
                logger.warning("Could not delete %s: %s", path, exc)
                failed += 1
        logger.info("Deleted %d recordings for user_id=%s.", deleted, self._user_id)
        return deleted, failed

    def clear_profile(self) -> bool:
        """Delete recordings, history and preferences; the account itself stays.

        Returns False, leaving history in place, if a recording can't be deleted:
        its location would otherwise be lost.
        """
        _, failed = self.delete_recordings()
        if failed:
            return False
        with get_session() as db:
            UserRepository(db).clear_profile_data(self._user_id)
        logger.info("Cleared practice data for user_id=%s.", self._user_id)
        return True
