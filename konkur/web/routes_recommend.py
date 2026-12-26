"""POST /api/recommend and POST /api/weights/rebalance.

All scoring is done by the core (konkur.scoring, konkur.weights, konkur.stability);
this module only validates input, calls it and shapes the answer. Nothing a user
sends is stored or logged.
"""
from __future__ import annotations

import sqlite3
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field

from konkur.data.repository import load_majors
from konkur.interest import profile_similarity, shape_similarity
from konkur.models import HIGHER_IS_BETTER, UserInput
from konkur.scoring import CLOSE_CALL_GAP, score_majors
from konkur.stability import rank_stability
from konkur.weights import rebalance, resolve_weights
from konkur.web.subject_quiz import validate_subjects
from konkur.web.extras import load_admissions, load_jobs, shape_universities
from konkur.web.messages import (
    CLOSE_CALL_NOTE,
    DISCLAIMER,
    FRAGILE_NOTE,
    NO_DATA_MESSAGE,
    NONE_REACHABLE_NOTE,
    NO_RIASEC_NOTE,
    NO_SUBJECTS_NOTE,
    POOR_FIT_NOTE,
    missing_metric_note,
)

ALLOWED_WEIGHT_KEYS = frozenset(HIGHER_IS_BETTER) | {"difficulty", "interest", "subject"}
ZERO_RIASEC = {letter: 0.0 for letter in "RIASEC"}
WHY_COUNT = 3  # how many top contributions are listed as the "why" of a major
NOTES_FOR_TOP = 3  # missing-data notes are written for this many top majors
FIT_HIGH = 0.75  # interest fit at or above this is "high"
FIT_MEDIUM = 0.55  # ... at or above this is "medium", below is "low"
POOR_FIT_BELOW = 0.45  # if even the best reachable major fits below this, none of them suits the student
MIN_PREFERENCE_SPREAD = 0.05  # a user profile flatter than this has no real preference


def _fit_label(fit: float | None) -> str | None:
    if fit is None:
        return None
    return "high" if fit >= FIT_HIGH else "medium" if fit >= FIT_MEDIUM else "low"


class RebalanceRequest(BaseModel):
    weights: dict[str, float]
    key: str
    value: float


class RecommendRequest(BaseModel):
    weights: dict[str, float]
    riasec: dict[str, float] | None = None
    subjects: dict[str, float] | None = None
    rank: int = Field(ge=1)
    market: Literal["iran", "abroad"]
    wants_challenge: bool


def _check_inputs(request: RecommendRequest) -> None:
    unknown = sorted(set(request.weights) - ALLOWED_WEIGHT_KEYS)
    if unknown:
        raise ValueError(f"unknown weight keys: {unknown}")
    if request.subjects is not None:
        validate_subjects(request.subjects)
    if request.riasec is not None:
        if set(request.riasec) != set("RIASEC"):
            raise ValueError("riasec must contain exactly the letters R, I, A, S, E, C")
        if any(not 0 <= value <= 1 for value in request.riasec.values()):
            raise ValueError("riasec values must be between 0 and 1")


def _verdict(result, stability, fits: dict[str, float | None] | None = None) -> dict:
    """What the tool dares to say about the top of the list, never more than the data supports.

    - none:    nothing is reachable with the user's rank (no pick)
    - poor_fit: the student has clear interests and even the best reachable major fits them badly
               (no pick: the tool only covers the math/engineering track)
    - close:   the top reachable majors are almost tied (up to 3 are named, none is "the" answer)
    - fragile: the top major changes when the weights move a little (the top two are named)
    - clear:   one major is clearly first
    """
    reachable = [item for item in result.ranked if item.reachable]
    if not reachable:
        return {"kind": "none", "picks": [], "low_confidence": False}
    top = reachable[0]
    if fits:
        reachable_fits = [fits.get(item.major_id) for item in reachable]
        if all(fit is not None for fit in reachable_fits) and max(reachable_fits) < POOR_FIT_BELOW:
            return {"kind": "poor_fit", "picks": [], "low_confidence": False}
    if result.close_call:
        kind = "close"
        picks = [item for item in reachable if top.score - item.score < CLOSE_CALL_GAP][:3]
    elif stability.fragile and len(reachable) > 1:
        kind = "fragile"
        picks = reachable[:2]
    else:
        kind = "clear"
        picks = [top]
    return {"kind": kind, "picks": [item.major_id for item in picks], "low_confidence": top.confidence == "low"}


