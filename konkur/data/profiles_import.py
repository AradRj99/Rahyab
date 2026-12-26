"""Import data/major_profiles.csv (full interest profiles built by konkur.data.onet) into SQLite.

Same discipline as every other table: only rows with status "verified" are admitted unless
--include-draft is given, every problem is reported at once with its row number, and a failed
import leaves the database as it was. Run it AFTER the main import (python -m konkur.data import),
because that import replaces the majors table and so removes the profiles that depended on it.

    python -m konkur.data.profiles_import --db data/konkur.db --profiles data/major_profiles.csv
"""
from __future__ import annotations

import argparse
import csv
import re
import sqlite3
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from konkur.data.csv_import import DataValidationError
from konkur.data.schema import connect, init_db

LETTERS = "RIASEC"
COLUMNS = ("major_id", *LETTERS, "holland_code", "occupations", "source", "source_url", "date", "status", "verified_by", "verified_date")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


@dataclass(frozen=True)
class ProfileRow:
    major_id: str
    profile: dict[str, float]
    occupations: str
    source: str
    source_url: str
    date: str
    status: str
    verified_by: str
    verified_date: str


@dataclass(frozen=True)
class ProfilesSummary:
    imported: int
    skipped_draft: int
    skipped_unknown_major: int


def _valid_date(text: str) -> bool:
    if not _DATE.match(text):
        return False
    try:
        date.fromisoformat(text)
    except ValueError:
        return False
    return True


def parse_profiles_csv(path: Path) -> list[ProfileRow]:
    errors: list[str] = []
    rows: list[ProfileRow] = []
    seen: set[str] = set()
    with open(path, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        missing = [name for name in COLUMNS if name not in (reader.fieldnames or [])]
        if missing:
            raise DataValidationError([f"row 1: missing columns: {', '.join(missing)}"])
        for number, row in enumerate(reader, start=2):
            clean = {key: (value or "").strip() for key, value in row.items() if key}

            def problem(message: str, number: int = number) -> None:
                errors.append(f"row {number}: {message}")

            if not clean["major_id"]:
                problem("major_id is empty")
            elif clean["major_id"] in seen:
                problem(f"duplicate major_id {clean['major_id']!r}")
            seen.add(clean["major_id"])

            profile: dict[str, float] = {}
            for letter in LETTERS:
                try:
                    value = float(clean[letter])
                except ValueError:
                    value = -1.0
                if not 0.0 <= value <= 1.0:
                    problem(f"{letter} must be a number between 0 and 1, got {clean[letter]!r}")
                    value = 0.0
                profile[letter] = value

            if not clean["occupations"]:
                problem("occupations is empty (the profile must say which occupations it comes from)")
            if not clean["source"]:
                problem("source is empty (every number needs a source)")
            if not clean["source_url"]:
                problem("source_url is empty")
            if not _valid_date(clean["date"]):
                problem(f"date is not a valid YYYY-MM-DD date: {clean['date']!r}")
            if clean["status"] not in ("draft", "verified"):
                problem(f"status must be draft or verified, got {clean['status']!r}")
            if clean["status"] == "verified":
                if not clean["verified_by"]:
                    problem("status is verified but verified_by is empty")
                if not _valid_date(clean["verified_date"]):
                    problem("status is verified but verified_date is not a valid date")
            rows.append(
                ProfileRow(clean["major_id"], profile, clean["occupations"], clean["source"], clean["source_url"],
                           clean["date"], clean["status"], clean["verified_by"], clean["verified_date"])
            )
    if errors:
        raise DataValidationError(errors)
    return rows


def import_profiles(conn: sqlite3.Connection, path: Path, include_draft: bool = False) -> ProfilesSummary:
    """Replace the stored profiles with the verified rows of the CSV (all rows with include_draft)."""
    init_db(conn)
    rows = parse_profiles_csv(Path(path))
    existing = {row[0] for row in conn.execute("SELECT id FROM majors")}
    wanted = [row for row in rows if include_draft or row.status == "verified"]
    kept = [row for row in wanted if row.major_id in existing]
    with conn:
        conn.execute("DELETE FROM interest_profiles")
        conn.executemany(
            "INSERT INTO interest_profiles(major_id, r, i, a, s, e, c, occupations, source, source_url, date, "
            "status, verified_by, verified_date) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (row.major_id, *[row.profile[letter] for letter in LETTERS], row.occupations, row.source,
                 row.source_url, row.date, row.status, row.verified_by or None, row.verified_date or None)
                for row in kept
            ],
        )
    return ProfilesSummary(imported=len(kept), skipped_draft=len(rows) - len(wanted), skipped_unknown_major=len(wanted) - len(kept))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m konkur.data.profiles_import")
    parser.add_argument("--db", required=True, type=Path)
    parser.add_argument("--profiles", required=True, type=Path)
    parser.add_argument("--include-draft", action="store_true", help="development only: also import unverified rows")
    args = parser.parse_args(argv)
    conn = connect(args.db)
    try:
        summary = import_profiles(conn, args.profiles, include_draft=args.include_draft)
    except DataValidationError as error:
        print(f"Import failed with {len(error.errors)} problem(s); nothing was changed:", file=sys.stderr)
        for message in error.errors:
            print(f"  {message}", file=sys.stderr)
        return 1
    finally:
        conn.close()
    print(f"Imported {summary.imported} interest profiles "
          f"(skipped: {summary.skipped_draft} not verified, {summary.skipped_unknown_major} for majors not in the database).")
    if args.include_draft:
        print("WARNING: --include-draft is for development only; unverified data was imported.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
