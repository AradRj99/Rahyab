from datetime import date

import pytest
from fastapi.testclient import TestClient

from konkur.web.app import create_app
from konkur.web.messages import METRIC_LABELS
from konkur.web.subject_quiz import SCALE, SUBJECT_AREAS, SUBJECT_IDS

TODAY = date(2026, 10, 22)
# O*NET 31.0 knowledge importance (0..1) of CS / EE / chemical engineering on the 12 quiz areas
REAL = {'cs': {'2.C.4.a': 0.703, '2.C.4.b': 0.175, '2.C.4.c': 0.087, '2.C.4.d': 0.079, '2.C.3.a': 0.875, '2.C.3.b': 0.564, '2.C.3.c': 0.446, '2.C.3.d': 0.062, '2.C.3.e': 0.13, '2.C.2.a': 0.279, '2.C.1.c': 0.282, '2.C.1.a': 0.436}, 'ee': {'2.C.4.a': 0.742, '2.C.4.b': 0.598, '2.C.4.c': 0.316, '2.C.4.d': 0.076, '2.C.3.a': 0.911, '2.C.3.b': 0.929, '2.C.3.c': 0.799, '2.C.3.d': 0.221, '2.C.3.e': 0.455, '2.C.2.a': 0.492, '2.C.1.c': 0.263, '2.C.1.a': 0.444}, 'chem': {'2.C.4.a': 0.769, '2.C.4.b': 0.687, '2.C.4.c': 0.836, '2.C.4.d': 0.352, '2.C.3.a': 0.6, '2.C.3.b': 0.839, '2.C.3.c': 0.631, '2.C.3.d': 0.369, '2.C.3.e': 0.518, '2.C.2.a': 0.623, '2.C.1.c': 0.364, '2.C.1.a': 0.512}}
FLAT = {area: 0.5 for area in SUBJECT_IDS}


def ratings(**liked):
    """Subject ratings (0..1): the given area ids are loved (1.0), everything else is 0.2."""
    return {area: (1.0 if area in liked.values() else 0.2) for area in SUBJECT_IDS}


CODE_LOVER = ratings(a="2.C.3.a", b="2.C.4.a")  # computers and electronics, mathematics
LAB_LOVER = ratings(a="2.C.4.c", b="2.C.4.b")  # chemistry, physics
HARDWARE_LOVER = ratings(a="2.C.4.b", b="2.C.3.b", c="2.C.3.e", d="2.C.3.c")  # physics, engineering, mechanical, design


def knowledge_rows():
    return [{"major_id": major, "element_id": area, "element_name": area, "value": value}
            for major, values in REAL.items() for area, value in values.items()]


def db(make_db):
    return make_db(
        majors=[{"id": "cs"}, {"id": "ee"}, {"id": "chem"}],
        metrics=[{"major_id": m, "metric": "income", "value": 10.0} for m in REAL],
        knowledge=knowledge_rows(),
    )


def client_for(path):
    return TestClient(create_app(path, today=TODAY))


def recommend(path, subjects, weights=None):
    body = {"weights": weights or {"subject": 1, "income": 0.0001}, "riasec": None, "subjects": subjects,
            "rank": 100, "market": "iran", "wants_challenge": True}
    return client_for(path).post("/api/recommend", json=body)


def test_the_quiz_has_twelve_known_areas_and_a_five_level_scale(make_db):
    body = client_for(make_db()).get("/api/subject-quiz").json()
    assert body["demo"] is False
    assert len(body["areas"]) == 12 == len(SUBJECT_AREAS)
    assert [a["id"] for a in body["areas"]] == SUBJECT_IDS
    assert all(a["label"].strip() and a["hint"].strip() for a in body["areas"])
    assert body["scale"] == SCALE and len(SCALE) == 5


def test_a_student_who_likes_programming_and_math_is_sent_to_cs(make_db):
    body = recommend(db(make_db), CODE_LOVER).json()
    assert body["ranked"][0]["major_id"] == "cs"


