import sqlite3
from datetime import date

import pytest
from fastapi.testclient import TestClient

from konkur.data.repository import load_majors
from konkur.data.schema import connect
from konkur.web.app import create_app
from konkur.web.demo_data import DEMO_PREFIX, build_demo_db
from konkur.web.messages import DEMO_MESSAGE
from konkur.web.__main__ import make_app

TODAY = date(2026, 10, 22)


@pytest.fixture
def demo_db(tmp_path):
    path = tmp_path / "demo.db"
    build_demo_db(path)
    return path


def test_demo_db_rows_are_marked(demo_db):
    conn = sqlite3.connect(demo_db)
    majors = conn.execute("SELECT COUNT(*) FROM majors").fetchone()[0]
    unmarked_metrics = conn.execute(
        "SELECT COUNT(*) FROM metrics WHERE source NOT LIKE ?", (f"{DEMO_PREFIX}%",)
    ).fetchone()[0]
    unmarked_majors = conn.execute(
        "SELECT COUNT(*) FROM majors WHERE holland_source NOT LIKE ?", (f"{DEMO_PREFIX}%",)
    ).fetchone()[0]
    low_confidence_only = conn.execute("SELECT COUNT(*) FROM metrics WHERE confidence != 'low'").fetchone()[0]
    conn.close()
    assert 8 <= majors <= 12
    assert unmarked_metrics == 0
    assert unmarked_majors == 0
    assert low_confidence_only == 0


def test_demo_db_is_complete_for_both_markets(demo_db):
    conn = connect(demo_db)
    majors = load_majors(conn, TODAY)
    conn.close()
    assert len(majors) >= 6
    for major in majors:
        assert len(major.metrics["iran"]) == 7
        assert len(major.metrics["abroad"]) == 7


def test_build_demo_db_refuses_existing_file(tmp_path):
    existing = tmp_path / "real.db"
    existing.write_bytes(b"")
    with pytest.raises(FileExistsError):
        build_demo_db(existing)


def test_demo_flag_in_every_response(demo_db):
    client = TestClient(create_app(demo_db, today=TODAY, demo=True))
    responses = [
        client.get("/api/status"),
        client.get("/api/majors"),
        client.get("/api/interest-test"),
        client.post("/api/interest-test/score", json={"choices": {}}),
        client.post("/api/weights/rebalance", json={"weights": {"a": 0.5, "b": 0.5}, "key": "a", "value": 0.3}),
        client.post(
            "/api/recommend",
            json={"weights": {"income": 1}, "riasec": None, "rank": 100, "market": "iran", "wants_challenge": True},
        ),
    ]
    for response in responses:
        assert response.status_code == 200
        assert response.json()["demo"] is True


def test_status_message_says_data_is_demo(demo_db):
    body = TestClient(create_app(demo_db, today=TODAY, demo=True)).get("/api/status").json()
    assert body["message"] == DEMO_MESSAGE
    assert body["majors"] >= 6


def test_real_db_without_flag_has_demo_false(make_db):
    db = make_db(majors=[{"id": "ce"}])
    body = TestClient(create_app(db, today=TODAY)).get("/api/status").json()
    assert body["demo"] is False
    assert body["message"] != DEMO_MESSAGE


def test_demo_data_without_demo_flag_fails_at_startup(demo_db):
    with pytest.raises(RuntimeError, match="demo"):
        create_app(demo_db, today=TODAY, demo=False)


def test_demo_flag_on_real_data_fails_at_startup(make_db):
    with pytest.raises(RuntimeError, match="demo"):
        create_app(make_db(majors=[{"id": "ce"}]), today=TODAY, demo=True)


def test_demo_flag_on_empty_database_fails_at_startup(make_db):
    with pytest.raises(RuntimeError, match="demo"):
        create_app(make_db(), today=TODAY, demo=True)


def test_make_app_demo_builds_a_marked_database():
    client = TestClient(make_app(db=None, demo=True))
    body = client.get("/api/status").json()
    assert body["demo"] is True
    assert body["majors"] >= 6


