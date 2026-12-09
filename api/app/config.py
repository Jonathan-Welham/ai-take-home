"""
Application configuration.

Values are read from the environment once at import time and exposed as
module-level constants.
"""

import logging
import os

logger = logging.getLogger(__name__)

# The database connection string. Defaults to the docker-compose service.
DATABASE_URL = os.environ.get(
    "DATABASE_URL", "postgresql://intake:intake@db:5432/intake"
)

# Live model calls are OPT-IN. With no key set, classification and extraction
# run offline -- see app/services/offline.py. That is the default everywhere,
# including local development, and nothing in this repo requires a key.
#
# Set ANTHROPIC_API_KEY if you specifically want to exercise the live path.
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
USE_LIVE_MODEL = bool(ANTHROPIC_API_KEY)

# Which model to use when the live path is enabled.
CLASSIFIER_MODEL = os.environ.get("CLASSIFIER_MODEL", "claude-sonnet-5")

# The minimum confidence required before a classification is accepted without
# human review. Anything at or below this value gets queued for a reviewer.
DEFAULT_CONFIDENCE_THRESHOLD = 0.75


def parse_confidence_threshold(raw: str | None) -> float:
    """Return the threshold as a float in [0, 1].

    A missing value uses the default. An invalid one is logged as an error and
    also falls back to the default, so a bad setting never stops the app.
    """
    if raw is None or raw.strip() == "":
        return DEFAULT_CONFIDENCE_THRESHOLD
    try:
        value = float(raw)
        if not 0.0 <= value <= 1.0:
            raise ValueError(f"must be between 0 and 1, got {value}")
        return value
    except ValueError:
        logger.exception(
            "Invalid CONFIDENCE_THRESHOLD %r; using default %s",
            raw,
            DEFAULT_CONFIDENCE_THRESHOLD,
        )
        return DEFAULT_CONFIDENCE_THRESHOLD


CONFIDENCE_THRESHOLD = parse_confidence_threshold(os.environ.get("CONFIDENCE_THRESHOLD"))