def test_a_student_who_likes_chemistry_is_sent_to_chemical_engineering(make_db):
    body = recommend(db(make_db), LAB_LOVER).json()
    assert body["ranked"][0]["major_id"] == "chem"


def test_a_student_who_likes_physics_and_hardware_is_sent_to_ee(make_db):
    body = recommend(db(make_db), HARDWARE_LOVER).json()
    assert body["ranked"][0]["major_id"] == "ee"


def test_subject_fit_labels_and_values_are_returned(make_db):
    body = recommend(db(make_db), CODE_LOVER).json()
    by_id = {item["major_id"]: item for item in body["ranked"]}
    assert by_id["cs"]["subject_fit"] > by_id["ee"]["subject_fit"] > by_id["chem"]["subject_fit"]
    assert by_id["cs"]["subject_label"] == "high"
    # chemical engineers also use maths and computers, so this is not "low", just clearly lower
    assert by_id["chem"]["subject_label"] != "high"
    assert by_id["cs"]["subject_fit"] - by_id["chem"]["subject_fit"] > 0.2


def test_a_chemistry_lover_fits_cs_badly(make_db):
    by_id = {item["major_id"]: item for item in recommend(db(make_db), LAB_LOVER).json()["ranked"]}
    assert by_id["cs"]["subject_label"] == "low"
    assert by_id["chem"]["subject_label"] in ("medium", "high")


def test_a_flat_rating_means_no_preference_so_no_labels(make_db):
    body = recommend(db(make_db), FLAT).json()
    assert all(item["subject_fit"] is None and item["subject_label"] is None for item in body["ranked"])


def test_without_ratings_the_subject_weight_is_zeroed_and_the_student_is_told(make_db):
    body = recommend(db(make_db), None, weights={"subject": 1, "income": 1}).json()
    assert body["weights_used"]["subject"] == 0.0
    assert any(METRIC_LABELS["subject"] in note for note in body["notes"])


def test_a_major_without_knowledge_data_is_flagged_not_guessed(make_db):
    path = make_db(majors=[{"id": "cs"}, {"id": "x"}],
                   metrics=[{"major_id": m, "metric": "income"} for m in ("cs", "x")],
                   knowledge=[r for r in knowledge_rows() if r["major_id"] == "cs"])
    body = recommend(path, CODE_LOVER).json()
    x = next(item for item in body["ranked"] if item["major_id"] == "x")
    assert x["missing_metrics"] == ["subject"] and x["subject_fit"] is None


@pytest.mark.parametrize(
    "subjects",
    [
        {"2.C.4.a": 1.0},                                  # incomplete
        {**FLAT, "2.C.4.a": 1.5},                           # out of range
        {**FLAT, "2.C.4.a": -0.1},
        {**{k: v for k, v in FLAT.items() if k != "2.C.4.a"}, "zzz": 0.5},  # unknown area
    ],
)
def test_invalid_subject_ratings_are_422(make_db, subjects):
    assert recommend(db(make_db), subjects).status_code == 422


def test_majors_endpoint_exposes_the_knowledge_of_the_quiz_areas(make_db):
    majors = {m["id"]: m for m in client_for(db(make_db)).get("/api/majors").json()["majors"]}
    assert set(majors["cs"]["knowledge"]) == set(SUBJECT_IDS)
    assert majors["cs"]["knowledge"]["2.C.3.a"] == pytest.approx(REAL["cs"]["2.C.3.a"])


def test_majors_without_knowledge_show_none(make_db):
    path = make_db(majors=[{"id": "cs"}])
    assert client_for(path).get("/api/majors").json()["majors"][0]["knowledge"] is None


def test_requests_never_modify_the_database(make_db):
    path = db(make_db)
    before = path.read_bytes()
    recommend(path, CODE_LOVER)
    client_for(path).get("/api/subject-quiz")
    assert path.read_bytes() == before
