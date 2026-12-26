"""Derive a major's Holland code from the Holland codes of related occupations."""
from __future__ import annotations

from konkur.interest import LETTERS, POSITION_WEIGHTS


def derive_holland_code(occupation_codes: list[str]) -> str:
    """Combine occupations' 3-letter Holland codes into one 3-letter code.

    Each occupation's letters earn 3, 2 and 1 points (first letter counts most).
    Points are summed per letter across occupations and the three highest-scoring
    letters, best first, form the result. Ties are broken by the order of "RIASEC".
    Raises ValueError for an empty list or any malformed code.
    """
    if not occupation_codes:
        raise ValueError("at least one occupation code is required")

    scores = {letter: 0 for letter in LETTERS}
    for code in occupation_codes:
        if len(code) != len(POSITION_WEIGHTS) or len(set(code)) != len(code):
            raise ValueError(f"invalid Holland code: {code!r}")
        if any(letter not in LETTERS for letter in code):
            raise ValueError(f"invalid Holland code (unknown letter): {code!r}")
        for letter, weight in zip(code, POSITION_WEIGHTS):
            scores[letter] += weight

    ranked = sorted(LETTERS, key=lambda letter: (-scores[letter], LETTERS.index(letter)))
    return "".join(ranked[: len(POSITION_WEIGHTS)])
