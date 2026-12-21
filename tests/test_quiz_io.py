from __future__ import annotations

import json
from pathlib import Path

import pytest
from helpers import choice_question, estimation_question, free_text_question, quiz, teams

from pubquizzer.core.errors import SchemaError, UnknownQuestionType
from pubquizzer.core.media import MediaRef
from pubquizzer.core.models import QuizRun, QuizTemplate
from pubquizzer.core.question_types import (
    MultipleChoicePayload,
    ScoringMode,
    SingleChoicePayload,
    default_registry,
)
from pubquizzer.core.quiz_io import (
    RUN_KIND,
    SCHEMA_VERSION,
    TEMPLATE_KIND,
    dumps_quiz,
    empty_template,
    iter_media,
    load_quiz,
    load_run,
    missing_media,
    save_quiz,
    save_run,
)
from pubquizzer.core.scoring import auto_points

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
SAMPLE_QUIZ = EXAMPLES / "beispiel-quiz.pubquiz.json"


def test_example_quiz_from_the_repository_loads():
    """The shipped example doubles as documentation and regression test."""
    template = load_quiz(SAMPLE_QUIZ)
    assert template.title
    assert template.question_count() >= 5
    assert template.total_max_points() > 0
    for round_ in template.rounds:
        assert round_.title
        for question in round_.questions:
            assert question.prompt


# -- templates -------------------------------------------------------------
def test_template_round_trip_is_lossless(tmp_path):
    template = quiz(
        choice_question(qid="q1"),
        free_text_question(qid="q2"),
        estimation_question(qid="q3"),
    )
    path = save_quiz(template, tmp_path / "library" / "mein-quiz.pubquiz.json")
    assert load_quiz(path) == template


def test_json_is_indented_and_carries_metadata():
    template = quiz(choice_question())
    text = dumps_quiz(template)
    assert '\n  "title"' in text  # 2 space indent
    assert "Welche Antwort ist richtig?" in text
    data = json.loads(text)
    assert data["schema_version"] == SCHEMA_VERSION
    assert data["kind"] == TEMPLATE_KIND
    assert data["title"] == template.title


def test_umlauts_are_not_escaped():
    template = quiz(choice_question())
    template.title = "Bier & Blasmusik - Köln"
    text = dumps_quiz(template)
    assert "Köln" in text
    assert QuizTemplate.from_dict(json.loads(text), default_registry()).title == template.title


def test_round_trip_preserves_timer_theme_and_media(tmp_path):
    template = quiz(
        choice_question(qid="q1"),
    )
    template.rounds[0].duration_seconds = 90
    template.rounds[0].theme.accent = "#F6C6C0"
    template.rounds[0].questions[0].media = MediaRef(kind="image", path="assets/fragu.png")
    path = save_quiz(template, tmp_path / "q.pubquiz.json")
    loaded = load_quiz(path)
    assert loaded.rounds[0].duration_seconds == 90
    assert loaded.rounds[0].theme.accent == "#F6C6C0"
    assert iter_media(loaded) == (MediaRef(kind="image", path="assets/fragu.png"),)


def test_missing_media_is_reported(tmp_path):
    template = quiz(choice_question(qid="q1"))
    template.rounds[0].questions[0].media = MediaRef(kind="audio", path="assets/sound.mp3")
    assert missing_media(template, tmp_path) == ("assets/sound.mp3",)
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "sound.mp3").write_bytes(b"x")
    assert missing_media(template, tmp_path) == ()


def test_save_is_atomic_and_leaves_no_temp_files(tmp_path):
    path = save_quiz(empty_template(), tmp_path / "new.pubquiz.json")
    save_quiz(empty_template(title="Zweitens"), path)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["new.pubquiz.json"]
    assert load_quiz(path).title == "Zweitens"


# -- error handling --------------------------------------------------------
def test_invalid_json_raises_schema_error(tmp_path):
    path = tmp_path / "broken.pubquiz.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(SchemaError):
        load_quiz(path)


