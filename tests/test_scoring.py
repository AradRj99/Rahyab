import pytest

from konkur.models import Major, Metric, UserInput
from konkur.scoring import score_majors

LETTERS = "RIASEC"
ZERO = {letter: 0.0 for letter in LETTERS}


def metric(value, confidence="high"):
    return Metric(value=value, source="test", date="2026-01-01", confidence=confidence)


def make_major(major_id, holland="IRC", cutoff=1_000_000, iran=None, abroad=None):
    return Major(
        id=major_id,
        name_fa=major_id,
        holland_code=holland,
        cutoff_rank=cutoff,
        metrics={"iran": iran or {}, "abroad": abroad or {}},
    )


def make_user(weights, market="iran", rank=100, wants_challenge=True, riasec=None):
    return UserInput(
        weights=weights,
        riasec=riasec if riasec is not None else ZERO,
        rank=rank,
        market=market,
        wants_challenge=wants_challenge,
    )


def by_id(result):
    return {item.major_id: item for item in result.ranked}


def test_higher_income_wins_and_weights_are_normalized():
    majors = [
        make_major("a", iran={"income": metric(100)}),
        make_major("b", iran={"income": metric(200)}),
    ]
    result = score_majors(majors, make_user({"income": 5}))
    assert [item.major_id for item in result.ranked] == ["b", "a"]
    assert [item.position for item in result.ranked] == [1, 2]
    assert result.ranked[0].score == pytest.approx(1.0)
    assert result.ranked[1].score == pytest.approx(0.0)


def test_unemployment_direction_is_reversed():
    majors = [
        make_major("a", iran={"unemployment": metric(5)}),
        make_major("b", iran={"unemployment": metric(20)}),
    ]
    result = score_majors(majors, make_user({"unemployment": 1}))
    assert result.ranked[0].major_id == "a"


def test_difficulty_direction_follows_user_choice():
    majors = [
        make_major("easy", iran={"difficulty": metric(2)}),
        make_major("hard", iran={"difficulty": metric(8)}),
    ]
    wants = score_majors(majors, make_user({"difficulty": 1}, wants_challenge=True))
    avoids = score_majors(majors, make_user({"difficulty": 1}, wants_challenge=False))
    assert wants.ranked[0].major_id == "hard"
    assert avoids.ranked[0].major_id == "easy"


def test_low_confidence_reduces_contribution():
    majors = [
        make_major("a", iran={"income": metric(100, "high")}),
        make_major("b", iran={"income": metric(100, "low")}),
    ]
    items = by_id(score_majors(majors, make_user({"income": 1})))
    assert items["b"].score == pytest.approx(items["a"].score / 2)
    assert items["a"].confidence == "high"
    assert items["b"].confidence == "low"


def test_missing_metric_is_flagged():
    majors = [
        make_major("a", iran={"income": metric(100), "migration": metric(10)}),
        make_major("b", iran={"income": metric(100)}),
    ]
    items = by_id(score_majors(majors, make_user({"income": 0.5, "migration": 0.5})))
    assert items["b"].missing_metrics == ["migration"]
    assert items["b"].confidence == "low"
    assert items["b"].contributions["migration"] == 0
    assert items["a"].missing_metrics == []
    assert items["a"].confidence == "high"


def test_unreachable_major_ranked_below_reachable():
    majors = [
        make_major("a", cutoff=1_000, iran={"income": metric(200)}),
        make_major("b", cutoff=50_000, iran={"income": metric(100)}),
    ]
    result = score_majors(majors, make_user({"income": 1}, rank=5_000))
    items = by_id(result)
    assert items["a"].reachable is False
    assert items["b"].reachable is True
    assert items["b"].position == 1
    assert items["a"].position == 2


def test_market_separation():
    majors = [
        make_major("x", iran={"income": metric(100)}, abroad={"income": metric(300)}),
        make_major("y", iran={"income": metric(200)}, abroad={"income": metric(100)}),
    ]
    in_iran = score_majors(majors, make_user({"income": 1}, market="iran"))
    abroad = score_majors(majors, make_user({"income": 1}, market="abroad"))
    assert in_iran.ranked[0].major_id == "y"
    assert abroad.ranked[0].major_id == "x"


def test_close_call_flag_when_top_two_are_near():
    majors = [
        make_major("a", iran={"income": metric(0)}),
        make_major("b", iran={"income": metric(99)}),
        make_major("c", iran={"income": metric(100)}),
    ]
    assert score_majors(majors, make_user({"income": 1})).close_call is True


def test_no_close_call_when_gap_is_large():
    majors = [
        make_major("a", iran={"income": metric(0)}),
        make_major("b", iran={"income": metric(50)}),
        make_major("c", iran={"income": metric(100)}),
    ]
    assert score_majors(majors, make_user({"income": 1})).close_call is False


def test_ties_are_ordered_by_id():
    majors = [
        make_major("b", iran={"income": metric(100)}),
        make_major("a", iran={"income": metric(100)}),
    ]
    result = score_majors(majors, make_user({"income": 1}))
    assert [item.major_id for item in result.ranked] == ["a", "b"]


def test_empty_and_single_major_lists():
    user = make_user({"income": 1})
    empty = score_majors([], user)
    assert empty.ranked == []
    assert empty.close_call is False
    single = score_majors([make_major("a", iran={"income": metric(100)})], user)
    assert len(single.ranked) == 1
    assert single.close_call is False


def test_contributions_sum_to_score():
    majors = [
        make_major("a", iran={"income": metric(100, "medium"), "unemployment": metric(10)}),
        make_major("b", iran={"income": metric(300), "unemployment": metric(30, "low")}),
        make_major("c", iran={"income": metric(200), "unemployment": metric(20)}),
    ]
    result = score_majors(majors, make_user({"income": 0.6, "unemployment": 0.4}))
    for item in result.ranked:
        assert sum(item.contributions.values()) == pytest.approx(item.score)


def test_interest_weight_uses_riasec():
    majors = [
        make_major("a", holland="IRC"),
        make_major("b", holland="SEA"),
    ]
    riasec = {**ZERO, "I": 1.0}
    result = score_majors(majors, make_user({"interest": 1}, riasec=riasec))
    items = by_id(result)
    assert result.ranked[0].major_id == "a"
    assert items["a"].score == pytest.approx(1.0)
    assert items["a"].contributions["interest"] == pytest.approx(1.0)
    assert items["b"].score == pytest.approx(0.0)
    assert items["a"].confidence == "high"


def test_invalid_rank_raises():
    majors = [make_major("a", iran={"income": metric(100)})]
    with pytest.raises(ValueError):
        score_majors(majors, make_user({"income": 1}, rank=0))
