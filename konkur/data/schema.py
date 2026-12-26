"""SQLite schema for majors and metrics.

The CHECK constraints are a safety net: even if a bug slips past the Python
validation, the database itself refuses unsourced, unverified-but-"high",
or verifier-less rows. COALESCE is used because a CHECK that evaluates to NULL
passes silently in SQLite.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS majors (
    id TEXT PRIMARY KEY,
    name_fa TEXT NOT NULL,
    holland_code TEXT NOT NULL,
    holland_source TEXT,
    cutoff_rank INTEGER,
    cutoff_source TEXT,
    cutoff_date TEXT,
    status TEXT NOT NULL CHECK (status IN ('draft', 'verified')),
    verified_by TEXT,
    verified_date TEXT,
    CHECK (
        status = 'draft'
        OR (COALESCE(length(verified_by), 0) > 0 AND verified_date IS NOT NULL)
    )
);

CREATE TABLE IF NOT EXISTS metrics (
    major_id TEXT NOT NULL REFERENCES majors(id) ON DELETE CASCADE,
    market TEXT NOT NULL CHECK (market IN ('iran', 'abroad')),
    metric TEXT NOT NULL,
    value REAL NOT NULL,
    source_type TEXT NOT NULL CHECK (source_type IN ('official', 'report', 'estimate')),
    source TEXT NOT NULL CHECK (length(source) > 0),
    source_url TEXT,
    date TEXT NOT NULL,
    confidence TEXT NOT NULL CHECK (confidence IN ('high', 'medium', 'low')),
    status TEXT NOT NULL CHECK (status IN ('draft', 'verified')),
    verified_by TEXT,
    verified_date TEXT,
    PRIMARY KEY (major_id, market, metric),
    CHECK (source_type = 'estimate' OR COALESCE(length(source_url), 0) > 0),
    CHECK (
        status = 'draft'
        OR (COALESCE(length(verified_by), 0) > 0 AND verified_date IS NOT NULL)
    ),
    CHECK (confidence <> 'high' OR (source_type = 'official' AND status = 'verified'))
);

CREATE TABLE IF NOT EXISTS occupations (
    major_id TEXT NOT NULL REFERENCES majors(id) ON DELETE CASCADE,
    soc_code TEXT,
    title_en TEXT NOT NULL,
    title_fa TEXT NOT NULL,
    source TEXT NOT NULL CHECK (length(source) > 0),
    source_url TEXT,
    status TEXT NOT NULL CHECK (status IN ('draft', 'verified')),
    verified_by TEXT,
    verified_date TEXT,
    PRIMARY KEY (major_id, title_en),
    CHECK (
        status = 'draft'
        OR (COALESCE(length(verified_by), 0) > 0 AND verified_date IS NOT NULL)
    )
);

CREATE TABLE IF NOT EXISTS admissions (
    major_id TEXT NOT NULL REFERENCES majors(id) ON DELETE CASCADE,
    university_fa TEXT NOT NULL,
    cutoff_rank INTEGER NOT NULL CHECK (cutoff_rank > 0),
    source_type TEXT NOT NULL CHECK (source_type IN ('official', 'report', 'estimate')),
    source TEXT NOT NULL CHECK (length(source) > 0),
    source_url TEXT,
    date TEXT NOT NULL,
    confidence TEXT NOT NULL CHECK (confidence IN ('high', 'medium', 'low')),
    status TEXT NOT NULL CHECK (status IN ('draft', 'verified')),
    verified_by TEXT,
    verified_date TEXT,
    PRIMARY KEY (major_id, university_fa),
    CHECK (source_type = 'estimate' OR COALESCE(length(source_url), 0) > 0),
    CHECK (
        status = 'draft'
        OR (COALESCE(length(verified_by), 0) > 0 AND verified_date IS NOT NULL)
    ),
    CHECK (confidence <> 'high' OR (source_type = 'official' AND status = 'verified'))
);

CREATE TABLE IF NOT EXISTS interest_profiles (
    major_id TEXT PRIMARY KEY REFERENCES majors(id) ON DELETE CASCADE,
    r REAL NOT NULL CHECK (r BETWEEN 0 AND 1),
    i REAL NOT NULL CHECK (i BETWEEN 0 AND 1),
    a REAL NOT NULL CHECK (a BETWEEN 0 AND 1),
    s REAL NOT NULL CHECK (s BETWEEN 0 AND 1),
    e REAL NOT NULL CHECK (e BETWEEN 0 AND 1),
    c REAL NOT NULL CHECK (c BETWEEN 0 AND 1),
    occupations TEXT NOT NULL,
    source TEXT NOT NULL CHECK (length(source) > 0),
    source_url TEXT NOT NULL CHECK (length(source_url) > 0),
    date TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('draft', 'verified')),
    verified_by TEXT,
    verified_date TEXT,
    CHECK (
        status = 'draft'
        OR (COALESCE(length(verified_by), 0) > 0 AND verified_date IS NOT NULL)
    )
);

CREATE TABLE IF NOT EXISTS knowledge_profiles (
    major_id TEXT NOT NULL REFERENCES majors(id) ON DELETE CASCADE,
    element_id TEXT NOT NULL,
    element_name TEXT NOT NULL,
    value REAL NOT NULL CHECK (value BETWEEN 0 AND 1),
    occupations TEXT NOT NULL,
    source TEXT NOT NULL CHECK (length(source) > 0),
    source_url TEXT NOT NULL CHECK (length(source_url) > 0),
    date TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('draft', 'verified')),
    verified_by TEXT,
    verified_date TEXT,
    PRIMARY KEY (major_id, element_id),
    CHECK (
        status = 'draft'
        OR (COALESCE(length(verified_by), 0) > 0 AND verified_date IS NOT NULL)
    )
);
"""


def connect(path: str | Path) -> sqlite3.Connection:
    """Open a connection with named-column rows and foreign keys enforced."""
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    """Create the tables if they do not exist yet (safe to call repeatedly)."""
    conn.executescript(SCHEMA_SQL)
