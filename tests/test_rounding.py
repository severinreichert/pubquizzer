from __future__ import annotations

import pytest

from pubquizzer.core.rounding import SCORE_DIGITS, round_score


def test_quantum_has_two_decimals():
    assert SCORE_DIGITS == 2


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (1.0, 1.0),
        (0.125, 0.13),  # half-up, not banker's rounding
        (2.675, 2.68),
        (0.30000000000000004, 0.3),
        (1.005, 1.01),
        (-0.0, 0.0),
        (1234.5678, 1234.57),
    ],
)
def test_round_score(value, expected):
    assert round_score(value) == expected


def test_round_score_is_idempotent():
    assert round_score(round_score(0.12345)) == round_score(0.12345)
