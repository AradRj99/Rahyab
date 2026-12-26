"""Related jobs and universities of a major, read from the (optional) occupations/admissions tables.

If a database was built before these tables existed, or they are empty, the answers are simply
empty lists: the site then says it has no verified data, it never invents any.
"""
from __future__ import annotations

import sqlite3
from datetime import date

from konkur.data.staleness import effective_confidence

REACHABLE_CAP = 6  # how many universities the student can enter are listed
UNREACHABLE_CAP = 2  # how many "just out of reach" universities are listed after them


def _has_table(conn: sqlite3.Connection, name: str) -> bool:
    row = conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (name,)).fetchone()
    return row is not None


def load_jobs(conn: sqlite3.Connection) -> dict[str, list[dict]]:
    """Related occupations per major id (in the order they were entered)."""
    if not _has_table(conn, "occupations"):
        return {}
    jobs: dict[str, list[dict]] = {}
    for row in conn.execute("SELECT * FROM occupations ORDER BY major_id, rowid"):
        jobs.setdefault(row["major_id"], []).append(
            {
                "title_fa": row["title_fa"],
                "title_en": row["title_en"],
                "soc_code": row["soc_code"],
                "source": row["source"],
                "source_url": row["source_url"],
            }
        )
    return jobs


def load_admissions(conn: sqlite3.Connection, today: date) -> dict[str, list[dict]]:
    """Universities per major id, most selective first (lowest cutoff rank first)."""
    if not _has_table(conn, "admissions"):
        return {}
    admissions: dict[str, list[dict]] = {}
    for row in conn.execute("SELECT * FROM admissions ORDER BY major_id, cutoff_rank, university_fa"):
        admissions.setdefault(row["major_id"], []).append(
            {
                "name_fa": row["university_fa"],
                "cutoff_rank": row["cutoff_rank"],
                "source": row["source"],
                "date": row["date"],
                "confidence": effective_confidence(row["confidence"], row["date"], today),
            }
        )
    return admissions


def shape_universities(rows: list[dict], rank: int) -> list[dict]:
    """Order the universities for a student with the given rank.

    A student can enter a university when rank <= its cutoff rank. First come the universities the
    student can enter, the most selective (best) one first; then the closest ones just out of reach.
    """
    reachable = [row for row in rows if rank <= row["cutoff_rank"]]
    unreachable = [row for row in rows if rank > row["cutoff_rank"]]
    reachable.sort(key=lambda row: row["cutoff_rank"])  # best you can get first
    unreachable.sort(key=lambda row: row["cutoff_rank"], reverse=True)  # closest to your rank first
    shaped = [{**row, "reachable": True} for row in reachable[:REACHABLE_CAP]]
    shaped += [{**row, "reachable": False} for row in unreachable[:UNREACHABLE_CAP]]
    return shaped
