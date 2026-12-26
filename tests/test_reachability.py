import pytest

from konkur.reachability import is_reachable


def test_better_rank_is_reachable():
    assert is_reachable(500, 1000) is True


def test_equal_rank_is_reachable():
    assert is_reachable(1000, 1000) is True


def test_worse_rank_is_not_reachable():
    assert is_reachable(1500, 1000) is False


@pytest.mark.parametrize("bad", [0, -5, None, 12.5, True])
def test_invalid_rank_raises(bad):
    with pytest.raises(ValueError):
        is_reachable(bad, 1000)
