from datetime import date, timedelta

import pytest

from konkur.data.staleness import STALE_AFTER_DAYS, effective_confidence

TODAY = date(2026, 10, 18)


def days_ago(days):
    return (TODAY - timedelta(days=days)).isoformat()


def test_threshold_constant():
    assert STALE_AFTER_DAYS == 730


@pytest.mark.parametrize("confidence", ["high", "medium", "low"])
def test_fresh_data_keeps_confidence(confidence):
    assert effective_confidence(confidence, days_ago(10), TODAY) == confidence
    assert effective_confidence(confidence, TODAY.isoformat(), TODAY) == confidence


def test_stale_boundary():
    assert effective_confidence("high", days_ago(730), TODAY) == "high"
    assert effective_confidence("high", days_ago(731), TODAY) == "medium"


@pytest.mark.parametrize(
    "confidence,expected",
    [("high", "medium"), ("medium", "low"), ("low", "low")],
)
def test_stale_drops_one_level_and_low_stays_low(confidence, expected):
    assert effective_confidence(confidence, days_ago(800), TODAY) == expected


def test_very_old_data_is_low():
    assert effective_confidence("high", days_ago(1460), TODAY) == "medium"
    assert effective_confidence("high", days_ago(1461), TODAY) == "low"
    assert effective_confidence("medium", days_ago(5000), TODAY) == "low"


def test_future_dated_data_is_not_penalised():
    assert effective_confidence("high", (TODAY + timedelta(days=30)).isoformat(), TODAY) == "high"
