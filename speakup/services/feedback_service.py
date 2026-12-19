"""
speakup/services/feedback_service.py
──────────────────────────────────────
FeedbackService — orchestrates the AI feedback engine.

Responsibilities
────────────────
- Build a FeedbackRequest from session data
- Select the appropriate provider (local or LLM) with automatic fallback

Fallback chain
──────────────
    LLMFeedbackProvider  →  (on any error)  →  LocalFeedbackProvider

Usage
─────
    request = FeedbackService.build_request(analysis_result, transcript=text)
    result = FeedbackService().analyze_sync(request)

Not connected to the web app yet: results pages show the rule-based feedback
from ``speakup.services.analysis.feedback``.
"""

from __future__ import annotations

import logging

from speakup.services.feedback_providers import (
    BaseFeedbackProvider,
    LocalFeedbackProvider,
    get_feedback_provider,
)
from speakup.services.feedback_schemas import AIFeedbackResult, FeedbackRequest

logger = logging.getLogger(__name__)


# ============================================================================
# FeedbackService — facade
# ============================================================================

class FeedbackService:
    """Generates detailed feedback for one session."""

    def __init__(
        self,
        provider:  BaseFeedbackProvider | None = None,
        backend:   str | None = None,
    ) -> None:
        self._provider: BaseFeedbackProvider = provider or get_feedback_provider(backend)

    @property
    def backend_name(self) -> str:
        return self._provider.backend_name

    # ------------------------------------------------------------------ #
    # Analysis                                                             #
    # ------------------------------------------------------------------ #

    def analyze_sync(self, request: FeedbackRequest) -> AIFeedbackResult:
        """Blocking analysis — runs in the calling thread."""
        result = self._provider.analyze(request)
        if result.error and not isinstance(self._provider, LocalFeedbackProvider):
            logger.warning("Sync fallback: %s", result.error)
            local = LocalFeedbackProvider().analyze(request)
            local.warning = f"LLM unavailable ({result.error}). Local analysis shown."
            return local
        return result

    # ------------------------------------------------------------------ #
    # Factory helper                                                        #
    # ------------------------------------------------------------------ #

    @staticmethod
    def build_request(
        analysis_result:  dict,
        transcript:       str = "",
        topic:            str = "",
        category:         str = "",
        duration_seconds: int = 0,
        prior_avg_overall:    float | None = None,
        prior_avg_confidence: float | None = None,
    ) -> FeedbackRequest:
        """
        Build a FeedbackRequest from the analysis_result dict and session info.

        Args:
            analysis_result:  Output of ``SpeechAnalysisResult.to_ui_dict()``
                              or ``AnalysisService.get_result_for_session()``.
            transcript:       Plain-text transcript.
            topic:            Topic word (e.g. "Leadership").
            category:         Topic category (e.g. "Business").
            duration_seconds: Recorded duration.
            prior_avg_overall:     User's historical average overall score.
            prior_avg_confidence:  User's historical average confidence score.

        Returns:
            :class:`FeedbackRequest` ready for provider.analyze().
        """
        return FeedbackRequest(
            transcript=transcript,
            topic=topic,
            category=category,
            duration_seconds=duration_seconds,
            words_per_minute=analysis_result.get("words_per_minute") or 0.0,
            filler_word_count=analysis_result.get("filler_word_count") or 0,
            filler_counts=analysis_result.get("filler_counts") or {},
            fluency_score=analysis_result.get("fluency_score") or 0.0,
            vocabulary_score=analysis_result.get("vocabulary_score") or 0.0,
            grammar_score=analysis_result.get("grammar_score") or 0.0,
            confidence_score=analysis_result.get("confidence_score") or 0.0,
            overall_score=analysis_result.get("overall_score") or 0.0,
            repeated_words=analysis_result.get("repeated_words") or {},
            prior_avg_overall=prior_avg_overall,
            prior_avg_confidence=prior_avg_confidence,
        )
