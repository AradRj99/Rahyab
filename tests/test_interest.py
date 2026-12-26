import pytest

from konkur.interest import riasec_similarity

FULL = {"R": 1, "I": 1, "A": 1, "S": 1, "E": 1, "C": 1}
ZERO = {letter: 0 for letter in FULL}


def test_perfect_match_is_one():
    assert riasec_similarity(FULL, "IRC") == 1.0


def test_zero_profile_is_zero():
    assert riasec_similarity(ZERO, "IRC") == 0.0


def test_first_letter_counts_more_than_last():
    only_i = {**ZERO, "I": 1}
    only_c = {**ZERO, "C": 1}
    assert riasec_similarity(only_i, "IRC") == 0.5
    assert riasec_similarity(only_c, "IRC") == pytest.approx(1 / 6)


def test_out_of_range_value_raises():
    with pytest.raises(ValueError):
        riasec_similarity({**ZERO, "I": 1.5}, "IRC")


def test_unknown_letter_in_holland_code_raises():
    with pytest.raises(ValueError):
        riasec_similarity(FULL, "XRC")
