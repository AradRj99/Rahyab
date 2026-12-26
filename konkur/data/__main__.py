"""Command line for the data layer.

Usage:
    python -m konkur.data import --majors data/majors.csv --metrics data/metrics.csv --db data/konkur.db
    python -m konkur.data report --majors data/majors.csv --metrics data/metrics.csv
"""
from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

from konkur.data.csv_import import DataValidationError, parse_majors_csv, parse_metrics_csv
from konkur.data.importer import import_data
from konkur.data.report import ALL_METRICS, build_report
from konkur.data.schema import connect
from konkur.data.validation import check_rows


def _print_section(title: str, lines: list[str]) -> None:
    print(f"\n{title} ({len(lines)}):")
    for line in lines:
        print(f"  - {line}")


def _run_import(args: argparse.Namespace, today: date) -> int:
    args.db.parent.mkdir(parents=True, exist_ok=True)
    conn = connect(args.db)
    try:
        summary = import_data(conn, args.majors, args.metrics, today, include_draft=args.include_draft)
    except DataValidationError as error:
        print(f"Import failed with {len(error.errors)} problem(s); the database was not changed:", file=sys.stderr)
        for message in error.errors:
            print(f"  {message}", file=sys.stderr)
        return 1
    finally:
        conn.close()

    print(f"Imported {summary.majors} majors and {summary.metrics} metrics.")
    print(
        f"Skipped (not verified): {summary.skipped_draft_majors} majors, "
        f"{summary.skipped_draft_metrics} metric rows."
    )
    for warning in summary.warnings:
        print(f"WARNING: {warning}")
    if args.include_draft:
        print("WARNING: --include-draft is for development only; unverified data was imported.")
    return 0


def _run_report(args: argparse.Namespace, today: date) -> int:
    try:
        majors = parse_majors_csv(args.majors)
        metrics = parse_metrics_csv(args.metrics, {major.id for major in majors})
    except DataValidationError as error:
        print(f"Cannot read the CSV files ({len(error.errors)} problem(s)):", file=sys.stderr)
        for message in error.errors:
            print(f"  {message}", file=sys.stderr)
        return 1

    coverage = build_report(majors, metrics, ALL_METRICS, today)
    print(
        f"Verified coverage: {coverage.verified_cells} of {coverage.total_cells} cells "
        f"({coverage.verified_share:.0%})"
    )
    print(f"Draft cells (entered but not verified): {coverage.draft_cells}")

    validation = check_rows(majors, metrics, today)
    if validation.errors:
        _print_section("Validation errors", validation.errors)
    if validation.warnings:
        _print_section("Validation warnings", validation.warnings)
    if coverage.stale:
        _print_section("Stale (verified but old)", coverage.stale)
    if coverage.low_confidence:
        _print_section("Low confidence", coverage.low_confidence)
    if coverage.missing:
        _print_section("Missing", coverage.missing)
    return 0


def main(argv: list[str] | None = None, today: date | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m konkur.data")
    subparsers = parser.add_subparsers(dest="command", required=True)

    import_parser = subparsers.add_parser("import", help="validate the CSV files and import them into SQLite")
    import_parser.add_argument("--majors", required=True, type=Path)
    import_parser.add_argument("--metrics", required=True, type=Path)
    import_parser.add_argument("--db", required=True, type=Path)
    import_parser.add_argument(
        "--include-draft", action="store_true", help="development only: also import unverified rows"
    )

    report_parser = subparsers.add_parser("report", help="show how much of the data is verified and what is missing")
    report_parser.add_argument("--majors", required=True, type=Path)
    report_parser.add_argument("--metrics", required=True, type=Path)

    args = parser.parse_args(argv)
    today = today or date.today()
    if args.command == "import":
        return _run_import(args, today)
    if args.command == "report":
        return _run_report(args, today)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
