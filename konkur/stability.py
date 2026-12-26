"""How stable is the top-ranked major when the user's weights change a little?"""
from __future__ import annotations

from dataclasses import replace

from konkur.models import Major, StabilityReport, UserInput
from konkur.scoring import score_majors


def rank_stability(majors: list[Major], user: UserInput, delta: float = 0.2) -> StabilityReport:
    """Re-score with each weight raised and lowered by delta (others unchanged).

    top_share is the fraction of those variants in which the baseline top major
    stays first. The result is fragile if the top major changes in any variant.
    The procedure is deterministic (no randomness).
    """
    baseline = score_majors(majors, user)
    if not baseline.ranked:
        return StabilityReport(top_share=1.0, fragile=False)

    top_id = baseline.ranked[0].major_id
    same = 0
    total = 0
    for key in user.weights:
        for factor in (1 + delta, 1 - delta):
            weights = {**user.weights, key: user.weights[key] * factor}
            result = score_majors(majors, replace(user, weights=weights))
            total += 1
            if result.ranked[0].major_id == top_id:
                same += 1

    top_share = same / total
    return StabilityReport(top_share=top_share, fragile=top_share < 1.0)
