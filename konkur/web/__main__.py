"""Run the site.

    python -m konkur.web --db data/konkur.db     # the real, verified database
    python -m konkur.web --demo                  # synthetic demo data, clearly labelled
"""
from __future__ import annotations

import argparse
import tempfile
from pathlib import Path

from fastapi import FastAPI

from konkur.web.app import create_app
from konkur.web.demo_data import build_demo_db


def make_app(db: str | Path | None, demo: bool) -> FastAPI:
    """Build the app. With demo=True a fresh synthetic database is created in a temp folder."""
    if demo:
        folder = Path(tempfile.mkdtemp(prefix="konkur-demo-"))
        db_path = folder / "demo.db"
        build_demo_db(db_path)
        return create_app(db_path, demo=True)
    if db is None:
        raise ValueError("--db is required unless --demo is given")
    return create_app(db, demo=False)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m konkur.web")
    parser.add_argument("--db", type=Path, help="path to the SQLite database built by python -m konkur.data import")
    parser.add_argument("--demo", action="store_true", help="use clearly-marked synthetic demo data")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)

    try:
        app = make_app(args.db, args.demo)
    except (ValueError, FileNotFoundError, RuntimeError) as error:
        parser.error(str(error))

    import uvicorn

    if args.demo:
        print("DEMO MODE: all data is synthetic. Do not use it for real decisions.")
    print(f"Open http://{args.host}:{args.port} in your browser (Ctrl+C to stop).")
    uvicorn.run(app, host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
