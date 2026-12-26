"""Radar chart shape for a major, computed from its Holland code (never hand-typed)."""
from __future__ import annotations

from konkur.interest import LETTERS, POSITION_WEIGHTS


def holland_profile(code: str) -> dict[str, float]:
    """Return a value 0..1 for each RIASEC letter.

    The three letters of the code get 3/3, 2/3 and 1/3 (first letter counts most);
    the other three letters are 0. Raises ValueError for a malformed code.
    """
    if len(code) != len(POSITION_WEIGHTS) or len(set(code)) != len(code):
        raise ValueError(f"invalid Holland code: {code!r}")
    if any(letter not in LETTERS for letter in code):
        raise ValueError(f"invalid Holland code (unknown letter): {code!r}")
    profile = {letter: 0.0 for letter in LETTERS}
    top = POSITION_WEIGHTS[0]
    for letter, weight in zip(code, POSITION_WEIGHTS):
        profile[letter] = weight / top
    return profile
