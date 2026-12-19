"""Database start-up routine."""

from __future__ import annotations

import logging

from speakup.config.settings import settings
from speakup.database.connection import init_db

logger = logging.getLogger(__name__)


def bootstrap_database() -> None:
    """Initialise the database and make sure the topic pool is up to date.

    1. Create all tables (idempotent — safe to call on every launch).
    2. Seed topics into an empty database, or refresh the bundled wording.
    """
    from speakup.services.word_service import WordService  # noqa: PLC0415

    logger.info("Bootstrapping database…")
    settings.ensure_directories()

    try:
        init_db(seed_default_user=False)
        logger.info("Database initialised successfully.")
    except Exception as exc:
        logger.critical("Database initialisation failed: %s", exc, exc_info=True)
        raise

    try:
        word_service = WordService()
        seeded = word_service.seed_words_if_empty()
        if seeded:
            logger.info("Word pool seeded with %d words.", seeded)
        else:
            word_service.sync_bundled_topics()
    except Exception as exc:
        logger.warning("Word seeding failed (non-fatal): %s", exc)