def test_wrong_kind_raises_schema_error(tmp_path):
    path = tmp_path / "wrong.pubquiz.json"
    envelope = {"kind": RUN_KIND, "schema_version": SCHEMA_VERSION}
    path.write_text(json.dumps(envelope), encoding="utf-8")
    with pytest.raises(SchemaError):
        load_quiz(path)


def test_missing_schema_version_raises_schema_error(tmp_path):
    path = tmp_path / "old.pubquiz.json"
    path.write_text(json.dumps({"kind": TEMPLATE_KIND}), encoding="utf-8")
    with pytest.raises(SchemaError):
        load_quiz(path)


def test_future_schema_version_raises_schema_error(tmp_path):
    path = tmp_path / "future.pubquiz.json"
    payload = {"kind": TEMPLATE_KIND, "schema_version": SCHEMA_VERSION + 1, "id": "q", "title": "t"}
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(SchemaError) as excinfo:
        load_quiz(path)
    assert str(SCHEMA_VERSION) in str(excinfo.value)


def test_unknown_question_type_in_file_raises(tmp_path):
    payload = {
        "kind": TEMPLATE_KIND,
        "schema_version": SCHEMA_VERSION,
        "id": "quiz",
        "title": "t",
        "rounds": [
            {
                "id": "r1",
                "questions": [{"id": "q1", "type": "picture", "prompt": "?", "data": {}}],
            }
        ],
    }
    path = tmp_path / "unknown.pubquiz.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(UnknownQuestionType):
        load_quiz(path)


