"""Whether a major is realistically reachable with the user's rank."""
from __future__ import annotations


def is_reachable(user_rank: int, cutoff_rank: int) -> bool:
    """True if the user's rank is at least as good as the major's (approximate) cutoff rank.

    Smaller numbers are better ranks. Raises ValueError unless user_rank is a positive int.
    """
    if isinstance(user_rank, bool) or not isinstance(user_rank, int) or user_rank < 1:
        raise ValueError(f"rank must be a positive integer, got {user_rank!r}")
    return user_rank <= cutoff_rank
