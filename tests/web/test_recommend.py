from datetime import date

import pytest
from fastapi.testclient import TestClient

from konkur.web.app import create_app
from konkur.web.messages import DISCLAIMER, METRIC_LABELS, NONE_REACHABLE_NOTE, NO_DATA_MESSAGE

TODAY = date(2026, 10, 22)
ZERO = {letter: 0.0 for letter in "RIASEC"}


def client_for(db):
    return TestClient(create_app(db, today=TODAY))


def payload(**overrides):
    body = {"weights": {"income": 1}, "riasec": None, "rank": 100, "market": "iran", "wants_challenge": True}
    body.update(overrides)
    return body


def rows(major_id, **values):
    return [{"major_id": major_id, "market": "iran", "metric": name, "value": value} for name, value in values.items()]


def two_majors_db(make_db):
    return make_db(
        majors=[{"id": "a", "name_fa": "الف"}, {"id": "b", "name_fa": "ب"}],
        metrics=rows("a", income=5.0) + rows("b", income=9.0),
    )


def recommend(db, **overrides):
    return client_for(db).post("/api/recommend", json=payload(**overrides))


# ---------- /api/weights/rebalance ----------

def test_rebalance_keeps_sum_one(make_db):
    response = client_for(make_db()).post(
        "/api/weights/rebalance",
        json={"weights": {"a": 0.5, "b": 0.25, "c": 0.25}, "key": "a", "value": 0.8},
    )
    assert response.status_code == 200
    weights = response.json()["weights"]
    assert weights == pytest.approx({"a": 0.8, "b": 0.1, "c": 0.1})
    assert sum(weights.values()) == pytest.approx(1.0)


@pytest.mark.parametrize("key,value", [("zzz", 0.5), ("a", 1.2), ("a", -0.1)])
def test_rebalance_bad_input_is_422(make_db, key, value):
    response = client_for(make_db()).post(
        "/api/weights/rebalance", json={"weights": {"a": 0.5, "b": 0.5}, "key": key, "value": value}
    )
    assert response.status_code == 422


# ---------- /api/recommend ----------

def test_recommend_ranks_with_explanations(make_db):
    response = recommend(two_majors_db(make_db))
    assert response.status_code == 200
    body = response.json()
    assert body["demo"] is False
    assert [item["major_id"] for item in body["ranked"]] == ["b", "a"]
    assert [item["position"] for item in body["ranked"]] == [1, 2]
    top = body["ranked"][0]
    assert top["name_fa"] == "ب"
    assert top["reachable"] is True
    assert top["why"][0]["metric"] == "income"
    assert top["why"][0]["contribution"] > 0
    assert body["weights_used"] == pytest.approx({"income": 1.0})
    assert set(body["stability"]) == {"top_share", "fragile"}
    assert DISCLAIMER in body["notes"]


def test_recommend_without_riasec_zeroes_interest_and_says_so(make_db):
    body = recommend(two_majors_db(make_db), weights={"interest": 1, "income": 1}).json()
    assert body["weights_used"]["interest"] == 0.0
    assert body["weights_used"]["income"] == pytest.approx(1.0)
    assert any("رغبت" in note for note in body["notes"])


def test_recommend_with_riasec_uses_interest(make_db):
    db = make_db(majors=[{"id": "a", "holland_code": "IRC"}, {"id": "b", "holland_code": "SEA"}])
    body = recommend(db, weights={"interest": 1}, riasec={**ZERO, "I": 1.0}).json()
    assert body["ranked"][0]["major_id"] == "a"
    assert body["ranked"][0]["score"] == pytest.approx(1.0)  # interest is normalized across majors
    assert body["ranked"][1]["score"] == pytest.approx(0.0)


