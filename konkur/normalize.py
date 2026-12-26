"""Normalization of metric values and user weights."""
from __future__ import annotations


def normalize_metric(values: dict[str, float], higher_is_better: bool) -> dict[str, float]:
    """Min-max scale values to 0..1; reverse the direction when lower is better.

    If all values are equal (or there is only one), every value becomes 0.5.
    """
    if not values:
        return {}
    lo = min(values.values())
    hi = max(values.values())
    if hi == lo:
        return {key: 0.5 for key in values}
    span = hi - lo
    result: dict[str, float] = {}
    for key, value in values.items():
        scaled = (value - lo) / span
        result[key] = scaled if higher_is_better else 1.0 - scaled
    return result


def normalize_weights(weights: dict[str, float]) -> dict[str, float]:
    """Scale weights so they sum to 1. Raise ValueError for negative or all-zero weights."""
    if any(weight < 0 for weight in weights.values()):
        raise ValueError("weights must not be negative")
    total = sum(weights.values())
    if total <= 0:
        raise ValueError("weights must have a positive sum")
    return {key: weight / total for key, weight in weights.items()}
