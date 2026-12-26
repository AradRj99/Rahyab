import dataclasses

import pytest

from konkur.models import CONFIDENCE_FACTOR, HIGHER_IS_BETTER, Metric


def test_metric_is_immutable():
    m = Metric(value=1.0, source="x", date="2026-01-01", confidence="high")
    with pytest.raises(dataclasses.FrozenInstanceError):
        m.value = 2.0


def test_confidence_factors_and_directions():
    assert CONFIDENCE_FACTOR == {"high": 1.0, "medium": 0.8, "low": 0.5}
    assert HIGHER_IS_BETTER["unemployment"] is False
    assert "difficulty" not in HIGHER_IS_BETTER
    assert HIGHER_IS_BETTER["income"] is True
