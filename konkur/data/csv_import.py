"""Read majors.csv and metrics.csv and validate their format (layer A).

Every problem found in a file is collected and reported together, each with the
row number (row 1 is the header), so the CSV can be fixed in one pass.
"""
from __future__ import annotations

import csv
import math
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

HOLLAND_LETTERS = "RIASEC"
KNOWN_METRICS = frozenset(
    {"income", "unemployment", "demand", "job_security", "difficulty", "duration", "migration"}
)
MARKETS = frozenset({"iran", "abroad"})
SOURCE_TYPES = frozenset({"official", "report", "estimate"})
CONFIDENCES = frozenset({"high", "medium", "low"})
STATUSES = frozenset({"draft", "verified"})

MAJOR_COLUMNS = (
    "id",
    "name_fa",
    "holland_code",
    "holland_source",
    "cutoff_rank",
    "cutoff_source",
    "cutoff_date",
    "status",
    "verified_by",
    "verified_date",
)
METRIC_COLUMNS = (
    "major_id",
    "market",
    "metric",
    "value",
    "source_type",
    "source",
    "source_url",
    "date",
    "confidence",
    "status",
    "verified_by",
    "verified_date",
)

_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class DataValidationError(Exception):
    """Raised with every problem found, not just the first."""

    def __init__(self, errors: list[str]):
        super().__init__("\n".join(errors))
        self.errors = list(errors)


@dataclass(frozen=True)
class MajorRow:
    id: str
    name_fa: str
    holland_code: str
    holland_source: str
    cutoff_rank: int | None
    cutoff_source: str
    cutoff_date: str
    status: str
    verified_by: str
    verified_date: str


@dataclass(frozen=True)
class MetricRow:
    major_id: str
    market: str
    metric: str
    value: float
    source_type: str
    source: str
    source_url: str
    date: str
    confidence: str
    status: str
    verified_by: str
    verified_date: str


def _is_valid_date(text: str) -> bool:
    if not _DATE_PATTERN.match(text):
        return False
    try:
        date.fromisoformat(text)
    except ValueError:
        return False
    return True


def _read_rows(path: Path, columns: tuple[str, ...]):
    """Yield (row_number, stripped dict). Raises DataValidationError for missing columns."""
    with open(path, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        header = reader.fieldnames or []
        missing = [column for column in columns if column not in header]
        if missing:
            raise DataValidationError([f"row 1: missing columns: {', '.join(missing)}"])
        for row_number, row in enumerate(reader, start=2):
            yield row_number, {key: (value or "").strip() for key, value in row.items() if key}


def parse_majors_csv(path: Path) -> list[MajorRow]:
    errors: list[str] = []
    rows: list[MajorRow] = []
    seen_ids: set[str] = set()

    for number, row in _read_rows(Path(path), MAJOR_COLUMNS):
        def problem(message: str, number: int = number) -> None:
            errors.append(f"row {number}: {message}")

        major_id = row["id"]
        if not major_id:
            problem("id is empty")
        elif major_id in seen_ids:
            problem(f"duplicate id {major_id!r}")
        seen_ids.add(major_id)

        if not row["name_fa"]:
            problem("name_fa is empty")

        code = row["holland_code"]
        if len(code) != 3 or any(letter not in HOLLAND_LETTERS for letter in code) or len(set(code)) != 3:
            problem(f"holland_code must be 3 different letters from {HOLLAND_LETTERS}, got {code!r}")

        cutoff_rank: int | None = None
        if row["cutoff_rank"]:
            if re.fullmatch(r"\d+", row["cutoff_rank"]) and int(row["cutoff_rank"]) > 0:
                cutoff_rank = int(row["cutoff_rank"])
                if not row["cutoff_source"]:
                    problem("cutoff_rank is set but cutoff_source is empty")
                if not _is_valid_date(row["cutoff_date"]):
                    problem(f"cutoff_rank is set but cutoff_date is not a valid YYYY-MM-DD date: {row['cutoff_date']!r}")
            else:
                problem(f"cutoff_rank must be a positive integer, got {row['cutoff_rank']!r}")
        elif row["cutoff_date"] and not _is_valid_date(row["cutoff_date"]):
            problem(f"cutoff_date is not a valid YYYY-MM-DD date: {row['cutoff_date']!r}")

        if row["status"] not in STATUSES:
            problem(f"status must be one of {sorted(STATUSES)}, got {row['status']!r}")
        if row["verified_date"] and not _is_valid_date(row["verified_date"]):
            problem(f"verified_date is not a valid YYYY-MM-DD date: {row['verified_date']!r}")

        rows.append(
            MajorRow(
                id=major_id,
                name_fa=row["name_fa"],
                holland_code=code,
                holland_source=row["holland_source"],
                cutoff_rank=cutoff_rank,
                cutoff_source=row["cutoff_source"],
                cutoff_date=row["cutoff_date"],
                status=row["status"],
                verified_by=row["verified_by"],
                verified_date=row["verified_date"],
            )
        )

    if errors:
        raise DataValidationError(errors)
    return rows


def parse_metrics_csv(path: Path, known_major_ids: set[str]) -> list[MetricRow]:
    errors: list[str] = []
    rows: list[MetricRow] = []
    seen_keys: set[tuple[str, str, str]] = set()

    for number, row in _read_rows(Path(path), METRIC_COLUMNS):
        def problem(message: str, number: int = number) -> None:
            errors.append(f"row {number}: {message}")

        if row["major_id"] not in known_major_ids:
            problem(f"unknown major_id {row['major_id']!r}")
        if row["market"] not in MARKETS:
            problem(f"market must be one of {sorted(MARKETS)}, got {row['market']!r}")
        if row["metric"] not in KNOWN_METRICS:
            problem(f"unknown metric {row['metric']!r}")
        if row["source_type"] not in SOURCE_TYPES:
            problem(f"source_type must be one of {sorted(SOURCE_TYPES)}, got {row['source_type']!r}")
        if row["confidence"] not in CONFIDENCES:
            problem(f"confidence must be one of {sorted(CONFIDENCES)}, got {row['confidence']!r}")
        if row["status"] not in STATUSES:
            problem(f"status must be one of {sorted(STATUSES)}, got {row['status']!r}")

        value = math.nan
        try:
            value = float(row["value"])
        except ValueError:
            pass
        if not math.isfinite(value):
            problem(f"value must be a finite number, got {row['value']!r}")
            value = 0.0

        if not row["source"]:
            problem("source is empty (every number needs a source)")
        if not _is_valid_date(row["date"]):
            problem(f"date is not a valid YYYY-MM-DD date: {row['date']!r}")
        if row["verified_date"] and not _is_valid_date(row["verified_date"]):
            problem(f"verified_date is not a valid YYYY-MM-DD date: {row['verified_date']!r}")

        key = (row["major_id"], row["market"], row["metric"])
        if key in seen_keys:
            problem(f"duplicate row for {key[0]} / {key[1]} / {key[2]}")
        seen_keys.add(key)

        rows.append(
            MetricRow(
                major_id=row["major_id"],
                market=row["market"],
                metric=row["metric"],
                value=value,
                source_type=row["source_type"],
                source=row["source"],
                source_url=row["source_url"],
                date=row["date"],
                confidence=row["confidence"],
                status=row["status"],
                verified_by=row["verified_by"],
                verified_date=row["verified_date"],
            )
        )

    if errors:
        raise DataValidationError(errors)
    return rows
