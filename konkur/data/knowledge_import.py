"""Import data/major_knowledge.csv (built by konkur.data.onet_knowledge) into SQLite.

Same discipline as every other table: only "verified" rows are admitted unless --include-draft is
given, every problem is reported at once with its row number, and a failed import leaves the
database as it was. All rows of one major must have the same status, so a major is never half
verified. Run it AFTER the main import (python -m konkur.data import), because that import
replaces the majors table and so removes the knowledge rows that depended on it.

    python -m konkur.data.knowledge_import --db data/konkur.db --knowledge data/major_knowledge.csv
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

COLUMNS = ("major_id", "element_id", "element_name", "value", "occupations", "source", "source_url", "date",
           "status", "verified_by", "verified_date")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


@dataclass(frozen=True)
class KnowledgeRow:
    major_id: str
    element_id: str
    element_name: str
    value: float
    occupations: str
    source: str
    source_url: str
    date: str
    status: str
    verified_by: str
    verified_date: str


@dataclass(frozen=True)
class KnowledgeSummary:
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


def parse_knowledge_csv(path: Path) -> list[KnowledgeRow]:
    errors: list[str] = []
    rows: list[KnowledgeRow] = []
    seen: set[tuple[str, str]] = set()
    status_of_major: dict[str, str] = {}
    with open(path, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        missing = [name for name in COLUMNS if name not in (reader.fieldnames or [])]
        if missing:
            raise DataValidationError([f"row 1: missing columns: {', '.join(missing)}"])
        for number, row in enumerate(reader, start=2):
            clean = {key: (value or "").strip() for key, value in row.items() if key}

            def problem(message: str, number: int = number) -> None:
                errors.append(f"row {number}: {message}")

            for name in ("major_id", "element_id", "element_name", "occupations", "source", "source_url"):
                if not clean[name]:
                    problem(f"{name} is empty")
            key = (clean["major_id"], clean["element_id"])
            if key in seen:
                problem(f"duplicate row for {key[0]} / {key[1]}")
            seen.add(key)
            try:
                value = float(clean["value"])
            except ValueError:
                value = -1.0
            if not 0.0 <= value <= 1.0:
                problem(f"value must be a number between 0 and 1, got {clean['value']!r}")
                value = 0.0
            if not _valid_date(clean["date"]):
                problem(f"date is not a valid YYYY-MM-DD date: {clean['date']!r}")
            if clean["status"] not in ("draft", "verified"):
                problem(f"status must be draft or verified, got {clean['status']!r}")
            elif status_of_major.setdefault(clean["major_id"], clean["status"]) != clean["status"]:
                problem(f"major {clean['major_id']!r} has rows with different statuses (a major is verified as a whole)")
            if clean["status"] == "verified":
                if not clean["verified_by"]:
                    problem("status is verified but verified_by is empty")
                if not _valid_date(clean["verified_date"]):
                    problem("status is verified but verified_date is not a valid date")
            rows.append(KnowledgeRow(clean["major_id"], clean["element_id"], clean["element_name"], value,
                                     clean["occupations"], clean["source"], clean["source_url"], clean["date"],
                                     clean["status"], clean["verified_by"], clean["verified_date"]))
    if errors:
        raise DataValidationError(errors)
    return rows


def import_knowledge(conn: sqlite3.Connection, path: Path, include_draft: bool = False) -> KnowledgeSummary:
    """Replace the stored knowledge profiles with the verified rows of the CSV (all rows with include_draft)."""
    init_db(conn)
    rows = parse_knowledge_csv(Path(path))
    existing = {row[0] for row in conn.execute("SELECT id FROM majors")}
    wanted = [row for row in rows if include_draft or row.status == "verified"]
    kept = [row for row in wanted if row.major_id in existing]
    with conn:
        conn.execute("DELETE FROM knowledge_profiles")
        conn.executemany(
            "INSERT INTO knowledge_profiles(major_id, element_id, element_name, value, occupations, source, "
            "source_url, date, status, verified_by, verified_date) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [(r.major_id, r.element_id, r.element_name, r.value, r.occupations, r.source, r.source_url, r.date,
              r.status, r.verified_by or None, r.verified_date or None) for r in kept],
        )
    return KnowledgeSummary(imported=len(kept), skipped_draft=len(rows) - len(wanted),
                            skipped_unknown_major=len(wanted) - len(kept))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m konkur.data.knowledge_import")
    parser.add_argument("--db", required=True, type=Path)
    parser.add_argument("--knowledge", required=True, type=Path)
    parser.add_argument("--include-draft", action="store_true", help="development only: also import unverified rows")
    args = parser.parse_args(argv)
    conn = connect(args.db)
    try:
        summary = import_knowledge(conn, args.knowledge, include_draft=args.include_draft)
    except DataValidationError as error:
        print(f"Import failed with {len(error.errors)} problem(s); nothing was changed:", file=sys.stderr)
        for message in error.errors[:50]:
            print(f"  {message}", file=sys.stderr)
        if len(error.errors) > 50:
            print(f"  ... and {len(error.errors) - 50} more", file=sys.stderr)
        return 1
    finally:
        conn.close()
    print(f"Imported {summary.imported} knowledge rows "
          f"(skipped: {summary.skipped_draft} not verified, {summary.skipped_unknown_major} for majors not in the database).")
    if args.include_draft:
        print("WARNING: --include-draft is for development only; unverified data was imported.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
