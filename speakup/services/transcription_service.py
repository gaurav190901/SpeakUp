"""
TranscriptionService — speech-to-text for SpeakUp practice sessions.

Wraps the configured provider (see ``transcription_providers``) and finds the
WAV that belongs to a recording. Calls block, so the web app runs them on its
background worker (see ``speakup.web.processing``).
"""

from __future__ import annotations

import logging
from pathlib import Path

from speakup.config.settings import settings
from speakup.services.transcription_providers import (
    BaseTranscriptionProvider,
    get_provider,
)
from speakup.services.transcription_schemas import (
    TranscriptResult,
    TranscriptionStatus,
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# TranscriptionService
# ---------------------------------------------------------------------------

class TranscriptionService:
    """Transcribes recordings with the configured provider."""

    def __init__(
        self,
        provider: BaseTranscriptionProvider | None = None,
        backend: str | None = None,
    ) -> None:
        # In TEST_MODE, always use the mock provider regardless of config
        if provider is None and settings.TEST_MODE:
            from speakup.services.transcription_providers import MockTranscriptionProvider
            provider = MockTranscriptionProvider(
                transcript="This is a test-mode transcript. "
                           "Real transcription requires a microphone and Whisper model.",
                language="en",
            )
        self._provider: BaseTranscriptionProvider = (
            provider or get_provider(backend=backend)
        )
        self._status: str = TranscriptionStatus.PENDING

    # ------------------------------------------------------------------ #
    # Properties                                                            #
    # ------------------------------------------------------------------ #

    @property
    def status(self) -> str:
        return self._status

    @property
    def backend_name(self) -> str:
        return self._provider.backend_name

    # ------------------------------------------------------------------ #
    # WAV path resolution
    # ------------------------------------------------------------------ #

    @staticmethod
    def resolve_wav_path(recording_path: str | Path) -> Path:
        """
        Given an MP4 or WAV path, return the sibling WAV file path.

        Recording format (from the recording service):
            recordings/YYYY/MM/session_<id>.mp4   ← video
            recordings/YYYY/MM/session_<id>.wav   ← audio (sibling)
        """
        p = Path(recording_path)
        wav = p.with_suffix(".wav")
        if wav.exists():
            return wav
        # Fallback: try the path itself if it's already a WAV
        if p.suffix.lower() == ".wav" and p.exists():
            return p
        # Return the expected WAV path even if it doesn't exist yet
        # (the provider will raise TranscriptionError with a clear message)
        return wav

    def _resolve_audio_path(self, audio_path: str | Path) -> Path:
        p = Path(audio_path)
        if p.suffix.lower() == ".mp4":
            return self.resolve_wav_path(p)
        return p

    # ------------------------------------------------------------------ #
    # Transcription                                                        #
    # ------------------------------------------------------------------ #

    def transcribe_sync(
        self, audio_path: str | Path
    ) -> TranscriptResult:
        """Transcribe *audio_path* in the calling thread (blocking)."""
        resolved = self._resolve_audio_path(audio_path)
        result = self._provider.transcribe(resolved)
        self._status = (
            TranscriptionStatus.COMPLETED
            if result.has_content
            else TranscriptionStatus.FAILED
        )
        return result