def test_correlated_weights_are_damped_in_weights_used(make_db):
    metrics = []
    for major_id, base in (("a", 1.0), ("b", 2.0)):
        metrics += rows(major_id, unemployment=base, demand=base, income=base)
    db = make_db(majors=[{"id": "a"}, {"id": "b"}], metrics=metrics)
    used = recommend(db, weights={"unemployment": 1, "demand": 1, "income": 1}).json()["weights_used"]
    assert used["income"] == pytest.approx(0.41421, abs=1e-4)
    assert used["unemployment"] == pytest.approx(0.29289, abs=1e-4)
    assert used["unemployment"] < used["income"]


def test_difficulty_follows_wants_challenge(make_db):
    db = make_db(
        majors=[{"id": "easy"}, {"id": "hard"}],
        metrics=rows("easy", difficulty=20.0) + rows("hard", difficulty=80.0),
    )
    wants = recommend(db, weights={"difficulty": 1}, wants_challenge=True).json()
    avoids = recommend(db, weights={"difficulty": 1}, wants_challenge=False).json()
    assert wants["ranked"][0]["major_id"] == "hard"
    assert avoids["ranked"][0]["major_id"] == "easy"


def test_unreachable_major_is_labelled_not_dropped(make_db):
    db = make_db(
        majors=[{"id": "a", "cutoff_rank": 50}, {"id": "b", "cutoff_rank": 5000}],
        metrics=rows("a", income=200.0) + rows("b", income=100.0),
    )
    items = {item["major_id"]: item for item in recommend(db, rank=1000).json()["ranked"]}
    assert set(items) == {"a", "b"}
    assert items["a"]["reachable"] is False
    assert items["b"]["reachable"] is True
    assert items["b"]["position"] == 1
    assert items["a"]["position"] == 2


def test_close_call_is_reported(make_db):
    db = make_db(
        majors=[{"id": "a"}, {"id": "b"}, {"id": "c"}],
        metrics=rows("a", income=0.0) + rows("b", income=99.0) + rows("c", income=100.0),
    )
    body = recommend(db).json()
    assert body["close_call"] is True
    assert any("نزدیک" in note for note in body["notes"])


def test_no_close_call_when_gap_is_large(make_db):
    db = make_db(
        majors=[{"id": "a"}, {"id": "b"}, {"id": "c"}],
        metrics=rows("a", income=0.0) + rows("b", income=50.0) + rows("c", income=100.0),
    )
    body = recommend(db).json()
    assert body["close_call"] is False
    assert not any("نزدیک" in note for note in body["notes"])


def test_fragile_top_choice_is_reported(make_db):
    db = make_db(
        majors=[{"id": "a"}, {"id": "b"}],
        metrics=rows("a", income=200.0, migration=0.0) + rows("b", income=0.0, migration=100.0),
    )
    body = recommend(db, weights={"income": 0.5, "migration": 0.5}).json()
    assert body["stability"]["fragile"] is True
    assert body["stability"]["top_share"] == pytest.approx(0.5)
    assert any("شکننده" in note for note in body["notes"])


def test_missing_metric_note_names_the_major_and_metric(make_db):
    db = make_db(
        majors=[{"id": "a", "name_fa": "الف"}, {"id": "b", "name_fa": "ب"}],
        metrics=rows("a", income=5.0, migration=10.0) + rows("b", income=9.0),
    )
    body = recommend(db, weights={"income": 0.5, "migration": 0.5}).json()
    missing_note = [n for n in body["notes"] if "«ب»" in n and METRIC_LABELS["migration"] in n]
    assert missing_note
    item_b = next(item for item in body["ranked"] if item["major_id"] == "b")
    assert item_b["missing_metrics"] == ["migration"]
    assert item_b["confidence"] == "low"


def test_empty_database_gives_honest_empty_result(make_db):
    response = recommend(make_db())
    assert response.status_code == 200
    body = response.json()
    assert body["ranked"] == []
    assert NO_DATA_MESSAGE in body["notes"]
    assert DISCLAIMER in body["notes"]


