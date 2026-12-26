"""Core data models and constants for the konkur advisor scoring core."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Market = Literal["iran", "abroad"]
Confidence = Literal["high", "medium", "low"]

# How much a data point's contribution is scaled by its confidence level.
CONFIDENCE_FACTOR: dict[Confidence, float] = {
    "high": 1.0,
    "medium": 0.8,
    "low": 0.5,
}

# True: a higher value is better for the student. False: a lower value is better.
# "difficulty" is deliberately absent: its direction comes from the user's
# answer to "do you want a challenging major?" (UserInput.wants_challenge).
HIGHER_IS_BETTER: dict[str, bool] = {
    "income": True,
    "demand": True,
    "job_security": True,
    "migration": True,
    "unemployment": False,
    "duration": False,
}


@dataclass(frozen=True)
class Metric:
    value: float
    source: str
    date: str  # ISO date, e.g. "2026-01-01"
    confidence: Confidence


@dataclass(frozen=True)
class Major:
    id: str
    name_fa: str
    holland_code: str  # e.g. "IRC"
    cutoff_rank: int
    metrics: dict[Market, dict[str, Metric]]
    # Full interest profile (letter -> 0..1) if known; otherwise matching falls back on holland_code.
    profile: dict[str, float] | None = None
    # How much the major's occupations need each subject area (item -> 0..1), if known.
    knowledge: dict[str, float] | None = None


@dataclass(frozen=True)
class UserInput:
    weights: dict[str, float]  # key "interest" is the interest-test weight
    riasec: dict[str, float]  # letters R, I, A, S, E, C with values 0..1
    rank: int
    market: Market
    wants_challenge: bool
    # How much the student likes each subject area (item -> 0..1), if they rated them.
    subjects: dict[str, float] | None = None


@dataclass(frozen=True)
class RankedMajor:
    major_id: str
    position: int
    score: float
    reachable: bool
    confidence: Confidence
    contributions: dict[str, float]
    missing_metrics: list[str]


@dataclass(frozen=True)
class ScoringResult:
    ranked: list[RankedMajor]
    close_call: bool


@dataclass(frozen=True)
class StabilityReport:
    top_share: float
    fragile: bool
