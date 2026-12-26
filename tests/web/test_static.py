import re
from datetime import date

from fastapi.testclient import TestClient

from konkur.web.app import STATIC_DIR, create_app

TODAY = date(2026, 10, 22)
FRONTEND_FILES = ("index.html", "app.js")


def client_for(db):
    return TestClient(create_app(db, today=TODAY))


def test_root_serves_the_frontend(make_db):
    response = client_for(make_db()).get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "رهیاب" in response.text


def test_static_assets_are_served(make_db):
    client = client_for(make_db())
    script = client.get("/static/app.js")
    assert script.status_code == 200
    font = client.get("/static/fonts/Vazirmatn-wght.woff2")
    assert font.status_code == 200
    assert len(font.content) > 10_000


def test_unknown_api_path_is_a_json_404_not_the_frontend(make_db):
    response = client_for(make_db()).get("/api/nope")
    assert response.status_code == 404
    assert "detail" in response.json()


def test_frontend_loads_nothing_from_other_servers():
    for name in FRONTEND_FILES:
        text = (STATIC_DIR / name).read_text(encoding="utf-8")
        assert "http://" not in text and "https://" not in text, name
        assert not re.search(r"(?:src|href|action)\s*=\s*[\"']\s*//", text), name
        assert "@import" not in text, name


def test_frontend_only_calls_endpoints_the_api_really_has(make_db):
    # the allowed endpoints are read from the real app, so this cannot go stale when a route is added
    app = create_app(make_db(), today=TODAY)
    api_paths = {route.path for route in app.routes}
    script = (STATIC_DIR / "app.js").read_text(encoding="utf-8")
    used = set(re.findall(r"['\"`](/api/[a-z\-/]+)", script))
    assert used, "the frontend should call the API"
    assert used <= api_paths, used - api_paths
    assert "/api/subject-quiz" in used


def test_fonts_are_self_hosted():
    html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
    assert "/static/fonts/Vazirmatn-wght.woff2" in html
    for name in ("Vazirmatn-wght.woff2", "lalezar-arabic.woff2", "lalezar-latin.woff2"):
        assert (STATIC_DIR / "fonts" / name).is_file(), name
