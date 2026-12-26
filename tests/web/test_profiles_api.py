from datetime import date

import pytest
from fastapi.testclient import TestClient

from konkur.data.repository import load_majors
from konkur.data.schema import connect
from konkur.web.app import create_app

TODAY = date(2026, 10, 22)
EE = {"major_id": "ee", "r": 0.83, "i": 0.77, "a": 0.17, "s": 0.12, "e": 0.17, "c": 0.64}
CS = {"major_id": "cs", "r": 0.35, "i": 0.90, "a": 0.24, "s": 0.14, "e": 0.20, "c": 0.76}
HANDS_ON = {"R": 0.9, "I": 0.6, "A": 0.2, "S": 0.2, "E": 0.3, "C": 0.4}
ABSTRACT = {"R": 0.2, "I": 0.9, "A": 0.3, "S": 0.2, "E": 0.3, "C": 0.7}


def client_for(db):
    return TestClient(create_app(db, today=TODAY))


def two_majors(make_db, with_profiles=True):
    return make_db(
        majors=[{"id": "ee", "holland_code": "RIC"}, {"id": "cs", "holland_code": "RIC"}],  # identical codes on purpose
        metrics=[{"major_id": "ee", "metric": "income", "value": 10.0}, {"major_id": "cs", "metric": "income", "value": 10.0}],
        profiles=[EE, CS] if with_profiles else [],
    )


def recommend(db, riasec):
    body = {"weights": {"interest": 1, "income": 0.0001}, "riasec": riasec, "rank": 100, "market": "iran", "wants_challenge": True}
    return client_for(db).post("/api/recommend", json=body).json()


def test_repository_loads_profiles_and_leaves_others_none(make_db):
    db = make_db(majors=[{"id": "ee"}, {"id": "cs"}], profiles=[EE])
    conn = connect(db)
    by_id = {m.id: m for m in load_majors(conn, TODAY)}
    conn.close()
    assert by_id["ee"].profile == pytest.approx({"R": 0.83, "I": 0.77, "A": 0.17, "S": 0.12, "E": 0.17, "C": 0.64})
    assert by_id["cs"].profile is None


def test_majors_endpoint_shows_the_full_profile_for_the_radar(make_db):
    majors = {m["id"]: m for m in client_for(two_majors(make_db)).get("/api/majors").json()["majors"]}
    assert majors["ee"]["profile_kind"] == "full"
    assert majors["ee"]["profile"]["R"] == pytest.approx(0.83)


def test_majors_endpoint_falls_back_to_the_holland_code_without_a_profile(make_db):
    majors = {m["id"]: m for m in client_for(two_majors(make_db, with_profiles=False)).get("/api/majors").json()["majors"]}
    assert majors["ee"]["profile_kind"] == "code"
    assert majors["ee"]["profile"]["R"] == 1.0  # first letter of the code RIC


def test_a_hands_on_student_is_sent_to_ee_even_though_both_majors_have_the_same_holland_code(make_db):
    body = recommend(two_majors(make_db), HANDS_ON)
    assert body["ranked"][0]["major_id"] == "ee"


def test_an_abstract_student_is_sent_to_cs(make_db):
    body = recommend(two_majors(make_db), ABSTRACT)
    assert body["ranked"][0]["major_id"] == "cs"


def test_without_profiles_identical_codes_cannot_separate_the_majors(make_db):
    body = recommend(two_majors(make_db, with_profiles=False), HANDS_ON)
    scores = [item["contributions"]["interest"] for item in body["ranked"]]
    assert scores[0] == pytest.approx(scores[1])  # this is exactly the weakness the full profile removes


# ---------- honest interest fit ----------

ARTISTIC_SOCIAL = {"R": 0.1, "I": 0.3, "A": 0.9, "S": 0.8, "E": 0.5, "C": 0.2}
FLAT = {letter: 0.5 for letter in "RIASEC"}
ENGINEERING = [
    {"major_id": "ee", "r": 0.83, "i": 0.77, "a": 0.17, "s": 0.12, "e": 0.17, "c": 0.64},
    {"major_id": "cs", "r": 0.35, "i": 0.90, "a": 0.24, "s": 0.14, "e": 0.20, "c": 0.76},
]


def engineering_db(make_db):
    return make_db(
        majors=[{"id": "ee"}, {"id": "cs"}],
        metrics=[{"major_id": "ee", "metric": "income", "value": 10.0}, {"major_id": "cs", "metric": "income", "value": 20.0}],
        profiles=ENGINEERING,
    )


def recommend_with(db, riasec, weights=None):
    body = {"weights": weights or {"interest": 0.3, "income": 0.7}, "riasec": riasec, "rank": 100, "market": "iran", "wants_challenge": True}
    return client_for(db).post("/api/recommend", json=body).json()


def test_a_student_no_major_fits_is_told_so_instead_of_getting_a_confident_pick(make_db):
    body = recommend_with(engineering_db(make_db), ARTISTIC_SOCIAL)
    assert body["verdict"]["kind"] == "poor_fit"
    assert body["verdict"]["picks"] == []
    assert any("هم‌خوانی" in note for note in body["notes"])
    assert len(body["ranked"]) == 2  # still listed (ordered by the student's priorities)
    assert all(item["interest_label"] == "low" for item in body["ranked"])
    assert all(item["interest_fit"] < 0.45 for item in body["ranked"])


def test_a_student_who_fits_gets_a_normal_verdict_and_labels(make_db):
    body = recommend_with(engineering_db(make_db), HANDS_ON)
    assert body["verdict"]["kind"] != "poor_fit"
    by_id = {item["major_id"]: item for item in body["ranked"]}
    assert by_id["ee"]["interest_label"] == "high"
    assert by_id["ee"]["interest_fit"] > by_id["cs"]["interest_fit"]


def test_a_flat_profile_has_no_preference_so_no_labels_and_no_poor_fit(make_db):
    body = recommend_with(engineering_db(make_db), FLAT)
    assert body["verdict"]["kind"] != "poor_fit"
    assert all(item["interest_fit"] is None and item["interest_label"] is None for item in body["ranked"])


def test_with_interest_weight_zero_the_fit_is_not_judged(make_db):
    body = recommend_with(engineering_db(make_db), ARTISTIC_SOCIAL, weights={"income": 1, "interest": 0})
    assert body["verdict"]["kind"] != "poor_fit"
    assert all(item["interest_label"] is None for item in body["ranked"])


def test_without_the_test_there_is_no_fit_information(make_db):
    body = recommend_with(engineering_db(make_db), None, weights={"income": 1})
    assert all(item["interest_fit"] is None for item in body["ranked"])


def test_majors_without_a_full_profile_cannot_be_judged_so_no_poor_fit_claim(make_db):
    db = make_db(majors=[{"id": "ee"}, {"id": "cs"}], metrics=[{"major_id": "ee", "metric": "income"}, {"major_id": "cs", "metric": "income"}], profiles=[ENGINEERING[0]])
    body = recommend_with(db, ARTISTIC_SOCIAL)
    assert body["verdict"]["kind"] != "poor_fit"
