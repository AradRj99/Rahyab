"""Staleness: old data gets a lower confidence."""
from __future__ import annotations

from datetime import date

from konkur.models import Confidence

STALE_AFTER_DAYS = 730  # two years

_LEVELS: tuple[Confidence, ...] = ("low", "medium", "high")


def effective_confidence(confidence: Confidence, date_iso: str, today: date) -> Confidence:
    """Return the confidence to use today for a data point recorded on date_iso.

    Older than STALE_AFTER_DAYS: one level lower ("low" stays "low").
    Older than twice that: always "low". Future-dated data is not penalised.
    """
    age_days = (today - date.fromisoformat(date_iso)).days
    if age_days > 2 * STALE_AFTER_DAYS:
        return "low"
    if age_days > STALE_AFTER_DAYS:
        return _LEVELS[max(_LEVELS.index(confidence) - 1, 0)]
    return confidence
