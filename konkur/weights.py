"""Dynamic weights: resolving final weights from raw input, and live slider rebalancing."""
from __future__ import annotations

from math import sqrt

from konkur.normalize import normalize_weights

CORRELATED_GROUPS: list[frozenset[str]] = [
    frozenset({"unemployment", "demand", "job_security"}),
]


def resolve_weights(raw: dict[str, float], has_riasec: bool, has_subjects: bool = True) -> dict[str, float]:
    weights = dict(raw)
    if not has_riasec and "interest" in weights:
        weights["interest"] = 0.0
    if not has_subjects and "subject" in weights:
        weights["subject"] = 0.0
    for group in CORRELATED_GROUPS:
        active = [key for key in group if weights.get(key, 0) > 0]
        if len(active) >= 2:
            factor = 1 / sqrt(len(active))
            for key in active:
                weights[key] *= factor
    return normalize_weights(weights)


def rebalance(current: dict[str, float], key: str, new_value: float) -> dict[str, float]:
    if key not in current:
        raise ValueError(f"unknown weight key: {key!r}")
    if not 0 <= new_value <= 1:
        raise ValueError("new_value must be between 0 and 1")
    others = [other for other in current if other != key]
    if not others:
        return {key: 1.0}
    remaining = 1.0 - new_value
    others_total = sum(current[other] for other in others)
    result = {key: new_value}
    for other in others:
        if others_total > 0:
            result[other] = remaining * current[other] / others_total
        else:
            result[other] = remaining / len(others)
    return result
