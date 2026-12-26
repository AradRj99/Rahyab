"""Read majors from SQLite and build the Major objects the scoring core uses."""
from __future__ import annotations

import sqlite3
from datetime import date

from konkur.data.staleness import effective_confidence
from konkur.models import Major, Market, Metric

_MARKETS: tuple[Market, ...] = ("iran", "abroad")


def _load_profiles(conn: sqlite3.Connection) -> dict[str, dict[str, float]]:
    """Full interest profiles per major id; empty if the table does not exist (older databases)."""
    exists = conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'interest_profiles'").fetchone()
    if not exists:
        return {}
    return {
        row["major_id"]: {"R": row["r"], "I": row["i"], "A": row["a"], "S": row["s"], "E": row["e"], "C": row["c"]}
        for row in conn.execute("SELECT * FROM interest_profiles")
    }


def _load_knowledge(conn: sqlite3.Connection) -> dict[str, dict[str, float]]:
    """Knowledge profile (element id -> 0..1) per major id; empty if the table does not exist."""
    exists = conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'knowledge_profiles'").fetchone()
    if not exists:
        return {}
    knowledge: dict[str, dict[str, float]] = {}
    for row in conn.execute("SELECT major_id, element_id, value FROM knowledge_profiles"):
        knowledge.setdefault(row["major_id"], {})[row["element_id"]] = row["value"]
    return knowledge


def load_majors(conn: sqlite3.Connection, today: date) -> list[Major]:
    """Load all majors (ordered by id) with their metrics, split by market.

    Each metric's confidence is lowered if its data is stale as of `today`.
    Raises ValueError, naming the majors, if any major has no cutoff_rank: such a
    major must never be silently treated as reachable.
    """
    major_rows = conn.execute("SELECT * FROM majors ORDER BY id").fetchall()

    missing_cutoff = [row["id"] for row in major_rows if row["cutoff_rank"] is None]
    if missing_cutoff:
        raise ValueError("majors without cutoff_rank: " + ", ".join(missing_cutoff))

    metrics_by_major: dict[str, dict[Market, dict[str, Metric]]] = {}
    for row in conn.execute("SELECT * FROM metrics ORDER BY major_id, market, metric"):
        by_market = metrics_by_major.setdefault(row["major_id"], {market: {} for market in _MARKETS})
        by_market[row["market"]][row["metric"]] = Metric(
            value=float(row["value"]),
            source=row["source"],
            date=row["date"],
            confidence=effective_confidence(row["confidence"], row["date"], today),
        )

    profiles = _load_profiles(conn)
    knowledge = _load_knowledge(conn)
    return [
        Major(
            id=row["id"],
            name_fa=row["name_fa"],
            holland_code=row["holland_code"],
            cutoff_rank=int(row["cutoff_rank"]),
            metrics=metrics_by_major.get(row["id"], {market: {} for market in _MARKETS}),
            profile=profiles.get(row["id"]),
            knowledge=knowledge.get(row["id"]),
        )
        for row in major_rows
    ]
