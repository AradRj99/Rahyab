import pytest

from konkur.weights import rebalance, resolve_weights


def test_no_riasec_zeroes_interest():
    assert resolve_weights({"interest": 1, "income": 1}, has_riasec=False) == {
        "interest": 0.0,
        "income": 1.0,
    }


def test_single_correlated_metric_is_not_damped():
    result = resolve_weights({"unemployment": 1, "income": 1}, has_riasec=True)
    assert result == pytest.approx({"unemployment": 0.5, "income": 0.5})


def test_two_correlated_metrics_are_damped():
    result = resolve_weights({"unemployment": 1, "demand": 1, "income": 1}, has_riasec=True)
    assert result["income"] == pytest.approx(0.41421, abs=1e-4)
    assert result["unemployment"] == pytest.approx(0.29289, abs=1e-4)
    assert result["demand"] == pytest.approx(0.29289, abs=1e-4)


def test_rebalance_scales_others_proportionally():
    result = rebalance({"a": 0.5, "b": 0.25, "c": 0.25}, "a", 0.8)
    assert result == pytest.approx({"a": 0.8, "b": 0.1, "c": 0.1})


def test_rebalance_when_others_are_zero():
    result = rebalance({"a": 1.0, "b": 0.0, "c": 0.0}, "a", 0.4)
    assert result == pytest.approx({"a": 0.4, "b": 0.3, "c": 0.3})


@pytest.mark.parametrize("key,value", [("zzz", 0.5), ("a", 1.2), ("a", -0.1)])
def test_rebalance_rejects_bad_input(key, value):
    with pytest.raises(ValueError):
        rebalance({"a": 0.5, "b": 0.5}, key, value)
