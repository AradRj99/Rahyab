"""Matching on subject affinity (O*NET knowledge) and the optional 'subject' weight."""
import pytest

from konkur.interest import shape_similarity
from konkur.models import Major, Metric, UserInput
from konkur.scoring import score_majors
from konkur.weights import resolve_weights

KEYS = ["math", "physics", "chemistry", "computers"]
# O*NET 31.0 knowledge importance (0..1), roughly CS / EE / ChemE on these four areas
CS = {"math": 0.70, "physics": 0.17, "chemistry": 0.09, "computers": 0.87}
EE = {"math": 0.74, "physics": 0.60, "chemistry": 0.32, "computers": 0.91}
CHEM = {"math": 0.77, "physics": 0.69, "chemistry": 0.84, "computers": 0.20}
LIKES_CODE = {"math": 0.8, "physics": 0.1, "chemistry": 0.0, "computers": 1.0}
LIKES_LAB = {"math": 0.5, "physics": 0.6, "chemistry": 1.0, "computers": 0.1}
FLAT = {key: 0.5 for key in KEYS}


def test_flat_ratings_fit_everything_equally_at_one_half():
    for major in (CS, EE, CHEM):
        assert shape_similarity(FLAT, major, KEYS) == 0.5


def test_a_student_who_likes_programming_fits_cs_more_than_chemical_engineering():
    assert shape_similarity(LIKES_CODE, CS, KEYS) > shape_similarity(LIKES_CODE, CHEM, KEYS) + 0.3


def test_a_student_who_likes_chemistry_fits_chemical_engineering_more_than_cs():
    assert shape_similarity(LIKES_LAB, CHEM, KEYS) > shape_similarity(LIKES_LAB, CS, KEYS) + 0.3


def test_rating_everything_high_is_the_same_as_rating_everything_low():
    high = {key: 1.0 for key in KEYS}
    low = {key: 0.0 for key in KEYS}
    assert shape_similarity(high, CS, KEYS) == shape_similarity(low, CS, KEYS) == 0.5


def test_scores_stay_in_range():
    for user in (LIKES_CODE, LIKES_LAB, FLAT):
        for major in (CS, EE, CHEM):
            assert 0.0 <= shape_similarity(user, major, KEYS) <= 1.0


@pytest.mark.parametrize("bad_user", [{"math": 1.0}, {**FLAT, "math": 1.5}])
def test_invalid_input_raises(bad_user):
    with pytest.raises(ValueError):
        shape_similarity(bad_user, CS, KEYS)


def major(major_id, knowledge):
    return Major(id=major_id, name_fa=major_id, holland_code="IRC", cutoff_rank=1_000_000,
                 metrics={"iran": {"income": Metric(10.0, "s", "2026-01-01", "high")}, "abroad": {}}, knowledge=knowledge)


def user(subjects, weights=None):
    return UserInput(weights=weights or {"subject": 1}, riasec={l: 0.5 for l in "RIASEC"}, rank=100,
                     market="iran", wants_challenge=True, subjects=subjects)


def test_scoring_ranks_cs_first_for_the_programming_student():
    result = score_majors([major("chem", CHEM), major("cs", CS), major("ee", EE)], user(LIKES_CODE))
    assert result.ranked[0].major_id == "cs"


def test_scoring_ranks_chemical_engineering_first_for_the_chemistry_student():
    result = score_majors([major("chem", CHEM), major("cs", CS), major("ee", EE)], user(LIKES_LAB))
    assert result.ranked[0].major_id == "chem"


def test_a_flat_subject_profile_gives_everyone_the_same_subject_part():
    result = score_majors([major("cs", CS), major("chem", CHEM)], user(FLAT))
    assert {item.contributions["subject"] for item in result.ranked} == {0.5}


def test_a_major_without_knowledge_data_is_flagged_not_guessed():
    result = score_majors([major("cs", CS), major("x", None)], user(LIKES_CODE))
    by_id = {item.major_id: item for item in result.ranked}
    assert by_id["x"].contributions["subject"] == 0.0
    assert by_id["x"].missing_metrics == ["subject"]
    assert by_id["x"].confidence == "low"
    assert by_id["cs"].missing_metrics == []


def test_missing_user_ratings_flag_every_major():
    result = score_majors([major("cs", CS)], user(None))
    assert result.ranked[0].missing_metrics == ["subject"]


def test_a_major_missing_one_of_the_rated_areas_is_flagged():
    partial = {"math": 0.7, "physics": 0.2}  # no chemistry / computers
    result = score_majors([major("p", partial)], user(LIKES_CODE))
    assert result.ranked[0].missing_metrics == ["subject"]


def test_subject_weight_is_zeroed_when_the_student_did_not_rate_subjects():
    weights = resolve_weights({"subject": 1, "income": 1}, has_riasec=True, has_subjects=False)
    assert weights == {"subject": 0.0, "income": 1.0}


def test_subject_weight_is_kept_when_rated_and_by_default():
    assert resolve_weights({"subject": 1, "income": 1}, has_riasec=True, has_subjects=True) == {"subject": 0.5, "income": 0.5}
    assert resolve_weights({"subject": 1, "income": 1}, has_riasec=True)["subject"] == 0.5
