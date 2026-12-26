"""GET /api/subject-quiz (stateless: nothing is stored)."""
from __future__ import annotations

from fastapi import FastAPI

from konkur.web.subject_quiz import SCALE, SUBJECT_AREAS


def register(app: FastAPI) -> None:
    @app.get("/api/subject-quiz")
    def get_subject_quiz() -> dict:
        return {
            "demo": app.state.demo,
            "scale": SCALE,
            "areas": [{"id": area_id, "label": label, "hint": hint} for area_id, label, hint in SUBJECT_AREAS],
        }
