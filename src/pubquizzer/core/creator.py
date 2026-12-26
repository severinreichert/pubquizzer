"""Creator support: editable quiz drafts and all-problems validation (step 3).

Pure logic, no Qt imports (A8/A10). The creator UI edits *drafts*: plain
JSON-shaped dicts that may be temporarily invalid while the user types. Only
when saving, :func:`build_quiz` turns a draft into a strict
:class:`~pubquizzer.core.models.QuizTemplate` and reports **all** problems at
once (D19), so no incomplete quiz ever reaches disk.

Draft shape (same keys as the quiz file, minus ``kind``/``schema_version``)::

    {"id": ..., "title": ..., "author": ..., "description": ...,
     "theme": {...},
     "rounds": [{"id": ..., "title": ..., "duration_seconds": ...,
                 "theme": {...},
                 "questions": [{"id": ..., "type": ..., "prompt": ...,
                                "points": ..., "weight": ..., "notes": ...,
                                "data": {...}}]}]}
"""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

from .errors import PubquizzerError
from .models import Question, QuizTemplate, RoundTheme, new_id
from .question_types import DEFAULT_REGISTRY, QuestionTypeRegistry
from .quiz_io import load_quiz

#: starter payload data per standard question type (valid starting points are
#: not possible because the core payloads validate strictly - the user fills
#: in the blanks and the draft stays invalid until then, D19).
_DEFAULT_QUESTION_DATA: dict[str, dict[str, Any]] = {
    "single_choice": {
        "options": [{"id": "a", "text": ""}, {"id": "b", "text": ""}],
        "correct": "",
    },
    "multiple_choice": {
        "options": [{"id": "a", "text": ""}, {"id": "b", "text": ""}],
        "correct": [],
        "scoring": "partial",
    },
    "free_text": {
        "accepted_answers": [""],
        "scoring": "partial",
    },
    "estimation": {
        "target": 1.0,
        "unit": "",
        "tolerance_kind": "relative",
        "tolerance": 10.0,
        "scoring": "tolerance_band",
    },
}


# --------------------------------------------------------------------------
# draft creation / conversion
# --------------------------------------------------------------------------
def quiz_draft(quiz: QuizTemplate) -> dict[str, Any]:
    """Detached, editable copy of a quiz template as a plain dict."""
    return deepcopy(quiz.to_dict())


def load_draft(path: str | Path, registry: QuestionTypeRegistry | None = None) -> dict[str, Any]:
    """Read a quiz file from disk into an editable draft."""
    return quiz_draft(load_quiz(path, registry or DEFAULT_REGISTRY))


def new_round_draft(title: str = "") -> dict[str, Any]:
    return {
        "id": new_id("r"),
        "title": title,
        "duration_seconds": None,
        "theme": {},
        "questions": [],
    }


def new_question_draft(
    type_id: str, registry: QuestionTypeRegistry | None = None
) -> dict[str, Any]:
    """Blank question draft; unknown types get an empty payload (raw-JSON editor)."""
    registry = registry or DEFAULT_REGISTRY
    registry.get(type_id)  # raises UnknownQuestionType for unknown types
    data = deepcopy(_DEFAULT_QUESTION_DATA.get(type_id, {}))
    return {
        "id": new_id("q"),
        "type": type_id,
        "prompt": "",
        "points": 1.0,
        "weight": 1.0,
        "data": data,
    }


# --------------------------------------------------------------------------
# structure editing (position indexed, so drag & drop can reuse these, D21)
# --------------------------------------------------------------------------
def _move(seq: list[Any], index: int, delta: int) -> bool:
    target = index + delta
    if not (0 <= index < len(seq)) or not (0 <= target < len(seq)):
        return False
    seq[index], seq[target] = seq[target], seq[index]
    return True


def move_question(round_draft: dict[str, Any], index: int, delta: int) -> bool:
    """Move a question within its round; False if the move is impossible."""
    return _move(round_draft.setdefault("questions", []), index, delta)


def move_round(draft: dict[str, Any], index: int, delta: int) -> bool:
    """Move a round within the quiz; False if the move is impossible."""
    return _move(draft.setdefault("rounds", []), index, delta)


def remove_question(round_draft: dict[str, Any], index: int) -> dict[str, Any] | None:
    questions = round_draft.setdefault("questions", [])
    if not (0 <= index < len(questions)):
        return None
    return questions.pop(index)


