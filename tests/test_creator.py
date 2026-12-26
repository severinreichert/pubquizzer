"""Unit tests for the creator support module (step 3, D19/D21)."""

from __future__ import annotations

import copy
from pathlib import Path

import pytest

from pubquizzer.core.creator import (
    add_question,
    add_round,
    build_quiz,
    collect_problems,
    duplicate_question,
    duplicate_round,
    load_draft,
    move_question,
    move_round,
    new_question_draft,
    new_round_draft,
    quiz_draft,
    remove_question,
    remove_round,
)
from pubquizzer.core.errors import UnknownQuestionType
from pubquizzer.core.models import QuizTemplate
from pubquizzer.core.quiz_io import save_quiz

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


@pytest.fixture
def example_draft():
    return load_draft(sorted(EXAMPLES.glob("*.pubquiz.json"))[0])


def make_valid_draft() -> dict:
    return {
        "id": "quiz1",
        "title": "Pub night",
        "author": "Host",
        "description": "",
        "theme": {},
        "rounds": [
            {
                "id": "r1",
                "title": "Warm-up",
                "duration_seconds": 60,
                "theme": {},
                "questions": [
                    {
                        "id": "q1",
                        "type": "single_choice",
                        "prompt": "Capital of France?",
                        "points": 1.0,
                        "weight": 1.0,
                        "data": {
                            "options": [
                                {"id": "a", "text": "Paris"},
                                {"id": "b", "text": "Lyon"},
                            ],
                            "correct": "a",
                        },
                    }
                ],
            }
        ],
    }


# --------------------------------------------------------------------------
# drafts
# --------------------------------------------------------------------------
def test_quiz_draft_detached_copy(example_draft):
    from pubquizzer.core.quiz_io import load_quiz

    quiz = load_quiz(sorted(EXAMPLES.glob("*.pubquiz.json"))[0])
    original = copy.deepcopy(example_draft)
    draft = quiz_draft(quiz)
    draft["title"] = "changed"
    draft["rounds"][0]["questions"][0]["prompt"] = "changed"
    assert example_draft == original


def test_load_draft_reads_example(example_draft):
    assert example_draft["title"]
    assert isinstance(example_draft["rounds"], list)


def test_new_round_draft_shape():
    round_draft = new_round_draft("Intro")
    assert round_draft["id"].startswith("r")
    assert round_draft["title"] == "Intro"
    assert round_draft["questions"] == []
    assert round_draft["duration_seconds"] is None


@pytest.mark.parametrize(
    "type_id", ["single_choice", "multiple_choice", "free_text", "estimation"]
)
def test_new_question_draft_per_type(type_id):
    question = new_question_draft(type_id)
    assert question["type"] == type_id
    assert question["id"].startswith("q")
    assert question["points"] == 1.0 and question["weight"] == 1.0
    assert isinstance(question["data"], dict)


def test_new_question_draft_unknown_type_raises():
    with pytest.raises(UnknownQuestionType):
        new_question_draft("does_not_exist")


# --------------------------------------------------------------------------
# structure editing (D21: position indexed)
# --------------------------------------------------------------------------
def test_move_round_and_question(example_draft):
    draft = copy.deepcopy(example_draft)
    if len(draft["rounds"]) >= 2:
        first = draft["rounds"][0]["id"]
        assert move_round(draft, 0, 1)
        assert draft["rounds"][1]["id"] == first
        assert not move_round(draft, len(draft["rounds"]) - 1, 1)
    questions = draft["rounds"][0]["questions"]
    if len(questions) >= 2:
        first_id = questions[0]["id"]
        assert move_question(draft["rounds"][0], 0, 1)
        assert questions[1]["id"] == first_id
        assert not move_question(draft["rounds"][0], 0, -1)
        assert not move_question(draft["rounds"][0], 99, 1)


def test_remove_round_and_question(example_draft):
    draft = copy.deepcopy(example_draft)
    round_draft = draft["rounds"][0]
    question = remove_question(round_draft, 0)
    assert question is not None and question["id"]
    removed = remove_round(draft, 0)
    assert removed is not None and removed["id"]
    assert remove_round(draft, 99) is None
    assert remove_question(round_draft, 99) is None


def test_add_round_and_question(example_draft):
    draft = copy.deepcopy(example_draft)
    index = add_round(draft, "Extra")
    assert draft["rounds"][index]["title"] == "Extra"
    q_index = add_question(draft["rounds"][index], "estimation")
    assert draft["rounds"][index]["questions"][q_index]["type"] == "estimation"


def test_duplicate_question_gets_fresh_id(example_draft):
    draft = copy.deepcopy(example_draft)
    round_draft = draft["rounds"][0]
    new_index = duplicate_question(round_draft, 0)
    assert new_index == 1
    questions = round_draft["questions"]
    assert questions[1]["id"] != questions[0]["id"]
    assert questions[1]["prompt"] == questions[0]["prompt"]
    assert duplicate_question(round_draft, 99) is None


def test_duplicate_round_gets_fresh_ids(example_draft):
    draft = copy.deepcopy(example_draft)
    new_index = duplicate_round(draft, 0)
    assert new_index == 1
    original, clone = draft["rounds"][0], draft["rounds"][1]
    assert clone["id"] != original["id"]
    assert clone["title"] == original["title"]
    assert {q["id"] for q in clone["questions"]}.isdisjoint(
        {q["id"] for q in original["questions"]}
    )
    assert duplicate_round(draft, 99) is None


# --------------------------------------------------------------------------
# validation / building (D19: strict, all problems at once)
# --------------------------------------------------------------------------
def test_build_quiz_accepts_complete_draft():
    quiz, problems = build_quiz(make_valid_draft())
    assert problems == []
    assert isinstance(quiz, QuizTemplate)
    assert quiz.title == "Pub night"


def test_collect_problems_reports_all_at_once(example_draft):
    draft = copy.deepcopy(example_draft)
    draft["title"] = "   "
    draft["rounds"][0]["title"] = ""
    draft["rounds"][0]["duration_seconds"] = -5
    draft["rounds"][0]["questions"][0]["prompt"] = ""
    draft["rounds"][0]["questions"][0]["points"] = "many"
    problems = collect_problems(draft)
    assert any("title" in p for p in problems)
    assert any("timer" in p for p in problems)
    assert any("question 1" in p for p in problems)


def test_build_quiz_returns_problems_instead_of_quiz(example_draft):
    draft = copy.deepcopy(example_draft)
    draft["title"] = ""
    quiz, problems = build_quiz(draft)
    assert quiz is None
    assert problems


def test_collect_problems_flags_duplicate_ids():
    draft = make_valid_draft()
    draft["rounds"].append(copy.deepcopy(draft["rounds"][0]))
    problems = collect_problems(draft)
    assert any("duplicate" in p for p in problems)


def test_collect_problems_flags_bad_theme():
    draft = make_valid_draft()
    draft["theme"] = {"background": "not-a-color"}
    problems = collect_problems(draft)
    assert any("quiz theme" in p for p in problems)


def test_saved_draft_roundtrips(example_draft, tmp_path):
    quiz, problems = build_quiz(example_draft)
    assert problems == []
    path = save_quiz(quiz, tmp_path / "again.pubquiz.json")
    reloaded = load_draft(path)
    assert reloaded["title"] == quiz.title
    assert len(reloaded["rounds"]) == len(quiz.rounds)
