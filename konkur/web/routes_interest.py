"""GET /api/interest-test and POST /api/interest-test/score (stateless: nothing is stored)."""
from __future__ import annotations

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from konkur.web.interest_test import (
    INTEREST_GROUPS,
    INTEREST_TEST_VALIDATED,
    count_choices,
    raw_shares,
    relative_profile,
)


class ScoreRequest(BaseModel):
    choices: dict[str, str]


def register(app: FastAPI) -> None:
    @app.get("/api/interest-test")
    def get_test() -> dict:
        return {
            "demo": app.state.demo,
            "validated": INTEREST_TEST_VALIDATED,
            "groups": [
                {
                    "id": group["id"],
                    "prompt": group["prompt"],
                    # The letter of each statement is deliberately NOT sent to the user.
                    "items": [{"id": item["id"], "text": item["text"]} for item in group["items"]],
                }
                for group in INTEREST_GROUPS
            ],
        }

    @app.post("/api/interest-test/score")
    def score(request: ScoreRequest) -> dict:
        try:
            counts = count_choices(request.choices)
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
        # "riasec" is the relative profile (radar + matching); "raw" the plain share of choices.
        return {
            "demo": app.state.demo,
            "riasec": relative_profile(counts),
            "raw": raw_shares(counts),
            "answered": sum(counts.values()),
            "validated": INTEREST_TEST_VALIDATED,
        }