def remove_round(draft: dict[str, Any], index: int) -> dict[str, Any] | None:
    rounds = draft.setdefault("rounds", [])
    if not (0 <= index < len(rounds)):
        return None
    return rounds.pop(index)


def add_question(round_draft: dict[str, Any], type_id: str,
                 registry: QuestionTypeRegistry | None = None) -> int:
    """Append a blank question of the given type; return its new index."""
    round_draft.setdefault("questions", []).append(new_question_draft(type_id, registry))
    return len(round_draft["questions"]) - 1


def add_round(draft: dict[str, Any], title: str = "") -> int:
    draft.setdefault("rounds", []).append(new_round_draft(title))
    return len(draft["rounds"]) - 1


def duplicate_question(round_draft: dict[str, Any], index: int) -> int | None:
    """Copy a question (fresh id) right after the original; return new index."""
    questions = round_draft.setdefault("questions", [])
    if not (0 <= index < len(questions)):
        return None
    clone = deepcopy(questions[index])
    clone["id"] = new_id("q")
    questions.insert(index + 1, clone)
    return index + 1


def duplicate_round(draft: dict[str, Any], index: int) -> int | None:
    """Copy a round (fresh round and question ids) right after the original."""
    rounds = draft.setdefault("rounds", [])
    if not (0 <= index < len(rounds)):
        return None
    clone = deepcopy(rounds[index])
    clone["id"] = new_id("r")
    for question in clone.get("questions", []):
        question["id"] = new_id("q")
    rounds.insert(index + 1, clone)
    return index + 1


# --------------------------------------------------------------------------
# validation / building (D19: strict, but report *all* problems)
# --------------------------------------------------------------------------
def _check_theme(theme: Any, label: str, errors: list[str]) -> None:
    try:
        RoundTheme.from_dict(theme)
    except PubquizzerError as exc:
        errors.append(f"{label}: {exc}")


def _check_duration(duration: Any, label: str, errors: list[str]) -> None:
    if duration is None:
        return
    if isinstance(duration, bool) or not isinstance(duration, (int, float)) or duration <= 0:
        errors.append(f"{label}: timer must be a positive number of seconds or empty")


def collect_problems(
    draft: dict[str, Any], registry: QuestionTypeRegistry | None = None
) -> list[str]:
    """Every reason why ``draft`` cannot be saved yet (empty list = savable)."""
    registry = registry or DEFAULT_REGISTRY
    errors: list[str] = []

    if not str(draft.get("title", "")).strip():
        errors.append("the quiz needs a title")

    round_ids: list[str] = []
    question_ids: list[str] = []
    for r_index, round_draft in enumerate(draft.get("rounds", [])):
        round_label = f"Round {r_index + 1}"
        title = str(round_draft.get("title", "")).strip()
        if title:
            round_label = f'Round {r_index + 1} "{title}"'
        round_ids.append(str(round_draft.get("id", "")))
        _check_theme(round_draft.get("theme"), round_label, errors)
        _check_duration(round_draft.get("duration_seconds"), round_label, errors)
        for q_index, question in enumerate(round_draft.get("questions", [])):
            question_ids.append(str(question.get("id", "")))
            try:
                Question.from_dict(question, registry)
            except PubquizzerError as exc:
                errors.append(f'{round_label}, question {q_index + 1}: {exc}')

    for ids, what in ((round_ids, "round"), (question_ids, "question")):
        seen: set[str] = set()
        for item_id in ids:
            if item_id and item_id in seen:
                errors.append(f"duplicate {what} id '{item_id}'")
            seen.add(item_id)

    _check_theme(draft.get("theme"), "quiz theme", errors)
    return errors


def build_quiz(
    draft: dict[str, Any], registry: QuestionTypeRegistry | None = None
) -> tuple[QuizTemplate | None, list[str]]:
    """Turn a draft into a strict template.

    Returns ``(quiz, [])`` when the draft is valid, otherwise ``(None, problems)``
    listing every issue found (D19).
    """
    registry = registry or DEFAULT_REGISTRY
    errors = collect_problems(draft, registry)
    if errors:
        return None, errors
    try:
        quiz = QuizTemplate.from_dict(draft, registry)
    except PubquizzerError as exc:  # pragma: no cover - collect_problems catches these
        return None, [str(exc)]
    return quiz, []
