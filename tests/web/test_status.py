import sqlite3
from datetime import date

import pytest
from fastapi.testclient import TestClient

from konkur.web.app import NO_DATA_MESSAGE, create_app, open_read_only

TODAY = date(2026, 10, 22)


def test_status_on_empty_database(make_db):
    client = TestClient(create_app(make_db(), today=TODAY))
    response = client.get("/api/status")
    assert response.status_code == 200
    body = response.json()
    assert body["majors"] == 0
    assert body["metric_rows"] == 0
    assert body["demo"] is False
    assert body["as_of"] == "2026-10-22"
    assert body["message"] == NO_DATA_MESSAGE


def test_status_counts_rows(make_db):
    db = make_db(
        majors=[{"id": "ce"}, {"id": "cs"}],
        metrics=[
            {"major_id": "ce", "metric": "income"},
            {"major_id": "ce", "metric": "demand"},
            {"major_id": "cs", "metric": "income"},
        ],
    )
    body = TestClient(create_app(db, today=TODAY)).get("/api/status").json()
    assert body["majors"] == 2
    assert body["metric_rows"] == 3
    assert body["message"] != NO_DATA_MESSAGE


def test_database_is_opened_read_only(make_db):
    conn = open_read_only(make_db(majors=[{"id": "ce"}]))
    with pytest.raises(sqlite3.OperationalError):
        conn.execute("DELETE FROM majors")
    with pytest.raises(sqlite3.OperationalError):
        conn.execute(
            "INSERT INTO majors(id, name_fa, holland_code, status) VALUES ('x', 'x', 'IRC', 'draft')"
        )
    conn.close()


def test_missing_database_file_fails_with_clear_message(tmp_path):
    with pytest.raises(FileNotFoundError, match="database file not found"):
        create_app(tmp_path / "nope.db")


def test_database_without_tables_fails_with_clear_message(tmp_path):
    empty = tmp_path / "empty.db"
    empty.write_bytes(b"")
    with pytest.raises(RuntimeError, match="majors"):
        create_app(empty)
