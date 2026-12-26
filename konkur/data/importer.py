"""Import the majors and metrics CSV files into SQLite.

Only verified rows are admitted by default, so unverified data can never reach
the site. Everything is validated first; a failed import leaves the database
exactly as it was.
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from konkur.data.csv_import import DataValidationError, parse_majors_csv, parse_metrics_csv
from konkur.data.schema import init_db
from konkur.data.validation import check_rows


@dataclass(frozen=True)
class ImportSummary:
    majors: int
    metrics: int
    skipped_draft_majors: int
    skipped_draft_metrics: int
    warnings: list[str]


def _blank_to_none(text: str) -> str | None:
    return text if text.strip() else None


def import_data(
    conn: sqlite3.Connection,
    majors_path: Path,
    metrics_path: Path,
    today: date,
    include_draft: bool = False,
) -> ImportSummary:
    """Validate both CSV files, then replace the database content in one transaction.

    Raises DataValidationError (with all errors found) and changes nothing if the
    files are invalid. With include_draft=False (the default) only rows with
    status "verified" are imported; metrics of a major that is not imported are
    skipped too.
    """
    init_db(conn)

    majors = parse_majors_csv(Path(majors_path))
    metrics = parse_metrics_csv(Path(metrics_path), {major.id for major in majors})
    report = check_rows(majors, metrics, today)
    if report.errors:
        raise DataValidationError(report.errors)

    kept_majors = [m for m in majors if include_draft or m.status == "verified"]
    kept_ids = {m.id for m in kept_majors}
    kept_metrics = [
        row
        for row in metrics
        if row.major_id in kept_ids and (include_draft or row.status == "verified")
    ]

    with conn:  # one transaction: commit on success, roll back on any error
        conn.execute("DELETE FROM metrics")
        conn.execute("DELETE FROM majors")
        conn.executemany(
            "INSERT INTO majors(id, name_fa, holland_code, holland_source, cutoff_rank, "
            "cutoff_source, cutoff_date, status, verified_by, verified_date) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (
                    m.id,
                    m.name_fa,
                    m.holland_code,
                    _blank_to_none(m.holland_source),
                    m.cutoff_rank,
                    _blank_to_none(m.cutoff_source),
                    _blank_to_none(m.cutoff_date),
                    m.status,
                    _blank_to_none(m.verified_by),
                    _blank_to_none(m.verified_date),
                )
                for m in kept_majors
            ],
        )
        conn.executemany(
            "INSERT INTO metrics(major_id, market, metric, value, source_type, source, source_url, "
            "date, confidence, status, verified_by, verified_date) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (
                    r.major_id,
                    r.market,
                    r.metric,
                    r.value,
                    r.source_type,
                    r.source,
                    _blank_to_none(r.source_url),
                    r.date,
                    r.confidence,
                    r.status,
                    _blank_to_none(r.verified_by),
                    _blank_to_none(r.verified_date),
                )
                for r in kept_metrics
            ],
        )

    return ImportSummary(
        majors=len(kept_majors),
        metrics=len(kept_metrics),
        skipped_draft_majors=len(majors) - len(kept_majors),
        skipped_draft_metrics=len(metrics) - len(kept_metrics),
        warnings=report.warnings,
    )
