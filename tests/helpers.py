"""Shared builders for the unit tests."""

from __future__ import annotations

from pubquizzer.core.models import Question, QuizTemplate, Round, RoundTheme, Team
from pubquizzer.core.question_types import (
    EstimationPayload,
    EstimationScoring,
    FreeTextPayload,
    MultipleChoicePayload,
    Option,
    ScoringMode,
    SingleChoicePayload,
)


def _options(names: tuple[str, ...]) -> tuple[Option, ...]:
    return tuple(Option(id=name, text=f"Option {name}") for name in names)


def choice_question(
    qid: str = "q1",
    options: tuple[str, ...] = ("a", "b", "c"),
    correct: str = "a",
    points: float = 1.0,
    weight: float = 1.0,
) -> Question:
    """Single choice question with exactly one correct option."""
    return Question(
        id=qid,
        type="single_choice",
        payload=SingleChoicePayload(options=_options(options), correct=correct),
        prompt="Welche Antwort ist richtig?",
        points=points,
        weight=weight,
    )


def multi_choice_question(
    qid: str = "q4",
    options: tuple[str, ...] = ("a", "b", "c", "d"),
    correct: tuple[str, ...] = ("a", "c"),
    scoring: ScoringMode = ScoringMode.PARTIAL,
    points: float = 1.0,
    weight: float = 1.0,
) -> Question:
    """Multiple choice question: several correct options, partial credit."""
    return Question(
        id=qid,
        type="multiple_choice",
        payload=MultipleChoicePayload(
            options=_options(options), correct=correct, scoring=scoring
        ),
        prompt="Welche Antworten sind richtig?",
        points=points,
        weight=weight,
    )


def free_text_question(
    qid: str = "q2",
    answers: tuple[str, ...] = ("Paris",),
    fuzzy: float | None = None,
    points: float = 1.0,
) -> Question:
    return Question(
        id=qid,
        type="free_text",
        payload=FreeTextPayload(accepted_answers=answers, fuzzy_threshold=fuzzy),
        prompt="Hauptstadt von Frankreich?",
        points=points,
    )


def estimation_question(
    qid: str = "q3",
    target: float = 1000.0,
    tolerance: float = 10.0,
    kind: str = "relative",
    scoring: EstimationScoring = EstimationScoring.TOLERANCE_BAND,
    decay: float | None = None,
    unit: str = "€",
) -> Question:
    return Question(
        id=qid,
        type="estimation",
        payload=EstimationPayload(
            target=target,
            unit=unit,
            tolerance_kind=kind,
            tolerance=tolerance,
            scoring=scoring,
            decay_distance=decay,
        ),
        prompt="Wie viel kostet ein Fass?",
    )


def quiz(*questions: Question, title: str = "Testquiz", quiz_id: str = "quiz-1") -> QuizTemplate:
    """Template with a single round holding all given questions (fixed order)."""
    return QuizTemplate(
        id=quiz_id,
        title=title,
        rounds=(Round(id="r1", title="Round 1", questions=tuple(questions)),),
    )


def teams(count: int = 3) -> tuple[Team, ...]:
    colors = ("#A8D5BA", "#F6C6C0", "#BFD7EA", "#F7E6AD", "#D7C4E3")
    return tuple(
        Team(id=f"t{i + 1}", name=f"Team {i + 1}", color=colors[i % len(colors)])
        for i in range(count)
    )


def theme() -> RoundTheme:
    return RoundTheme(background="#FDF6EC", foreground="#3B3B3B", accent="#A8D5BA")
