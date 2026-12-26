"""Weighted scoring and ranking of majors for one user."""
from __future__ import annotations

from konkur.interest import profile_similarity, riasec_similarity, shape_similarity
from konkur.models import (
    CONFIDENCE_FACTOR,
    HIGHER_IS_BETTER,
    Confidence,
    Major,
    RankedMajor,
    ScoringResult,
    UserInput,
)
from konkur.normalize import normalize_metric, normalize_weights
from konkur.reachability import is_reachable

# Two top reachable majors closer than this are reported as a "close call".
CLOSE_CALL_GAP = 0.03

_CONFIDENCE_BEST_TO_WORST: tuple[Confidence, ...] = ("high", "medium", "low")


def _worst_confidence(levels: list[Confidence]) -> Confidence:
    """The lowest confidence among the given levels ("high" if there are none)."""
    if not levels:
        return "high"
    return max(levels, key=_CONFIDENCE_BEST_TO_WORST.index)


def _higher_is_better(key: str, user: UserInput) -> bool:
    if key == "difficulty":
        return user.wants_challenge
    if key in HIGHER_IS_BETTER:
        return HIGHER_IS_BETTER[key]
    raise ValueError(f"unknown metric: {key!r}")


def _interest_similarity(user: UserInput, major: Major) -> float:
    if major.profile is not None:
        return profile_similarity(user.riasec, major.profile)
    return riasec_similarity(user.riasec, major.holland_code)


def score_majors(majors: list[Major], user: UserInput) -> ScoringResult:
    """Score and rank majors for a user.

    The score is the sum of per-metric contributions:
    weight * confidence factor * normalized value (interest uses the RIASEC similarity, also normalized).
    Reachable majors come first; ties are ordered by id so the result is deterministic.
    """
    if not majors:
        return ScoringResult(ranked=[], close_call=False)

    weights = normalize_weights(user.weights)

    normalized: dict[str, dict[str, float]] = {}
    for key in weights:
        if key in ("interest", "subject"):
            continue
        values = {
            major.id: major.metrics.get(user.market, {})[key].value
            for major in majors
            if key in major.metrics.get(user.market, {})
        }
        normalized[key] = normalize_metric(values, _higher_is_better(key, user))

    # Interest similarity. With full profiles it already spans 0..1 and keeps the strength of the
    # student's preference (a flat profile gives 0.5 for everyone), so it is used as it is. The
    # 3-letter-code similarity has a narrow natural range, so it is stretched across the majors
    # like every market metric (otherwise it loses against seven full-range metrics).
    interest_scores: dict[str, float] = {}
    if "interest" in weights:
        raw = {major.id: _interest_similarity(user, major) for major in majors}
        if any(major.profile is None for major in majors):
            interest_scores = normalize_metric(raw, True)
        else:
            interest_scores = raw

    # Subject affinity: the student's ratings against what each major's occupations need. A major
    # without knowledge data for the rated areas has no score (it is flagged, never guessed).
    subject_scores: dict[str, float | None] = {}
    if "subject" in weights:
        rated = list(user.subjects) if user.subjects else []
        for major in majors:
            if user.subjects and major.knowledge is not None and all(key in major.knowledge for key in rated):
                subject_scores[major.id] = shape_similarity(user.subjects, major.knowledge, rated)
            else:
                subject_scores[major.id] = None

    rows = []
    for major in majors:
        market_metrics = major.metrics.get(user.market, {})
        contributions: dict[str, float] = {}
        missing: list[str] = []
        levels: list[Confidence] = []
        for key, weight in weights.items():
            if key == "interest":
                contributions[key] = weight * interest_scores[major.id]
            elif key == "subject":
                if subject_scores.get(major.id) is None:
                    contributions[key] = 0.0
                    missing.append(key)
                    levels.append("low")
                else:
                    contributions[key] = weight * subject_scores[major.id]
            elif key in market_metrics:
                metric = market_metrics[key]
                factor = CONFIDENCE_FACTOR[metric.confidence]
                contributions[key] = weight * factor * normalized[key][major.id]
                levels.append(metric.confidence)
            else:
                contributions[key] = 0.0
                missing.append(key)
                levels.append("low")
        rows.append(
            {
                "id": major.id,
                "score": sum(contributions.values()),
                "reachable": is_reachable(user.rank, major.cutoff_rank),
                "confidence": _worst_confidence(levels),
                "contributions": contributions,
                "missing": missing,
            }
        )

    rows.sort(key=lambda row: (not row["reachable"], -row["score"], row["id"]))

    ranked = [
        RankedMajor(
            major_id=row["id"],
            position=position,
            score=row["score"],
            reachable=row["reachable"],
            confidence=row["confidence"],
            contributions=row["contributions"],
            missing_metrics=row["missing"],
        )
        for position, row in enumerate(rows, start=1)
    ]

    reachable = [item for item in ranked if item.reachable]
    close_call = len(reachable) >= 2 and (reachable[0].score - reachable[1].score) < CLOSE_CALL_GAP
    return ScoringResult(ranked=ranked, close_call=close_call)
