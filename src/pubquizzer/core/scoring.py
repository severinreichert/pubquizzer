"""Scoring rules and leaderboard (project sheet 5.3, 8).

Automatic scoring always returns a *fraction* within ``0.0`` and ``1.0``;
the points of a question instance (``points * weight``) are applied
separately by :func:`awarded_points`. The host may always override the
automatic result (D4).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from .errors import UnknownQuestionType
from .models import LeaderboardRow, Question, QuizRun
from .question_types import (
    EstimationPayload,
    EstimationScoring,
    FreeTextPayload,
    MultipleChoicePayload,
    Payload,
    ScoringMode,
    SingleChoicePayload,
)
from .rounding import round_score
from .text import normalize, similarity

_EPS = 1e-9

Scorer = Callable[[Payload, Mapping[str, Any]], Mapping[str, float]]

_SCORERS: dict[str, Scorer] = {}


def register_scorer(type_id: str, scorer: Scorer) -> None:
    """Register (or replace) the automatic scorer of a question type.

    Custom question types (5.2) stay pluggable: model + payload in
    :mod:`pubquizzer.core.question_types`, scoring here.
    """
    _SCORERS[type_id] = scorer


def known_scorers() -> tuple[str, ...]:
    return tuple(_SCORERS)


# --------------------------------------------------------------------------
# option based question types
# --------------------------------------------------------------------------
def selected_ids(answer: Any) -> set[str]:
    """Normalise a team's answer to a set of option ids.

    Accepts a single id (``"a"``), a list (``["a", "c"]``) or ``None``.
    """
    if answer is None:
        return set()
    if isinstance(answer, str):
        return {answer}
    return {str(option_id) for option_id in answer}


def score_single_choice_answer(payload: SingleChoicePayload, answer: Any) -> float:
    """Fraction for one selected option id: right or wrong, nothing in between."""
    return 1.0 if selected_ids(answer) == set(payload.correct_ids()) else 0.0


def score_multiple_choice_answer(payload: MultipleChoicePayload, answer: Any) -> float:
    """Fraction for a selected set of option ids.

    ``all_or_nothing`` requires the exact set; ``partial`` computes
    ``(hits - wrong) / number_of_correct`` and never goes below zero.
    """
    selected = selected_ids(answer)
    correct = set(payload.correct)
    if not correct:
        return 0.0
    if payload.scoring is ScoringMode.PARTIAL and len(correct) > 1:
        hits = len(selected & correct)
        wrong = len(selected - correct)
        return max(0.0, min(1.0, (hits - wrong) / len(correct)))
    return 1.0 if selected == correct else 0.0


def _scorer_single_choice(payload: Payload, answers: Mapping[str, Any]) -> dict[str, float]:
    assert isinstance(payload, SingleChoicePayload)
    return {
        team_id: score_single_choice_answer(payload, answer)
        for team_id, answer in answers.items()
    }


def _scorer_multiple_choice(payload: Payload, answers: Mapping[str, Any]) -> dict[str, float]:
    assert isinstance(payload, MultipleChoicePayload)
    return {
        team_id: score_multiple_choice_answer(payload, answer)
        for team_id, answer in answers.items()
    }


# --------------------------------------------------------------------------
# free text
# --------------------------------------------------------------------------
def score_free_text_answer(payload: FreeTextPayload, answer: Any) -> float:
    """Fraction for one written answer.

    Exact match after normalisation gives ``1.0``. If a ``fuzzy_threshold`` is
    configured, the best similarity is returned as partial credit.
    """
    given = str(answer or "").strip()
    if not given or not payload.accepted_answers:
        return 0.0
    options = {
        normalize(
            accepted,
            case_sensitive=payload.case_sensitive,
            ignore_punctuation=payload.ignore_punctuation,
            fold=payload.fold_accents,
        )
        for accepted in payload.accepted_answers
    }
    candidate = normalize(
        given,
        case_sensitive=payload.case_sensitive,
        ignore_punctuation=payload.ignore_punctuation,
        fold=payload.fold_accents,
    )
    if candidate in options:
        return 1.0
    if payload.fuzzy_threshold is None:
        return 0.0
    best = max(similarity(candidate, option) for option in options)
    return best if best >= payload.fuzzy_threshold else 0.0


def _scorer_free_text(payload: Payload, answers: Mapping[str, Any]) -> dict[str, float]:
    assert isinstance(payload, FreeTextPayload)
    return {
        team_id: score_free_text_answer(payload, answer)
        for team_id, answer in answers.items()
    }


# --------------------------------------------------------------------------
# estimation
# --------------------------------------------------------------------------
def score_estimation_answer(payload: EstimationPayload, answer: Any) -> float:
    """Fraction for one numeric guess (tolerance band or linear decay)."""
    if answer is None:
        return 0.0
    guess = float(answer)
    distance = abs(guess - payload.target)
    if payload.scoring is EstimationScoring.LINEAR_DECAY:
        assert payload.decay_distance is not None
        return max(0.0, 1.0 - distance / payload.decay_distance)
    return 1.0 if distance <= payload.absolute_tolerance() + _EPS else 0.0


def closest_wins_fractions(
    payload: EstimationPayload, answers: Mapping[str, Any]
) -> dict[str, float]:
    """Only the closest guess (or a tie) gets full points."""
    distances = {
        team_id: abs(float(answer) - payload.target)
        for team_id, answer in answers.items()
        if answer is not None
    }
    if not distances:
        return {team_id: 0.0 for team_id in answers}
    best = min(distances.values())
    return {
        team_id: (
            1.0
            if team_id in distances and distances[team_id] <= best + _EPS
            else 0.0
        )
        for team_id in answers
    }


def _scorer_estimation(payload: Payload, answers: Mapping[str, Any]) -> dict[str, float]:
    assert isinstance(payload, EstimationPayload)
    if payload.scoring is EstimationScoring.CLOSEST_WINS:
        return closest_wins_fractions(payload, answers)
    return {
        team_id: score_estimation_answer(payload, answer)
        for team_id, answer in answers.items()
    }


register_scorer("single_choice", _scorer_single_choice)
register_scorer("multiple_choice", _scorer_multiple_choice)
register_scorer("free_text", _scorer_free_text)
register_scorer("estimation", _scorer_estimation)


# --------------------------------------------------------------------------
# public helpers
# --------------------------------------------------------------------------
def auto_fractions(question: Question, answers: Mapping[str, Any]) -> dict[str, float]:
    """Automatic scoring suggestion: team id -> fraction (0..1)."""
    scorer = _SCORERS.get(question.type)
    if scorer is None:
        raise UnknownQuestionType(
            f"no automatic scorer registered for question type {question.type!r}"
        )
    return scorer(question.payload, answers)


def clamp_fraction(fraction: float) -> float:
    return max(0.0, min(1.0, float(fraction)))


def awarded_points(question: Question, fraction: float) -> float:
    """Turn a fraction into points using ``points * weight``, rounded half-up (Q2)."""
    return round_score(clamp_fraction(fraction) * question.max_points)


def auto_points(question: Question, answers: Mapping[str, Any]) -> dict[str, float]:
    """Automatic scoring suggestion as points, ready to be entered by the host."""
    fractions = auto_fractions(question, answers)
    return {team_id: awarded_points(question, fraction) for team_id, fraction in fractions.items()}


def leaderboard(run: QuizRun) -> tuple[LeaderboardRow, ...]:
    """Convenience wrapper around :meth:`QuizRun.leaderboard`."""
    return run.leaderboard()
