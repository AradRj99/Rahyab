import pytest

from konkur.web.radar import holland_profile


def test_profile_weights_3_2_1():
    profile = holland_profile("IRC")
    assert profile == pytest.approx({"R": 2 / 3, "I": 1.0, "A": 0.0, "S": 0.0, "E": 0.0, "C": 1 / 3})


def test_profile_has_all_six_letters_in_range():
    profile = holland_profile("SAE")
    assert set(profile) == set("RIASEC")
    assert all(0.0 <= value <= 1.0 for value in profile.values())


@pytest.mark.parametrize("bad", ["IR", "IRCA", "XYZ", "IIR", "irc", ""])
def test_invalid_code_raises(bad):
    with pytest.raises(ValueError):
        holland_profile(bad)
