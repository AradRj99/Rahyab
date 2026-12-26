"""Matching on the full interest profile (real O*NET-derived values for EE and CS)."""
import pytest

from konkur.interest import profile_similarity
from konkur.models import Major, Metric, UserInput
from konkur.scoring import score_majors

# O*NET 30.2 profiles (mean over mapped occupations, rescaled 1-7 -> 0-1), see data/major_profiles.csv
EE = {"R": 0.83, "I": 0.77, "A": 0.17, "S": 0.12, "E": 0.17, "C": 0.64}
CS = {"R": 0.35, "I": 0.90, "A": 0.24, "S": 0.14, "E": 0.20, "C": 0.76}
ARCH = {"R": 0.59, "I": 0.61, "A": 0.49, "S": 0.29, "E": 0.49, "C": 0.51}
FLAT = {letter: 0.5 for letter in "RIASEC"}
HANDS_ON = {"R": 0.9, "I": 0.6, "A": 0.2, "S": 0.2, "E": 0.3, "C": 0.4}
ABSTRACT = {"R": 0.2, "I": 0.9, "A": 0.3, "S": 0.2, "E": 0.3, "C": 0.7}
ARTISTIC_SOCIAL = {"R": 0.1, "I": 0.3, "A": 0.9, "S": 0.8, "E": 0.5, "C": 0.2}


def test_flat_user_matches_every_major_equally_at_one_half():
    for major in (EE, CS, ARCH):
        assert profile_similarity(FLAT, major) == 0.5


def test_same_shape_scores_high_and_opposite_shape_low():
    assert profile_similarity(EE, EE) == pytest.approx(1.0)
    opposite = {letter: 1 - value for letter, value in EE.items()}
    assert profile_similarity(EE, opposite) == pytest.approx(0.0)


def test_a_hands_on_student_fits_ee_better_than_cs():
    assert profile_similarity(HANDS_ON, EE) > profile_similarity(HANDS_ON, CS)


def test_an_abstract_student_fits_cs_better_than_ee():
    assert profile_similarity(ABSTRACT, CS) > profile_similarity(ABSTRACT, EE)


def test_the_gap_between_ee_and_cs_is_large_enough_to_matter():
    gap = profile_similarity(HANDS_ON, EE) - profile_similarity(HANDS_ON, CS)
    assert gap > 0.2


def test_no_major_of_the_math_engineering_track_fits_an_artistic_social_student_well():
    # A real finding of the O*NET data: architecture is NOT strongly artistic or social in interest terms
    # (its profile is flat), so an artistic-social student fits all of these majors poorly.
    # The product should say so instead of pretending one of them is a good fit.
    for major_profile in (EE, CS, ARCH):
        assert profile_similarity(ARTISTIC_SOCIAL, major_profile) < 0.5


def test_a_weak_preference_moves_the_score_less_than_a_strong_one():
    weak = {letter: 0.5 + 0.3 * (value - 0.5) for letter, value in HANDS_ON.items()}  # same shape, smaller spread
    assert abs(profile_similarity(weak, EE) - 0.5) < abs(profile_similarity(HANDS_ON, EE) - 0.5)


def test_scores_stay_in_range():
    for user in (HANDS_ON, ABSTRACT, ARTISTIC_SOCIAL, FLAT):
        for major in (EE, CS, ARCH):
            assert 0.0 <= profile_similarity(user, major) <= 1.0


@pytest.mark.parametrize("bad_user", [{"R": 1.0}, {**FLAT, "I": 1.5}])
def test_invalid_profiles_raise(bad_user):
    with pytest.raises(ValueError):
        profile_similarity(bad_user, EE)


def major(major_id, profile, code="IRC"):
    return Major(id=major_id, name_fa=major_id, holland_code=code, cutoff_rank=1_000_000,
                 metrics={"iran": {"income": Metric(10.0, "s", "2026-01-01", "high")}, "abroad": {}}, profile=profile)


def user(riasec, weights=None):
    return UserInput(weights=weights or {"interest": 1}, riasec=riasec, rank=100, market="iran", wants_challenge=True)


def test_scoring_ranks_ee_above_cs_for_a_hands_on_student_even_with_identical_codes():
    result = score_majors([major("cs", CS), major("ee", EE)], user(HANDS_ON))
    assert result.ranked[0].major_id == "ee"


def test_scoring_ranks_cs_above_ee_for_an_abstract_student():
    result = score_majors([major("cs", CS), major("ee", EE)], user(ABSTRACT))
    assert result.ranked[0].major_id == "cs"


def test_scoring_with_a_flat_profile_gives_everyone_the_same_interest_part():
    result = score_majors([major("cs", CS), major("ee", EE)], user(FLAT))
    assert {item.contributions["interest"] for item in result.ranked} == {0.5}


def test_scoring_keeps_the_strength_of_the_preference():
    weak = {letter: 0.5 + 0.2 * (value - 0.5) for letter, value in HANDS_ON.items()}
    strong_gap = score_majors([major("cs", CS), major("ee", EE)], user(HANDS_ON))
    weak_gap = score_majors([major("cs", CS), major("ee", EE)], user(weak))
    spread = lambda r: r.ranked[0].score - r.ranked[1].score
    assert spread(weak_gap) < spread(strong_gap)


def test_majors_without_a_profile_still_use_their_holland_code():
    result = score_majors([major("a", None, "IRC"), major("b", None, "SEA")], user({**FLAT, "I": 1.0, "R": 0.0}))
    assert result.ranked[0].major_id == "a"
