"""Semantic validation of parsed data (layer B).

Layer A (csv_import) checks that a file is well-formed. This layer checks that
the *content* is consistent and plausible: confidence must match the kind of
source, verified rows must name a verifier, values must be in sensible ranges,
dates must not be in the future, and suspicious outliers are flagged.

Errors must stop an import. Warnings are only reported.
"""
from __future__ import annotations

import statistics
from collections import defaultdict
from dataclasses import dataclass
from datetime import date

from konkur.data.csv_import import MajorRow, MetricRow

# Unit-free ranges. "income" has no upper bound (it only has to be positive).
VALUE_RANGES: dict[str, tuple[float, float]] = {
    "unemployment": (0, 100),
    "demand": (0, 100),
    "job_security": (0, 100),
    "difficulty": (0, 100),
    "migration": (0, 100),
    "duration": (2, 10),  # years
}

OUTLIER_MAD_FACTOR = 4
OUTLIER_MIN_VALUES = 8

_CONFIDENCE_ORDER = ("low", "medium", "high")
# The highest confidence each kind of source may carry.
_CONFIDENCE_CEILING = {"estimate": "low", "report": "medium", "official": "high"}


@dataclass(frozen=True)
class ValidationReport:
    errors: list[str]
    warnings: list[str]


def _parse_date(text: str) -> date | None:
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def _check_date(errors: list[str], label: str, field: str, text: str, today: date) -> None:
    parsed = _parse_date(text)
    if parsed is None:
        errors.append(f"{label}: {field} is not a valid date: {text!r}")
    elif parsed > today:
        errors.append(f"{label}: {field} {text} is in the future")


def check_rows(majors: list[MajorRow], metrics: list[MetricRow], today: date) -> ValidationReport:
    errors: list[str] = []
    warnings: list[str] = []

    for major in majors:
        label = f"major {major.id}"
        if major.status == "verified":
            if not major.verified_by.strip():
                errors.append(f"{label}: status is verified but verified_by is empty")
            if not major.verified_date.strip():
                errors.append(f"{label}: status is verified but verified_date is empty")
            if not major.holland_source.strip():
                errors.append(f"{label}: status is verified but holland_source is empty")
        if major.cutoff_date:
            _check_date(errors, label, "cutoff_date", major.cutoff_date, today)
        if major.verified_date:
            _check_date(errors, label, "verified_date", major.verified_date, today)

    for row in metrics:
        label = f"{row.major_id} / {row.market} / {row.metric}"

        if row.source_type in ("official", "report") and not row.source_url.strip():
            errors.append(f"{label}: source_url is required for source_type {row.source_type}")

        ceiling = _CONFIDENCE_CEILING.get(row.source_type)
        if ceiling and row.confidence in _CONFIDENCE_ORDER:
            if _CONFIDENCE_ORDER.index(row.confidence) > _CONFIDENCE_ORDER.index(ceiling):
                errors.append(
                    f"{label}: confidence {row.confidence} is above the ceiling "
                    f"({ceiling}) for source_type {row.source_type}"
                )

        if row.confidence == "high" and row.status != "verified":
            errors.append(f"{label}: high confidence requires status verified")

        if row.status == "verified":
            if not row.verified_by.strip():
                errors.append(f"{label}: status is verified but verified_by is empty")
            if not row.verified_date.strip():
                errors.append(f"{label}: status is verified but verified_date is empty")

        if row.metric in VALUE_RANGES:
            low, high = VALUE_RANGES[row.metric]
            if not low <= row.value <= high:
                errors.append(f"{label}: value {row.value} is outside the plausible range {low}..{high}")
        elif row.metric == "income" and row.value <= 0:
            errors.append(f"{label}: income must be greater than zero, got {row.value}")

        _check_date(errors, label, "date", row.date, today)
        if row.verified_date:
            _check_date(errors, label, "verified_date", row.verified_date, today)

    groups: dict[tuple[str, str], list[MetricRow]] = defaultdict(list)
    for row in metrics:
        groups[(row.market, row.metric)].append(row)
    for (_market, _metric), items in sorted(groups.items()):
        if len(items) < OUTLIER_MIN_VALUES:
            continue
        values = [item.value for item in items]
        median = statistics.median(values)
        mad = statistics.median(abs(value - median) for value in values)
        if mad == 0:
            continue
        for item in items:
            if abs(item.value - median) > OUTLIER_MAD_FACTOR * mad:
                warnings.append(
                    f"{item.major_id} / {item.market} / {item.metric}: value {item.value} is far "
                    f"from the typical value {median} (possible typo or wrong unit)"
                )

    return ValidationReport(errors=errors, warnings=warnings)
