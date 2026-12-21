"""Numeric helpers for scores.

Scores are rounded half-up to two decimals (decision Q2) so that neither the
leaderboard nor a saved run ever shows values like ``0.30000000000000004``.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

#: Number of decimal places kept for points.
SCORE_DIGITS = 2
_QUANTUM = Decimal(1).scaleb(-SCORE_DIGITS)  # 0.01


def round_score(value: float) -> float:
    """Round a point value half-up to :data:`SCORE_DIGITS` decimals."""
    return float(Decimal(str(float(value))).quantize(_QUANTUM, rounding=ROUND_HALF_UP))
