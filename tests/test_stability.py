import pytest

from konkur.models import Major, Metric, StabilityReport, UserInput
from konkur.stability import rank_stability

ZERO = {letter: 0.0 for letter in "RIASEC"}


def metric(value):
    return Metric(value=value, source="test", date="2026-01-01", confidence="high")


def make_major(major_id, iran):
    return Major(
        id=major_id,
        name_fa=major_id,
        holland_code="IRC",
        cutoff_rank=1_000_000,
        metrics={"iran": iran, "abroad": {}},
    )


def make_user(weights):
    return UserInput(weights=weights, riasec=ZERO, rank=100, market="iran", wants_challenge=True)


def test_dominant_major_is_stable():
    majors = [
        make_major("a", {"income": metric(200), "migration": metric(20)}),
        make_major("b", {"income": metric(100), "migration": metric(10)}),
    ]
    report = rank_stability(majors, make_user({"income": 0.5, "migration": 0.5}))
    assert report.fragile is False
    assert report.top_share == 1.0


def test_close_trade_off_is_fragile():
    majors = [
        make_major("a", {"income": metric(200), "migration": metric(0)}),
        make_major("b", {"income": metric(0), "migration": metric(100)}),
    ]
    report = rank_stability(majors, make_user({"income": 0.5, "migration": 0.5}))
    assert report.fragile is True
    assert report.top_share == pytest.approx(0.5)


def test_empty_majors_is_not_fragile():
    report = rank_stability([], make_user({"income": 1}))
    assert report == StabilityReport(top_share=1.0, fragile=False)