def test_missing_file_raises_file_not_found(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_quiz(tmp_path / "nope.pubquiz.json")


# -- runs ------------------------------------------------------------------
def test_run_round_trip_keeps_scores_and_timestamps(tmp_path):
    template = quiz(choice_question(qid="q1"), estimation_question(qid="q2"))
    run = QuizRun.from_template(template, list(teams(3)))
    run.start()
    run.record_scores("q1", {"t1": 1.0, "t2": 0.5})
    run.set_score("q2", "t3", 4.0, allow_bonus=True)
    run.finish()
    path = save_run(run, tmp_path / "abend.pubquizrun.json")

    loaded = load_run(path)
    assert loaded.template_id == run.template_id
    assert loaded.totals() == run.totals()
    assert loaded.finished_at == run.finished_at
    rows = loaded.leaderboard()
    assert (rows[0].rank, rows[0].team.id, rows[0].total) == (1, "t3", pytest.approx(4.0))
    assert loaded.team_total("t1") == pytest.approx(1.0)
    assert loaded.quiz.title == template.title


def test_run_file_rejects_quiz_template_kind(tmp_path):
    path = save_quiz(empty_template(), tmp_path / "q.pubquiz.json")
    with pytest.raises(SchemaError):
        load_run(path)


def test_run_can_be_edited_and_saved_again(tmp_path):
    """8: a running quiz stays editable (host correction after the fact)."""
    run = QuizRun.from_template(quiz(choice_question()), list(teams(2)))
    path = save_run(run, tmp_path / "run.pubquizrun.json")
    loaded = load_run(path)
    loaded.record_scores("q1", {"t1": 1.0, "t2": 0.0}, notes="nachgetragen")
    save_run(loaded, path)
    assert load_run(path).records["q1"].notes == "nachgetragen"


# -- migration -------------------------------------------------------------
_OLD_OPTIONS = [
    {"id": "a", "text": "A"},
    {"id": "b", "text": "B"},
    {"id": "c", "text": "C"},
]


def _old_question(qid: str, correct: list[str], multiple: bool, scoring: str) -> dict:
    """A question in the schema version 1 format."""
    return {
        "id": qid,
        "type": "single_choice",
        "prompt": f"{qid}?",
        "data": {
            "options": _OLD_OPTIONS,
            "correct": correct,
            "multiple_correct": multiple,
            "scoring": scoring,
        },
    }


def test_schema_version_1_quiz_is_migrated_to_version_2(tmp_path):
    payload = {
        "kind": TEMPLATE_KIND,
        "schema_version": 1,
        "id": "quiz",
        "title": "Altes Quiz",
        "rounds": [
            {
                "id": "r1",
                "questions": [
                    _old_question("q1", ["a"], False, "all_or_nothing"),
                    _old_question("q2", ["a", "c"], True, "partial"),
                    _old_question("q3", ["a", "b"], True, "all_or_nothing"),
                ],
            }
        ],
    }
    path = tmp_path / "old.pubquiz.json"
    path.write_text(json.dumps(payload), encoding="utf-8")

    loaded = load_quiz(path)
    single = loaded.question("q1").payload
    assert isinstance(single, SingleChoicePayload)
    assert single.correct == "a"

    partial = loaded.question("q2").payload
    assert isinstance(partial, MultipleChoicePayload)
    assert partial.correct == ("a", "c")
    assert partial.scoring is ScoringMode.PARTIAL

    strict = loaded.question("q3").payload
    assert isinstance(strict, MultipleChoicePayload)
    assert strict.scoring is ScoringMode.ALL_OR_NOTHING


def test_schema_version_1_run_is_migrated(tmp_path):
    payload = {
        "kind": RUN_KIND,
        "schema_version": 1,
        "run": {
            "template_id": "quiz",
            "template_title": "Altes Quiz",
            "teams": [{"id": "t1", "name": "Team 1"}],
            "records": [{"question_id": "q1", "scores": {"t1": 1.0}}],
        },
        "quiz": {
            "id": "quiz",
            "title": "Altes Quiz",
            "rounds": [
                {
                    "id": "r1",
                    "questions": [_old_question("q1", ["a", "b"], True, "partial")],
                }
            ],
        },
    }
    path = tmp_path / "old.pubquizrun.json"
    path.write_text(json.dumps(payload), encoding="utf-8")

    loaded = load_run(path)
    question = loaded.quiz.question("q1")
    assert question.type == "multiple_choice"
    assert auto_points(question, {"t1": ["a"]}) == {"t1": 0.5}
    assert loaded.team_total("t1") == 1.0


def test_migrating_twice_is_not_possible_and_versions_stay_strict(tmp_path):
    """A file that claims an unsupported version is never guessed at."""
    payload = {
        "kind": TEMPLATE_KIND,
        "schema_version": 0,
        "id": "quiz",
        "title": "Urväterisches Quiz",
        "rounds": [],
    }
    path = tmp_path / "ancient.pubquiz.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(SchemaError):
        load_quiz(path)


def test_registry_can_be_extended_for_custom_types(tmp_path):
    from dataclasses import dataclass

    from pubquizzer.core.question_types import Payload, QuestionType

    @dataclass
    class MysteryPayload(Payload):
        word: str = ""

        def to_dict(self):
            return {"word": self.word}

        @classmethod
        def from_dict(cls, data):
            return cls(word=str((data or {}).get("word", "")))

    registry = default_registry()
    registry.register(QuestionType("mystery", "Mystery", MysteryPayload))
    template = QuizTemplate(
        id="quiz",
        title="t",
        rounds=(),
    )
    template.rounds = ()
    payload = {
        "kind": TEMPLATE_KIND,
        "schema_version": SCHEMA_VERSION,
        "id": "quiz",
        "title": "t",
        "rounds": [
            {
                "id": "r1",
                "questions": [
                    {"id": "q1", "type": "mystery", "prompt": "?", "data": {"word": "x"}}
                ],
            }
        ],
    }
    path = tmp_path / "custom.pubquiz.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    loaded = load_quiz(path, registry)
    assert loaded.question("q1").payload.word == "x"
