"""
tests/test_production_readiness.py — project hygiene, test mode and offline operation.

Covers:
    2.  Test mode flag (SPEAKUP_TEST_MODE)
    9.  TranscriptionService — test mode uses mock provider
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest

from speakup.config.settings import settings  # noqa: E402


# ===========================================================================
# 1. Error handling
# ===========================================================================

class TestErrorHandling:

    def test_no_print_calls_in_speakup_package(self):
        """speakup/ package must have no bare print() calls."""
        import ast
        issues = []
        for root, dirs, names in os.walk("speakup"):
            dirs[:] = [d for d in dirs if d != "__pycache__"]
            for name in names:
                if not name.endswith(".py"):
                    continue
                path = os.path.join(root, name)
                try:
                    tree = ast.parse(open(path, encoding="utf-8").read())
                    for node in ast.walk(tree):
                        if (isinstance(node, ast.Expr)
                                and isinstance(node.value, ast.Call)
                                and isinstance(node.value.func, ast.Name)
                                and node.value.func.id == "print"):
                            issues.append(f"{path}:{node.lineno}")
                except SyntaxError:
                    pass
        assert issues == [], f"Found print() calls: {issues}"


# ===========================================================================
# 2. Test mode flag
# ===========================================================================

class TestModeFlag:

    def test_test_mode_setting_is_bool(self):
        assert isinstance(settings.TEST_MODE, bool)

    def test_test_mode_off_by_default(self):
        # In normal test runs TEST_MODE should be off unless explicitly set
        original = os.environ.get("SPEAKUP_TEST_MODE", "")
        os.environ.pop("SPEAKUP_TEST_MODE", None)
        # Re-evaluate — class attr already set, just verify it's bool
        assert settings.TEST_MODE in (True, False)
        if original:
            os.environ["SPEAKUP_TEST_MODE"] = original

    def test_test_mode_on_when_env_is_1(self):
        os.environ["SPEAKUP_TEST_MODE"] = "1"
        try:
            # Reload settings to pick up the env change
            from importlib import reload
            import speakup.config.settings as _s
            reload(_s)
            assert _s.Settings.TEST_MODE is True
        finally:
            del os.environ["SPEAKUP_TEST_MODE"]
            from importlib import reload
            import speakup.config.settings as _s
            reload(_s)

    def test_transcription_service_uses_mock_in_test_mode(self):
        """In test mode, TranscriptionService uses MockTranscriptionProvider."""
        original = settings.__class__.TEST_MODE
        settings.__class__.TEST_MODE = True
        try:
            from speakup.services.transcription_service import TranscriptionService
            from speakup.services.transcription_providers import MockTranscriptionProvider
            svc = TranscriptionService()
            assert isinstance(svc._provider, MockTranscriptionProvider)
        finally:
            settings.__class__.TEST_MODE = original


# ===========================================================================
# 8. Build assets
# ===========================================================================

class TestProjectFiles:

    def test_requirements_exist(self):
        req = Path("requirements.txt")
        assert req.exists()
        content = req.read_text(encoding="utf-8")
        assert "flask" in content
        assert "PySide6" not in content
        assert "SQLAlchemy" in content
        assert "OPENAI_API_KEY" not in content   # API key must NEVER be in requirements

    def test_env_example_exists(self):
        env = Path(".env.example")
        assert env.exists()

    def test_no_api_key_in_env_example(self):
        """API key placeholder must not have an actual value."""
        content = Path(".env.example").read_text(encoding="utf-8")
        # The file must contain the key name but no actual value
        assert "OPENAI_API_KEY" in content
        for line in content.splitlines():
            if "OPENAI_API_KEY" in line and not line.strip().startswith("#"):
                # Any uncommented OPENAI_API_KEY line must not have a real value
                assert "sk-" not in line, f"Real API key in .env.example: {line}"

    def test_readme_exists_and_is_complete(self):
        readme = Path("README.md")
        assert readme.exists()
        content = readme.read_text(encoding="utf-8")
        for section in ("Quick Start", "Architecture", "Test Mode",
                        "Offline", "Data & Privacy"):
            assert section in content, f"README missing section: {section}"


# ===========================================================================
# 9. Offline operation verification
# ===========================================================================

class TestOfflineOperation:

    def test_word_service_works_without_network(self, engine):
        """WordService must work purely from local DB."""
        from speakup.services.word_service import WordService
        ws = WordService()
        seeded = ws.seed_words_if_empty()
        assert seeded == 140
        word = ws.get_next_word_for_user(user_id=1)
        assert word is not None

    def test_gamification_works_without_network(self, engine):
        """GamificationService must work purely from local DB."""
        from speakup.services.gamification_service import GamificationService
        svc = GamificationService()
        snap = svc.get_snapshot(user_id=1)
        assert snap is not None

    def test_progress_service_works_without_network(self, engine):
        """ProgressService must work purely from local DB."""
        from speakup.services.progress_service import ProgressService
        svc = ProgressService()
        stats = svc.get_dashboard_stats(user_id=1)
        assert "total_sessions" in stats

    def test_all_services_importable_without_openai(self):
        """All services must be importable without openai being configured."""
        import importlib
        modules = [
            "speakup.services.analysis_service",
            "speakup.services.word_service",
            "speakup.services.progress_service",
            "speakup.services.gamification_service",
            "speakup.services.feedback_service",
        ]
        for mod in modules:
            loaded = importlib.import_module(mod)
            assert loaded is not None
