"""Buggy retry backoff calculator."""
from __future__ import annotations


def compute_backoff(attempt: int, base_delay: float = 1.0, max_delay: float = 30.0) -> float:
    # BUG: linear shrinking/unbounded formula instead of capped exponential backoff
    if attempt < 1:
        raise ValueError("attempt must be >= 1")
    return base_delay / attempt