def register(app: FastAPI) -> None:
    get_conn = app.state.get_conn

    @app.post("/api/weights/rebalance")
    def rebalance_weights(request: RebalanceRequest) -> dict:
        try:
            weights = rebalance(request.weights, request.key, request.value)
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
        return {"demo": app.state.demo, "weights": weights}

    @app.post("/api/recommend")
    def recommend(request: RecommendRequest, conn: sqlite3.Connection = Depends(get_conn)) -> dict:
        try:
            _check_inputs(request)
            weights = resolve_weights(request.weights, has_riasec=request.riasec is not None, has_subjects=request.subjects is not None)
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error

        try:
            majors = load_majors(conn, app.state.today)
        except ValueError as error:
            # A data problem (e.g. a major without a cutoff rank), not a user error.
            raise HTTPException(status_code=503, detail=str(error)) from error

        notes: list[str] = []
        if request.riasec is None and request.weights.get("interest", 0) > 0:
            notes.append(NO_RIASEC_NOTE)
        if request.subjects is None and request.weights.get("subject", 0) > 0:
            notes.append(NO_SUBJECTS_NOTE)

        if not majors:
            return {
                "demo": app.state.demo,
                "weights_used": weights,
                "ranked": [],
                "close_call": False,
                "stability": {"top_share": 1.0, "fragile": False},
                "verdict": {"kind": "none", "picks": [], "low_confidence": False},
                "notes": [NO_DATA_MESSAGE, *notes, DISCLAIMER],
            }

        user = UserInput(
            weights=weights,
            riasec=request.riasec or ZERO_RIASEC,
            rank=request.rank,
            market=request.market,
            wants_challenge=request.wants_challenge,
            subjects=request.subjects,
        )
        try:
            result = score_majors(majors, user)
            stability = rank_stability(majors, user)
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error

        # How well each major's interest profile matches the student's (None when it cannot be judged).
        fits: dict[str, float | None] = {}
        has_preference = (
            request.riasec is not None
            and weights.get("interest", 0) > 0
            and max(request.riasec.values()) - min(request.riasec.values()) >= MIN_PREFERENCE_SPREAD
        )
        for major in majors:
            fits[major.id] = (
                profile_similarity(request.riasec, major.profile)
                if has_preference and major.profile is not None
                else None
            )
        has_subject_preference = (
            request.subjects is not None
            and weights.get("subject", 0) > 0
            and max(request.subjects.values()) - min(request.subjects.values()) >= MIN_PREFERENCE_SPREAD
        )
        subject_fits: dict[str, float | None] = {}
        for major in majors:
            subject_fits[major.id] = (
                shape_similarity(request.subjects, major.knowledge, list(request.subjects))
                if has_subject_preference and major.knowledge is not None
                and all(area in major.knowledge for area in request.subjects)
                else None
            )
        names = {major.id: major.name_fa for major in majors}
        jobs = load_jobs(conn)
        admissions = load_admissions(conn, app.state.today)
        ranked = []
        for item in result.ranked:
            top_contributions = sorted(
                ((metric, value) for metric, value in item.contributions.items() if value > 0),
                key=lambda pair: pair[1],
                reverse=True,
            )[:WHY_COUNT]
            ranked.append(
                {
                    "major_id": item.major_id,
                    "name_fa": names[item.major_id],
                    "position": item.position,
                    "score": item.score,
                    "reachable": item.reachable,
                    "confidence": item.confidence,
                    "contributions": item.contributions,
                    "missing_metrics": item.missing_metrics,
                    "why": [{"metric": metric, "contribution": value} for metric, value in top_contributions],
                    "interest_fit": fits.get(item.major_id),
                    "interest_label": _fit_label(fits.get(item.major_id)),
                    "subject_fit": subject_fits.get(item.major_id),
                    "subject_label": _fit_label(subject_fits.get(item.major_id)),
                    "jobs": jobs.get(item.major_id, []),
                    "universities": shape_universities(admissions.get(item.major_id, []), request.rank),
                }
            )

        verdict = _verdict(result, stability, fits)
        if verdict["kind"] == "none":
            notes.append(NONE_REACHABLE_NOTE)
        if verdict["kind"] == "poor_fit":
            notes.append(POOR_FIT_NOTE)
        if result.close_call:
            notes.append(CLOSE_CALL_NOTE)
        if stability.fragile:
            notes.append(FRAGILE_NOTE)
        for item in result.ranked[:NOTES_FOR_TOP]:
            for metric in item.missing_metrics:
                notes.append(missing_metric_note(names[item.major_id], metric))
        notes.append(DISCLAIMER)

        return {
            "demo": app.state.demo,
            "weights_used": weights,
            "ranked": ranked,
            "close_call": result.close_call,
            "stability": {"top_share": stability.top_share, "fragile": stability.fragile},
            "verdict": verdict,
            "notes": notes,
        }