@pytest.mark.parametrize(
    "overrides",
    [
        {"rank": 0},
        {"rank": -5},
        {"weights": {"income": 0}},
        {"weights": {"income": -1, "demand": 2}},
        {"weights": {"magic": 1}},
        {"market": "mars"},
        {"riasec": {**ZERO, "I": 1.5}},
        {"riasec": {"R": 1.0}},
    ],
)
def test_invalid_inputs_are_422_not_500(make_db, overrides):
    assert recommend(two_majors_db(make_db), **overrides).status_code == 422


def test_missing_rank_is_422(make_db):
    body = payload()
    del body["rank"]
    assert client_for(two_majors_db(make_db)).post("/api/recommend", json=body).status_code == 422


def test_invalid_input_is_422_even_with_empty_database(make_db):
    assert recommend(make_db(), weights={"income": 0}).status_code == 422


def test_major_without_cutoff_is_a_503_data_error(make_db):
    db = make_db(majors=[{"id": "a", "cutoff_rank": None}], metrics=rows("a", income=5.0))
    response = recommend(db)
    assert response.status_code == 503
    assert "a" in response.json()["detail"]


def test_requests_never_modify_the_database(make_db):
    db = two_majors_db(make_db)
    before = db.read_bytes()
    client = client_for(db)
    client.post("/api/recommend", json=payload())
    client.post("/api/recommend", json=payload(weights={"income": 0}))
    client.post("/api/weights/rebalance", json={"weights": {"a": 0.5, "b": 0.5}, "key": "a", "value": 0.3})
    client.get("/api/majors")
    client.get("/api/interest-test")
    assert db.read_bytes() == before


# ---------- verdict: what the tool dares to recommend ----------

def test_verdict_is_clear_when_one_major_is_clearly_first(make_db):
    verdict = recommend(two_majors_db(make_db)).json()["verdict"]
    assert verdict["kind"] == "clear"
    assert verdict["picks"] == ["b"]


def test_verdict_names_the_tied_majors_when_the_result_is_close(make_db):
    db = make_db(
        majors=[{"id": "a"}, {"id": "b"}, {"id": "c"}],
        metrics=rows("a", income=0.0) + rows("b", income=99.0) + rows("c", income=100.0),
    )
    verdict = recommend(db).json()["verdict"]
    assert verdict["kind"] == "close"
    assert verdict["picks"] == ["c", "b"]


def test_verdict_is_fragile_when_small_weight_changes_flip_the_top(make_db):
    # scores differ by 0.032 (not a close call) but a 20% change of one weight flips the winner
    db = make_db(
        majors=[{"id": "a"}, {"id": "b"}],
        metrics=rows("a", income=200.0, migration=0.0) + rows("b", income=0.0, migration=100.0),
    )
    body = recommend(db, weights={"income": 0.52, "migration": 0.48}).json()
    assert body["close_call"] is False
    assert body["stability"]["fragile"] is True
    assert body["verdict"]["kind"] == "fragile"
    assert body["verdict"]["picks"] == ["a", "b"]


def test_verdict_is_none_when_nothing_is_reachable(make_db):
    db = make_db(
        majors=[{"id": "a", "cutoff_rank": 50}, {"id": "b", "cutoff_rank": 60}],
        metrics=rows("a", income=200.0) + rows("b", income=100.0),
    )
    body = recommend(db, rank=1000).json()
    assert body["verdict"] == {"kind": "none", "picks": [], "low_confidence": False}
    assert NONE_REACHABLE_NOTE in body["notes"]
    assert len(body["ranked"]) == 2  # still listed, just labelled


def test_verdict_is_none_for_empty_database(make_db):
    assert recommend(make_db()).json()["verdict"]["kind"] == "none"


def test_verdict_flags_low_confidence_of_the_top_pick(make_db):
    db = make_db(
        majors=[{"id": "a"}, {"id": "b"}],
        metrics=[
            {"major_id": "a", "metric": "income", "value": 5.0, "confidence": "low", "source_type": "estimate", "source_url": None},
            {"major_id": "b", "metric": "income", "value": 1.0},
        ],
    )
    verdict = recommend(db).json()["verdict"]
    assert verdict["picks"] == ["a"]
    assert verdict["low_confidence"] is True
