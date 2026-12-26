"""Interest score: compare a user's RIASEC profile with a major's Holland code or full profile."""
from __future__ import annotations

from math import sqrt

LETTERS = "RIASEC"
POSITION_WEIGHTS = (3, 2, 1)  # first letter of the Holland code matters most


def riasec_similarity(user: dict[str, float], holland_code: str) -> float:
    """Return similarity in 0..1 between user RIASEC scores (each 0..1) and a Holland code."""
    if len(holland_code) != len(POSITION_WEIGHTS):
        raise ValueError(f"Holland code must have {len(POSITION_WEIGHTS)} letters: {holland_code!r}")
    for value in user.values():
        if not 0 <= value <= 1:
            raise ValueError("RIASEC scores must be between 0 and 1")
    total = 0.0
    for letter, weight in zip(holland_code, POSITION_WEIGHTS):
        if letter not in LETTERS:
            raise ValueError(f"unknown RIASEC letter: {letter!r}")
        if letter not in user:
            raise ValueError(f"missing RIASEC score for letter {letter!r}")
        total += weight * user[letter]
    return total / sum(POSITION_WEIGHTS)


PREFERENCE_FULL_STRENGTH = 0.25  # a spread (max - min) of this size or more is a clear preference


def shape_similarity(user: dict[str, float], major: dict[str, float], keys) -> float:
    """How well the *shape* of the user's profile matches the major's profile over `keys`, in 0..1.

    Uses the correlation between the two profiles, so it compares which items are relatively strong,
    not how high both are. Used for the six Holland interests and for subject affinity.
    The result is pulled toward 0.5 when the user's own preferences are weak:
      - a flat user profile (no preference, or "yes" to everything) gives exactly 0.5 for every major;
      - a clear preference (spread >= PREFERENCE_FULL_STRENGTH) uses the full 0..1 range.
    Raises ValueError for a missing key or a value outside 0..1.
    """
    keys = list(keys)
    for name, profile in (("user", user), ("major", major)):
        if any(key not in profile for key in keys):
            raise ValueError(f"{name} profile must contain all of: {', '.join(keys)}")
        if any(not 0 <= profile[key] <= 1 for key in keys):
            raise ValueError(f"{name} profile values must be between 0 and 1")
    u = [user[key] for key in keys]
    m = [major[key] for key in keys]
    strength = min(1.0, (max(u) - min(u)) / PREFERENCE_FULL_STRENGTH)
    mean_u, mean_m = sum(u) / len(u), sum(m) / len(m)
    du = [x - mean_u for x in u]
    dm = [x - mean_m for x in m]
    norm_u, norm_m = sqrt(sum(x * x for x in du)), sqrt(sum(x * x for x in dm))
    if norm_u < 1e-9 or norm_m < 1e-9:
        return 0.5
    correlation = sum(a * b for a, b in zip(du, dm)) / (norm_u * norm_m)
    return 0.5 + 0.5 * strength * correlation


def profile_similarity(user: dict[str, float], major_profile: dict[str, float]) -> float:
    """Shape similarity of two six-letter Holland profiles (a 3-letter code would lose most of it:
    electrical engineering and software both come out as R, I, C, yet differ a lot in R)."""
    return shape_similarity(user, major_profile, LETTERS)
