"""
tests/test_data_controls.py — export, backup and deletion from the web Settings page.
"""

from __future__ import annotations

import csv
import io
import json
import sqlite3
from contextlib import closing

import pytest

from speakup.config.settings import settings
from speakup.web import processing
from tests.test_web import TestRecordingFlow, _csrf, _signup, app, client  # noqa: F401

_record = TestRecordingFlow()._record


@pytest.fixture(autouse=True)
def _backups(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "BACKUPS_DIR", tmp_path / "backups")


def _post(client, path, **data):
    return client.post(path, data={"csrf_token": _csrf(client), **data}, follow_redirects=True)


def _wavs():
    return list(settings.RECORDINGS_DIR.rglob("*.wav"))


def _two_users(app):
    alice, bob = app.test_client(), app.test_client()
    _signup(alice, "Alice", "alice@example.com")
    _signup(bob, "Bob", "bob@example.com")
    return alice, _record(alice)[0], bob, _record(bob)[0]


def test_controls_require_sign_in(client):
    assert client.get("/settings/export.csv").status_code == 302
    for path in ("backup", "delete-recordings", "clear-data"):
        res = client.post(f"/settings/{path}", data={"csrf_token": _csrf(client)})
        assert res.headers["Location"] == "/"


def test_export_contains_only_own_sessions(app):
    alice, alice_sid, _, _ = _two_users(app)
    res = alice.get("/settings/export.csv")
    assert "speakup_sessions.csv" in res.headers["Content-Disposition"]
    rows = list(csv.DictReader(io.StringIO(res.data.decode("utf-8-sig"))))
    assert [r["session_id"] for r in rows] == [str(alice_sid)]
    assert "mock transcript" in rows[0]["transcript"]

    data = json.loads(alice.get("/settings/export.json").data)
    assert [r["session_id"] for r in data] == [alice_sid]
    assert alice.get("/settings/export.exe").status_code == 404


def test_export_without_sessions_is_empty(client):
    _signup(client)
    assert json.loads(client.get("/settings/export.json").data) == []
    assert client.get("/settings/export.csv").status_code == 200


def test_backup_is_a_complete_database(client):
    _signup(client)
    _record(client)
    assert b"Backup saved to" in _post(client, "/settings/backup").data
    (backup,) = settings.BACKUPS_DIR.glob("*.db")
    with closing(sqlite3.connect(backup)) as db:
        assert db.execute("SELECT count(*) FROM analysis_results").fetchone() == (1,)


def test_delete_recordings_keeps_scores_and_other_users(app):
    alice, sid, _, bob_sid = _two_users(app)
    assert b"Deleted 1 recording." in _post(alice, "/settings/delete-recordings").data
    assert [p.stem for p in _wavs()] == [f"session_{bob_sid}"]
    assert b"mock transcript" in alice.get(f"/sessions/{sid}").data


def test_clear_data_needs_typed_confirmation(client):
    _signup(client)
    sid, _ = _record(client)
    assert b"Nothing was deleted" in _post(client, "/settings/clear-data", confirm="yes").data
    assert client.get(f"/sessions/{sid}").status_code == 200


def test_clear_data_removes_only_own_data(app):
    alice, sid, bob, bob_sid = _two_users(app)
    assert b"were deleted" in _post(alice, "/settings/clear-data", confirm="DELETE").data
    assert alice.get(f"/sessions/{sid}").status_code == 404
    assert alice.get("/practice").status_code == 200        # still signed in and usable
    assert bob.get(f"/sessions/{bob_sid}").status_code == 200
    assert [p.stem for p in _wavs()] == [f"session_{bob_sid}"]


def test_nothing_is_deleted_while_processing(client, monkeypatch):
    _signup(client)
    sid, _ = _record(client)
    processing._set(sid, processing.TRANSCRIBING, "…")
    assert _post(client, "/settings/delete-recordings").status_code == 409
    assert _post(client, "/settings/clear-data", confirm="DELETE").status_code == 409
    assert len(_wavs()) == 1


def test_history_is_kept_when_a_recording_cannot_be_deleted(client, monkeypatch):
    from pathlib import Path
    _signup(client)
    sid, _ = _record(client)

    def locked(self, missing_ok=False):
        raise PermissionError("in use")
    with monkeypatch.context() as m:
        m.setattr(Path, "unlink", locked)
        page = _post(client, "/settings/clear-data", confirm="DELETE")
    assert b"your history was kept" in page.data
    assert client.get(f"/sessions/{sid}").status_code == 200
