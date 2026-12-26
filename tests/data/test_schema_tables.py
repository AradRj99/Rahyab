import sqlite3

import pytest

from konkur.data.schema import connect, init_db


@pytest.fixture
def conn():
    c = connect(":memory:")
    init_db(c)
    c.execute("INSERT INTO majors(id, name_fa, holland_code, status) VALUES ('ce', 'x', 'IRC', 'draft')")
    return c


def add_occupation(c, **overrides):
    row = {"major_id": "ce", "soc_code": "15-1252.00", "title_en": "Software Developers", "title_fa": "x",
           "source": "s", "source_url": "http://example.com", "status": "draft", "verified_by": None, "verified_date": None}
    row.update(overrides)
    c.execute("INSERT INTO occupations VALUES (:major_id, :soc_code, :title_en, :title_fa, :source, :source_url, "
              ":status, :verified_by, :verified_date)", row)


def add_admission(c, **overrides):
    row = {"major_id": "ce", "university_fa": "u", "cutoff_rank": 1000, "source_type": "official", "source": "s",
           "source_url": "http://example.com", "date": "2026-01-01", "confidence": "medium", "status": "draft",
           "verified_by": None, "verified_date": None}
    row.update(overrides)
    c.execute("INSERT INTO admissions VALUES (:major_id, :university_fa, :cutoff_rank, :source_type, :source, "
              ":source_url, :date, :confidence, :status, :verified_by, :verified_date)", row)


def test_new_tables_exist_and_init_is_idempotent(conn):
    init_db(conn)
    names = {r["name"] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"occupations", "admissions"} <= names


def test_valid_rows_are_accepted(conn):
    add_occupation(conn)
    add_admission(conn)


def test_occupation_requires_existing_major_and_a_source(conn):
    with pytest.raises(sqlite3.IntegrityError):
        add_occupation(conn, major_id="nope")
    with pytest.raises(sqlite3.IntegrityError):
        add_occupation(conn, source="")


def test_admission_requires_positive_cutoff_and_a_source(conn):
    with pytest.raises(sqlite3.IntegrityError):
        add_admission(conn, cutoff_rank=0)
    with pytest.raises(sqlite3.IntegrityError):
        add_admission(conn, source="")


@pytest.mark.parametrize("url", [None, ""])
def test_official_admission_requires_url(conn, url):
    with pytest.raises(sqlite3.IntegrityError):
        add_admission(conn, source_url=url)


def test_estimated_admission_cannot_be_high_confidence(conn):
    with pytest.raises(sqlite3.IntegrityError):
        add_admission(conn, source_type="estimate", source_url=None, confidence="high",
                      status="verified", verified_by="a", verified_date="2026-01-01")


@pytest.mark.parametrize("table_adder", [add_occupation, add_admission])
@pytest.mark.parametrize("verifier", [None, ""])
def test_verified_rows_need_a_verifier(conn, table_adder, verifier):
    with pytest.raises(sqlite3.IntegrityError):
        table_adder(conn, status="verified", verified_by=verifier, verified_date="2026-01-01")


# ---------- interest_profiles ----------

def add_profile(connection, **overrides):
    row = {"major_id": "ce", "r": 0.5, "i": 0.8, "a": 0.2, "s": 0.1, "e": 0.2, "c": 0.7, "occupations": "15-1252.00",
           "source": "s", "source_url": "http://example.com", "date": "2026-01-01", "status": "draft",
           "verified_by": None, "verified_date": None}
    row.update(overrides)
    connection.execute("INSERT INTO interest_profiles VALUES (:major_id, :r, :i, :a, :s, :e, :c, :occupations, :source, "
              ":source_url, :date, :status, :verified_by, :verified_date)", row)


def test_valid_profile_is_accepted(conn):
    add_profile(conn)


@pytest.mark.parametrize("letter", list("risaec"))
@pytest.mark.parametrize("value", [-0.1, 1.1])
def test_profile_values_must_be_between_zero_and_one(conn, letter, value):
    with pytest.raises(sqlite3.IntegrityError):
        add_profile(conn, **{letter: value})


@pytest.mark.parametrize("field", ["source", "source_url"])
def test_profile_needs_a_source_and_url(conn, field):
    with pytest.raises(sqlite3.IntegrityError):
        add_profile(conn, **{field: ""})


def test_profile_needs_an_existing_major(conn):
    with pytest.raises(sqlite3.IntegrityError):
        add_profile(conn, major_id="nope")


@pytest.mark.parametrize("verifier", [None, ""])
def test_verified_profile_needs_a_verifier(conn, verifier):
    with pytest.raises(sqlite3.IntegrityError):
        add_profile(conn, status="verified", verified_by=verifier, verified_date="2026-01-01")


# ---------- knowledge_profiles ----------

def add_knowledge(connection, **overrides):
    row = {"major_id": "ce", "element_id": "2.C.4.a", "element_name": "Mathematics", "value": 0.7, "occupations": "15-1252.00",
           "source": "s", "source_url": "http://example.com", "date": "2026-01-01", "status": "draft",
           "verified_by": None, "verified_date": None}
    row.update(overrides)
    connection.execute("INSERT INTO knowledge_profiles VALUES (:major_id, :element_id, :element_name, :value, :occupations, "
                       ":source, :source_url, :date, :status, :verified_by, :verified_date)", row)


def test_valid_knowledge_row_is_accepted(conn):
    add_knowledge(conn)


@pytest.mark.parametrize("value", [-0.1, 1.1])
def test_knowledge_value_must_be_between_zero_and_one(conn, value):
    with pytest.raises(sqlite3.IntegrityError):
        add_knowledge(conn, value=value)


@pytest.mark.parametrize("field", ["source", "source_url"])
def test_knowledge_needs_a_source_and_url(conn, field):
    with pytest.raises(sqlite3.IntegrityError):
        add_knowledge(conn, **{field: ""})


def test_knowledge_needs_an_existing_major_and_unique_area(conn):
    with pytest.raises(sqlite3.IntegrityError):
        add_knowledge(conn, major_id="nope")
    add_knowledge(conn)
    with pytest.raises(sqlite3.IntegrityError):
        add_knowledge(conn)


@pytest.mark.parametrize("verifier", [None, ""])
def test_verified_knowledge_needs_a_verifier(conn, verifier):
    with pytest.raises(sqlite3.IntegrityError):
        add_knowledge(conn, status="verified", verified_by=verifier, verified_date="2026-01-01")
