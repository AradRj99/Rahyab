from datetime import date, timedelta

from fastapi.testclient import TestClient

from konkur.web.app import create_app

TODAY = date(2026, 10, 22)


def client_for(db):
    return TestClient(create_app(db, today=TODAY))


def test_majors_lists_loaded_majors_with_sources(make_db):
    db = make_db(
        majors=[{"id": "ce", "name_fa": "مهندسی کامپیوتر", "holland_code": "IRC", "cutoff_rank": 1000}],
        metrics=[{"major_id": "ce", "market": "iran", "metric": "income", "value": 5.0,
                  "source": "Test Source", "date": "2026-06-01", "confidence": "medium"}],
    )
    response = client_for(db).get("/api/majors")
    assert response.status_code == 200
    body = response.json()
    assert body["demo"] is False
    assert body["market"] == "iran"
    assert len(body["majors"]) == 1
    major = body["majors"][0]
    assert major["id"] == "ce"
    assert major["name_fa"] == "مهندسی کامپیوتر"
    assert major["holland_code"] == "IRC"
    assert major["cutoff_rank"] == 1000
    assert major["profile"]["I"] == 1.0
    assert major["metrics"]["income"] == {
        "value": 5.0, "source": "Test Source", "date": "2026-06-01", "confidence": "medium",
    }


def test_majors_are_filtered_by_market(make_db):
    db = make_db(
        majors=[{"id": "ce"}],
        metrics=[
            {"major_id": "ce", "market": "iran", "metric": "income", "value": 5.0},
            {"major_id": "ce", "market": "abroad", "metric": "income", "value": 50.0},
            {"major_id": "ce", "market": "iran", "metric": "demand", "value": 70.0},
        ],
    )
    client = client_for(db)
    default = client.get("/api/majors").json()["majors"][0]["metrics"]
    abroad = client.get("/api/majors", params={"market": "abroad"}).json()
    assert default["income"]["value"] == 5.0
    assert set(default) == {"income", "demand"}
    assert abroad["market"] == "abroad"
    assert set(abroad["majors"][0]["metrics"]) == {"income"}
    assert abroad["majors"][0]["metrics"]["income"]["value"] == 50.0


def test_majors_empty_database_returns_empty_list_not_error(make_db):
    response = client_for(make_db()).get("/api/majors")
    assert response.status_code == 200
    assert response.json()["majors"] == []


def test_unknown_market_is_422(make_db):
    response = client_for(make_db()).get("/api/majors", params={"market": "mars"})
    assert response.status_code == 422


def test_stale_data_shows_lower_confidence(make_db):
    old = (TODAY - timedelta(days=800)).isoformat()
    db = make_db(
        majors=[{"id": "ce"}],
        metrics=[{"major_id": "ce", "metric": "income", "date": old, "confidence": "medium"}],
    )
    income = client_for(db).get("/api/majors").json()["majors"][0]["metrics"]["income"]
    assert income["confidence"] == "low"
    assert income["date"] == old


def test_major_without_cutoff_is_a_data_error_naming_it(make_db):
    db = make_db(majors=[{"id": "ce", "cutoff_rank": None}])
    response = client_for(db).get("/api/majors")
    assert response.status_code == 503
    assert "ce" in response.json()["detail"]


def test_majors_are_sorted_by_id(make_db):
    db = make_db(majors=[{"id": "b"}, {"id": "a"}])
    ids = [m["id"] for m in client_for(db).get("/api/majors").json()["majors"]]
    assert ids == ["a", "b"]
