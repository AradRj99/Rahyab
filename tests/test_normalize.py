import pytest

from konkur.normalize import normalize_metric, normalize_weights


def test_normalize_metric_higher_is_better():
    assert normalize_metric({"a": 10, "b": 20, "c": 30}, True) == {"a": 0.0, "b": 0.5, "c": 1.0}


def test_normalize_metric_reversed_when_lower_is_better():
    assert normalize_metric({"a": 10, "b": 30}, False) == {"a": 1.0, "b": 0.0}


def test_normalize_metric_all_equal_gives_half():
    assert normalize_metric({"a": 5, "b": 5}, True) == {"a": 0.5, "b": 0.5}


def test_normalize_metric_single_value_gives_half():
    assert normalize_metric({"a": 5}, True) == {"a": 0.5}


def test_normalize_weights_sum_to_one():
    assert normalize_weights({"income": 1, "migration": 3}) == {"income": 0.25, "migration": 0.75}


@pytest.mark.parametrize("bad", [{"a": 0, "b": 0}, {"a": -1, "b": 2}])
def test_normalize_weights_rejects_invalid(bad):
    with pytest.raises(ValueError):
        normalize_weights(bad)
