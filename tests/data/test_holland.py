import pytest

from konkur.data.holland import derive_holland_code


def test_single_occupation_returns_its_code():
    assert derive_holland_code(["IRC"]) == "IRC"
    assert derive_holland_code(["SAE"]) == "SAE"


def test_identical_occupations_return_same_code():
    assert derive_holland_code(["IRC", "IRC"]) == "IRC"


def test_weighted_combination_breaks_ties_in_riasec_order():
    # IRC -> I3 R2 C1 ; RIE -> R3 I2 E1  =>  R5 I5 C1 E1.
    # R and I tie at 5: R comes first in "RIASEC". C and E tie at 1: E comes first.
    assert derive_holland_code(["IRC", "RIE"]) == "RIE"


def test_majority_wins():
    # IRC twice -> I6 R4 C2 ; ASE -> A3 S2 E1  =>  I6 R4 A3 C2 S2 E1  =>  top three: I R A
    assert derive_holland_code(["IRC", "IRC", "ASE"]) == "IRA"


def test_order_of_occupations_does_not_matter():
    assert derive_holland_code(["IRC", "RIE"]) == derive_holland_code(["RIE", "IRC"])


@pytest.mark.parametrize("bad", [[], ["IR"], ["IRCA"], ["XYZ"], ["IIR"], ["irc"], ["IRC", "BAD"]])
def test_invalid_inputs_raise(bad):
    with pytest.raises(ValueError):
        derive_holland_code(bad)
