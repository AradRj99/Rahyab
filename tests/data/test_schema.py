import sqlite3

import pytest

from konkur.data.schema import connect, init_db


@pytest.fixture
def conn():
    c = connect(":memory:")
    init_db(c)
    return c


def add_major(c, major_id="ce", status="draft", verified_by=None, verified_date=None):
    c.execute(
        "INSERT INTO majors(id, name_fa, holland_code, status, verified_by, verified_date) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (major_id, "x", "IRC", status, verified_by, verified_date),
    )


def add_metric(c, **overrides):
    row = {
        "major_id": "ce",
        "market": "iran",
        "metric": "income",
        "value": 1.0,
        "source_type": "official",
        "source": "s",
        "source_url": "http://example.com",
        "date": "2026-01-01",
        "confidence": "medium",
        "status": "draft",
        "verified_by": None,
        "verified_date": None,
    }
    row.update(overrides)
    c.execute(
        "INSERT INTO metrics(major_id, market, metric, value, source_type, source, source_url, "
        "date, confidence, status, verified_by, verified_date) VALUES "
        "(:major_id, :market, :metric, :value, :source_type, :source, :source_url, "
        ":date, :confidence, :status, :verified_by, :verified_date)",
        row,
    )


def test_init_db_is_idempotent(conn):
    init_db(conn)
    names = {r["name"] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"majors", "metrics"} <= names


def test_valid_metric_is_accepted(conn):
    add_major(conn)
    add_metric(conn)
    assert conn.execute("SELECT COUNT(*) FROM metrics").fetchone()[0] == 1


def test_metric_requires_existing_major(conn):
    with pytest.raises(sqlite3.IntegrityError):
        add_metric(conn, major_id="nope")


def test_metric_rejects_empty_source(conn):
    add_major(conn)
    with pytest.raises(sqlite3.IntegrityError):
        add_metric(conn, source="")


def test_metric_rejects_bad_confidence(conn):
    add_major(conn)
    with pytest.raises(sqlite3.IntegrityError):
        add_metric(conn, confidence="great")


@pytest.mark.parametrize("url", ["", None])
def test_official_and_report_require_url(conn, url):
    add_major(conn)
    with pytest.raises(sqlite3.IntegrityError):
        add_metric(conn, source_type="official", source_url=url)
    with pytest.raises(sqlite3.IntegrityError):
        add_metric(conn, source_type="report", source_url=url)


def test_estimate_does_not_need_url(conn):
    add_major(conn)
    add_metric(conn, source_type="estimate", source_url=None, confidence="low")


@pytest.mark.parametrize(
    "overrides",
    [
        {"source_type": "report", "status": "verified", "verified_by": "arad", "verified_date": "2026-10-18"},
        {"source_type": "estimate", "source_url": None, "status": "verified", "verified_by": "arad", "verified_date": "2026-10-18"},
        {"source_type": "official", "status": "draft"},
    ],
)
def test_high_confidence_requires_official_and_verified(conn, overrides):
    add_major(conn)
    with pytest.raises(sqlite3.IntegrityError):
        add_metric(conn, confidence="high", **overrides)


def test_high_confidence_allowed_for_verified_official(conn):
    add_major(conn)
    add_metric(
        conn,
        confidence="high",
        source_type="official",
        status="verified",
        verified_by="arad",
        verified_date="2026-10-18",
    )


@pytest.mark.parametrize("verifier", [None, ""])
def test_verified_metric_requires_verifier(conn, verifier):
    add_major(conn)
    with pytest.raises(sqlite3.IntegrityError):
        add_metric(conn, status="verified", verified_by=verifier, verified_date="2026-10-18")


def test_verified_metric_requires_verified_date(conn):
    add_major(conn)
    with pytest.raises(sqlite3.IntegrityError):
        add_metric(conn, status="verified", verified_by="arad", verified_date=None)


@pytest.mark.parametrize("verifier", [None, ""])
def test_verified_major_requires_verifier(conn, verifier):
    with pytest.raises(sqlite3.IntegrityError):
        add_major(conn, status="verified", verified_by=verifier, verified_date="2026-10-18")


def test_verified_major_with_verifier_is_accepted(conn):
    add_major(conn, status="verified", verified_by="arad", verified_date="2026-10-18")
