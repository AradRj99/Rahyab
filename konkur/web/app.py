"""FastAPI app: read-only access to the verified database.

The site never writes to the database and never stores anything a user sends.
"""
from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from datetime import date
from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from konkur.web.demo_data import DEMO_PREFIX
from konkur.web.messages import DEMO_MESSAGE, HAS_DATA_MESSAGE, NO_DATA_MESSAGE
from konkur.web.routes_interest import register as register_interest
from konkur.web.routes_majors import register as register_majors
from konkur.web.routes_recommend import register as register_recommend
from konkur.web.routes_subjects import register as register_subjects
try:  # video needs optional libraries; without them the rest of the site still works
    from konkur.web.routes_video import register as register_video
except ImportError:
    register_video = None


STATIC_DIR = Path(__file__).parent / "static"


def open_read_only(db_path: str | Path) -> sqlite3.Connection:
    """Open the database read-only. Raises a clear error if it is missing or has no tables."""
    path = Path(db_path)
    if not path.is_file():
        raise FileNotFoundError(
            f"database file not found: {path}. Build it with: "
            "python -m konkur.data import --majors data/majors.csv --metrics data/metrics.csv --db data/konkur.db"
        )
    # check_same_thread=False: FastAPI may use the connection from a different worker thread.
    conn = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    tables = {row["name"] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    if not {"majors", "metrics"} <= tables:
        conn.close()
        raise RuntimeError(f"database {path} has no majors/metrics tables; run the data import first")
    return conn


def _has_demo_rows(conn: sqlite3.Connection) -> bool:
    pattern = f"{DEMO_PREFIX}%"
    in_metrics = conn.execute("SELECT COUNT(*) FROM metrics WHERE source LIKE ?", (pattern,)).fetchone()[0]
    in_majors = conn.execute("SELECT COUNT(*) FROM majors WHERE holland_source LIKE ?", (pattern,)).fetchone()[0]
    return in_metrics + in_majors > 0


def create_app(db_path: str | Path, today: date | None = None, demo: bool = False) -> FastAPI:
    path = Path(db_path)
    conn = open_read_only(path)  # fail at startup, not on the first request
    try:
        has_demo_rows = _has_demo_rows(conn)
    finally:
        conn.close()
    if demo and not has_demo_rows:
        raise RuntimeError(
            "demo mode was requested but the database contains no demo data; "
            "refusing to label a real or empty database as demo"
        )
    if has_demo_rows and not demo:
        raise RuntimeError(
            "the database contains demo data but demo mode is off; "
            "start it with --demo so every response is labelled as demo"
        )

    app = FastAPI(title="Konkur Advisor")
    app.state.db_path = path
    app.state.today = today or date.today()
    app.state.demo = demo
    app.state.face_db = []

    def get_conn() -> Iterator[sqlite3.Connection]:
        conn = open_read_only(path)
        try:
            yield conn
        finally:
            conn.close()

    app.state.get_conn = get_conn  # later route modules reuse this dependency

    @app.get("/api/status")
    def status(conn: sqlite3.Connection = Depends(get_conn)) -> dict:
        majors = conn.execute("SELECT COUNT(*) FROM majors").fetchone()[0]
        metric_rows = conn.execute("SELECT COUNT(*) FROM metrics").fetchone()[0]
        return {
            "majors": majors,
            "metric_rows": metric_rows,
            "demo": app.state.demo,
            "as_of": app.state.today.isoformat(),
            "message": DEMO_MESSAGE if app.state.demo else (NO_DATA_MESSAGE if majors == 0 else HAS_DATA_MESSAGE),
        }

    register_majors(app)
    register_interest(app)
    register_recommend(app)
    register_subjects(app)
    if register_video is not None: register_video(app)

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    return app