def test_make_app_requires_db_unless_demo():
    with pytest.raises(ValueError, match="--db"):
        make_app(db=None, demo=False)


def test_make_app_with_real_database(make_db):
    app = make_app(db=str(make_db(majors=[{"id": "ce"}])), demo=False)
    assert TestClient(app).get("/api/status").json()["demo"] is False


def test_demo_jobs_and_universities_are_marked_and_complete(demo_db):
    conn = sqlite3.connect(demo_db)
    majors = conn.execute("SELECT COUNT(*) FROM majors").fetchone()[0]
    unmarked_jobs = conn.execute("SELECT COUNT(*) FROM occupations WHERE source NOT LIKE ?", (f"{DEMO_PREFIX}%",)).fetchone()[0]
    unmarked_adm = conn.execute("SELECT COUNT(*) FROM admissions WHERE source NOT LIKE ?", (f"{DEMO_PREFIX}%",)).fetchone()[0]
    not_low = conn.execute("SELECT COUNT(*) FROM admissions WHERE confidence != 'low'").fetchone()[0]
    min_jobs = conn.execute("SELECT MIN(c) FROM (SELECT COUNT(*) c FROM occupations GROUP BY major_id)").fetchone()[0]
    min_unis = conn.execute("SELECT MIN(c) FROM (SELECT COUNT(*) c FROM admissions GROUP BY major_id)").fetchone()[0]
    no_real_names = conn.execute("SELECT COUNT(*) FROM admissions WHERE university_fa NOT LIKE '%نمونه%'").fetchone()[0]
    easiest_matches_major = conn.execute(
        "SELECT COUNT(*) FROM majors m WHERE m.cutoff_rank != (SELECT MAX(cutoff_rank) FROM admissions a WHERE a.major_id = m.id)"
    ).fetchone()[0]
    conn.close()
    assert unmarked_jobs == 0 and unmarked_adm == 0 and not_low == 0
    assert min_jobs >= 3 and min_unis >= 4
    assert no_real_names == 0  # no real university name is attached to invented numbers
    assert easiest_matches_major == 0  # the major's own cutoff is that of its easiest university
    assert majors >= 8


def test_demo_majors_have_marked_full_interest_profiles(demo_db):
    conn = sqlite3.connect(demo_db)
    rows = conn.execute("SELECT * FROM interest_profiles").fetchall()
    unmarked = conn.execute("SELECT COUNT(*) FROM interest_profiles WHERE source NOT LIKE ?", (f"{DEMO_PREFIX}%",)).fetchone()[0]
    majors = conn.execute("SELECT COUNT(*) FROM majors").fetchone()[0]
    conn.close()
    assert len(rows) == majors
    assert unmarked == 0
    ee = next(r for r in rows if r[0] == "ee")
    cs = next(r for r in rows if r[0] == "cs") if any(r[0] == "cs" for r in rows) else None
    ce = next(r for r in rows if r[0] == "ce")
    assert abs(ee[1] - ce[1]) > 0.2  # electrical vs computer engineering differ clearly in the Realistic score


def test_demo_majors_have_marked_knowledge_for_every_quiz_area(demo_db):
    from konkur.web.subject_quiz import SUBJECT_IDS
    conn = sqlite3.connect(demo_db)
    majors = [r[0] for r in conn.execute("SELECT id FROM majors")]
    unmarked = conn.execute("SELECT COUNT(*) FROM knowledge_profiles WHERE source NOT LIKE ?", (f"{DEMO_PREFIX}%",)).fetchone()[0]
    per_major = {m: {r[0] for r in conn.execute("SELECT element_id FROM knowledge_profiles WHERE major_id = ?", (m,))} for m in majors}
    out_of_range = conn.execute("SELECT COUNT(*) FROM knowledge_profiles WHERE value < 0 OR value > 1").fetchone()[0]
    conn.close()
    assert unmarked == 0 and out_of_range == 0
    assert all(areas == set(SUBJECT_IDS) for areas in per_major.values())
