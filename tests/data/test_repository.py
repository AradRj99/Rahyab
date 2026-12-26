from datetime import date, timedelta

import pytest

from konkur.data.repository import load_majors
from konkur.data.schema import connect, init_db
from konkur.models import Major, UserInput
from konkur.scoring import score_majors

TODAY = date(2026, 10, 18)
ZERO = {letter: 0.0 for letter in "RIASEC"}


@pytest.fixture
def conn():
    c = connect(":memory:")
    init_db(c)
    return c


def add_major(c, major_id="ce", cutoff_rank=1000, holland="IRC"):
    c.execute(
        "INSERT INTO majors(id, name_fa, holland_code, cutoff_rank, status) VALUES (?, ?, ?, ?, 'draft')",
        (major_id, f"name-{major_id}", holland, cutoff_rank),
    )


def add_metric(c, major_id="ce", market="iran", metric="income", value=5.5,
               source="Stat Centre", date_iso="2026-06-01", confidence="medium"):
    c.execute(
        "INSERT INTO metrics(major_id, market, metric, value, source_type, source, source_url, "
        "date, confidence, status) VALUES (?, ?, ?, ?, 'official', ?, 'http://example.com', ?, ?, 'draft')",
        (major_id, market, metric, value, source, date_iso, confidence),
    )


def test_load_majors_roundtrip(conn):
    add_major(conn)
    add_metric(conn)
    majors = load_majors(conn, TODAY)
    assert len(majors) == 1
    major = majors[0]
    assert isinstance(major, Major)
    assert (major.id, major.name_fa, major.holland_code, major.cutoff_rank) == ("ce", "name-ce", "IRC", 1000)
    income = major.metrics["iran"]["income"]
    assert income.value == 5.5
    assert income.source == "Stat Centre"
    assert income.date == "2026-06-01"
    assert income.confidence == "medium"


def test_load_majors_applies_staleness(conn):
    add_major(conn)
    old = (TODAY - timedelta(days=800)).isoformat()
    add_metric(conn, date_iso=old, confidence="medium")
    major = load_majors(conn, TODAY)[0]
    assert major.metrics["iran"]["income"].confidence == "low"


def test_load_majors_includes_both_markets_even_if_empty(conn):
    add_major(conn)
    major = load_majors(conn, TODAY)[0]
    assert major.metrics == {"iran": {}, "abroad": {}}


def test_metrics_are_split_by_market(conn):
    add_major(conn)
    add_metric(conn, market="iran", value=5.0)
    add_metric(conn, market="abroad", value=50.0)
    major = load_majors(conn, TODAY)[0]
    assert major.metrics["iran"]["income"].value == 5.0
    assert major.metrics["abroad"]["income"].value == 50.0


def test_load_majors_fails_loudly_without_cutoff(conn):
    add_major(conn, "ce", cutoff_rank=None)
    add_major(conn, "cs", cutoff_rank=None)
    add_major(conn, "ee", cutoff_rank=500)
    with pytest.raises(ValueError) as info:
        load_majors(conn, TODAY)
    message = str(info.value)
    assert "ce" in message and "cs" in message
    assert "ee" not in message


def test_load_majors_sorted_by_id(conn):
    add_major(conn, "b")
    add_major(conn, "a")
    assert [m.id for m in load_majors(conn, TODAY)] == ["a", "b"]


def test_loaded_majors_can_be_scored(conn):
    add_major(conn, "ce")
    add_major(conn, "cs")
    add_metric(conn, "ce", value=5.0)
    add_metric(conn, "cs", value=9.0)
    user = UserInput(weights={"income": 1}, riasec=ZERO, rank=100, market="iran", wants_challenge=True)
    result = score_majors(load_majors(conn, TODAY), user)
    assert [item.major_id for item in result.ranked] == ["cs", "ce"]
    assert result.ranked[0].reachable is True
