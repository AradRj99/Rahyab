"""GET /api/majors: the majors with their sourced metrics and radar profile."""
from __future__ import annotations

import sqlite3
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException

from konkur.data.repository import load_majors
from konkur.web.radar import holland_profile
from konkur.web.subject_quiz import SUBJECT_IDS


def register(app: FastAPI) -> None:
    get_conn = app.state.get_conn

    @app.get("/api/majors")
    def list_majors(
        market: Literal["iran", "abroad"] = "iran",
        conn: sqlite3.Connection = Depends(get_conn),
    ) -> dict:
        try:
            majors = load_majors(conn, app.state.today)
        except ValueError as error:
            # A data problem (e.g. a major without a cutoff rank), not a user error.
            raise HTTPException(status_code=503, detail=str(error)) from error

        return {
            "demo": app.state.demo,
            "market": market,
            "majors": [
                {
                    "id": major.id,
                    "name_fa": major.name_fa,
                    "holland_code": major.holland_code,
                    "profile": major.profile if major.profile is not None else holland_profile(major.holland_code),
                    "profile_kind": "full" if major.profile is not None else "code",
                    "knowledge": (
                        {area: major.knowledge[area] for area in SUBJECT_IDS if area in major.knowledge}
                        if major.knowledge is not None
                        else None
                    ),
                    "cutoff_rank": major.cutoff_rank,
                    "metrics": {
                        name: {
                            "value": metric.value,
                            "source": metric.source,
                            "date": metric.date,
                            "confidence": metric.confidence,
                        }
                        for name, metric in sorted(major.metrics[market].items())
                    },
                }
                for major in majors
            ],
        }
