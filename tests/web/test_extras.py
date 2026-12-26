import sqlite3
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from konkur.web.app import create_app
from konkur.web.extras import REACHABLE_CAP, UNREACHABLE_CAP, shape_universities

TODAY = date(2026, 10, 22)


def recommend(db, rank=3000):
    body = {"weights": {"income": 1}, "riasec": None, "rank": rank, "market": "iran", "wants_challenge": True}
    return TestClient(create_app(db, today=TODAY)).post("/api/recommend", json=body)


def item(response, major_id="ce"):
    return next(x for x in response.json()["ranked"] if x["major_id"] == major_id)


def unis(*cutoffs, **extra):
    return [{"name_fa": f"u{c}", "cutoff_rank": c, "source": "s", "date": "2026-01-01", "confidence": "low", **extra} for c in cutoffs]


# ---------- shape_universities ----------

def test_reachable_first_best_one_first_then_closest_unreachable():
    shaped = shape_universities(unis(600, 1500, 3000, 4500, 6000), rank=3000)
    assert [(u["cutoff_rank"], u["reachable"]) for u in shaped] == [
        (3000, True), (4500, True), (6000, True), (1500, False), (600, False),
    ]


def test_equal_rank_and_cutoff_is_reachable():
    assert shape_universities(unis(3000), rank=3000)[0]["reachable"] is True


def test_lists_are_capped():
    shaped = shape_universities(unis(*range(1000, 1000 + 20 * 100, 100)), rank=500)
    assert len(shaped) == REACHABLE_CAP
    shaped = shape_universities(unis(*range(100, 100 + 20 * 10, 10)), rank=100000)
    assert len(shaped) == UNREACHABLE_CAP and not any(u["reachable"] for u in shaped)


def test_no_universities_gives_empty_list():
    assert shape_universities([], rank=100) == []


# ---------- through the API ----------

def test_recommend_includes_jobs_in_entered_order(make_db):
    db = make_db(
        majors=[{"id": "ce"}],
        metrics=[{"major_id": "ce", "metric": "income"}],
        occupations=[{"title_en": "B job", "title_fa": "ب"}, {"title_en": "A job", "title_fa": "الف", "soc_code": None}],
    )
    jobs = item(recommend(db))["jobs"]
    assert [j["title_fa"] for j in jobs] == ["ب", "الف"]
    assert set(jobs[0]) == {"title_fa", "title_en", "soc_code", "source", "source_url"}


def test_recommend_includes_universities_with_flags_sources_and_confidence(make_db):
    db = make_db(
        majors=[{"id": "ce", "cutoff_rank": 6000}],
        metrics=[{"major_id": "ce", "metric": "income"}],
        admissions=[{"university_fa": f"u{c}", "cutoff_rank": c} for c in (600, 1500, 3000, 4500, 6000)],
    )
    shaped = item(recommend(db, rank=3000))["universities"]
    assert [(u["cutoff_rank"], u["reachable"]) for u in shaped] == [
        (3000, True), (4500, True), (6000, True), (1500, False), (600, False),
    ]
    assert shaped[0]["source"] == "Test Source" and shaped[0]["date"] == "2026-06-01"
    assert shaped[0]["confidence"] == "medium"


def test_stale_admission_data_shows_lower_confidence(make_db):
    old = (TODAY - timedelta(days=800)).isoformat()
    db = make_db(
        majors=[{"id": "ce"}],
        metrics=[{"major_id": "ce", "metric": "income"}],
        admissions=[{"university_fa": "u", "cutoff_rank": 5000, "date": old, "confidence": "medium"}],
    )
    assert item(recommend(db))["universities"][0]["confidence"] == "low"


def test_major_without_jobs_or_universities_gets_empty_lists(make_db):
    db = make_db(majors=[{"id": "ce"}], metrics=[{"major_id": "ce", "metric": "income"}])
    result = item(recommend(db))
    assert result["jobs"] == [] and result["universities"] == []


def test_old_database_without_the_new_tables_still_works(make_db):
    db = make_db(majors=[{"id": "ce"}], metrics=[{"major_id": "ce", "metric": "income"}])
    conn = sqlite3.connect(db)
    conn.execute("DROP TABLE occupations")
    conn.execute("DROP TABLE admissions")
    conn.commit()
    conn.close()
    response = recommend(db)
    assert response.status_code == 200
    result = item(response)
    assert result["jobs"] == [] and result["universities"] == []


def test_requests_with_extras_never_modify_the_database(make_db):
    db = make_db(
        majors=[{"id": "ce"}], metrics=[{"major_id": "ce", "metric": "income"}],
        occupations=[{}], admissions=[{}],
    )
    before = db.read_bytes()
    recommend(db)
    assert db.read_bytes() == before
