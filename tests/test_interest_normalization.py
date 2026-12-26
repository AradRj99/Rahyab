"""Interest is normalized across majors like every other criterion (so it can compete with them)."""
import pytest

from konkur.models import Major, Metric, UserInput
from konkur.scoring import score_majors

ZERO = {letter: 0.0 for letter in "RIASEC"}
FLAT = {letter: 0.5 for letter in "RIASEC"}


def major(major_id, holland, income=None, cutoff=1_000_000):
    metrics = {"iran": {}, "abroad": {}}
    if income is not None:
        metrics["iran"]["income"] = Metric(value=income, source="s", date="2026-01-01", confidence="high")
    return Major(id=major_id, name_fa=major_id, holland_code=holland, cutoff_rank=cutoff, metrics=metrics)


def user(weights, riasec):
    return UserInput(weights=weights, riasec=riasec, rank=100, market="iran", wants_challenge=True)


def scores(result):
    return {item.major_id: item.score for item in result.ranked}


def test_interest_uses_the_full_zero_to_one_range():
    majors = [major("a", "IRC"), major("b", "SEA")]
    result = score_majors(majors, user({"interest": 1}, {**ZERO, "I": 1.0}))
    assert scores(result) == pytest.approx({"a": 1.0, "b": 0.0})


def test_flat_profile_changes_nothing():
    majors = [major("a", "IRC", income=10), major("b", "SEA", income=20)]
    result = score_majors(majors, user({"interest": 0.5, "income": 0.5}, FLAT))
    assert [item.major_id for item in result.ranked] == ["b", "a"]  # decided by income alone
    interest_parts = {item.contributions["interest"] for item in result.ranked}
    assert len(interest_parts) == 1  # the same for everyone


def test_identical_holland_codes_do_not_favour_anyone():
    majors = [major("a", "IRC", income=10), major("b", "IRC", income=20)]
    result = score_majors(majors, user({"interest": 0.5, "income": 0.5}, {**ZERO, "A": 1.0}))
    assert result.ranked[0].contributions["interest"] == pytest.approx(result.ranked[1].contributions["interest"])
    assert result.ranked[0].major_id == "b"


def test_single_major_gets_a_neutral_interest_part():
    result = score_majors([major("a", "IRC")], user({"interest": 1}, {**ZERO, "I": 1.0}))
    assert result.ranked[0].score == pytest.approx(0.5)


def test_interest_can_beat_money_when_it_has_enough_weight():
    art = major("art", "AIR", income=10)
    lucrative = major("pay", "IRC", income=100)
    art_lover = {**ZERO, "A": 1.0, "I": 0.5}
    heavy_interest = score_majors([art, lucrative], user({"interest": 0.7, "income": 0.3}, art_lover))
    heavy_money = score_majors([art, lucrative], user({"interest": 0.1, "income": 0.9}, art_lover))
    assert heavy_interest.ranked[0].major_id == "art"
    assert heavy_money.ranked[0].major_id == "pay"
