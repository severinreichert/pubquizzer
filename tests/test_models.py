from __future__ import annotations

import copy

import pytest
from helpers import choice_question, estimation_question, free_text_question, quiz, teams

from pubquizzer.core.errors import ValidationError
from pubquizzer.core.models import (
    AnswerRecord,
    Question,
    QuizRun,
    QuizTemplate,
    Round,
    RoundTheme,
    Team,
    default_theme,
    new_id,
)
from pubquizzer.core.question_types import SingleChoicePayload, default_registry


# -- questions -------------------------------------------------------------
def test_max_points_is_points_times_weight():
    question = choice_question(points=2.0, weight=1.5)
    assert question.max_points == pytest.approx(3.0)


@pytest.mark.parametrize("points", [0, -1, "viel"])
def test_points_must_be_positive_numbers(points):
    with pytest.raises(ValidationError):
        choice_question(points=points)


def test_question_requires_prompt_and_id():
    with pytest.raises(ValidationError):
        Question(id="", type="free_text", payload=free_text_question().payload, prompt="x")
    with pytest.raises(ValidationError):
        Question(id="q", type="free_text", payload=free_text_question().payload, prompt="  ")


def test_question_payload_must_match_its_type():
    question = Question(
        id="q",
        type="estimation",
        payload=free_text_question().payload,
        prompt="x",
    )
    with pytest.raises(ValidationError):
        question.validate_with(default_registry())


def test_new_id_is_unique_and_prefixed():
    assert new_id("q").startswith("q-")
    assert len({new_id("q") for _ in range(50)}) == 50


# -- rounds and templates --------------------------------------------------
def test_duplicate_question_ids_are_rejected():
    with pytest.raises(ValidationError):
        quiz(choice_question(qid="same"), choice_question(qid="same"))


def test_duplicate_round_ids_are_rejected():
    with pytest.raises(ValidationError):
        QuizTemplate(
            id="quiz",
            title="t",
            rounds=(Round(id="r"), Round(id="r")),
        )


@pytest.mark.parametrize("duration", [0, -5, 12.5, True])
def test_round_duration_must_be_positive_integer(duration):
    with pytest.raises(ValidationError):
        Round(id="r", duration_seconds=duration)


def test_round_without_timer_is_allowed():
    assert Round(id="r").duration_seconds is None


def test_template_queries():
    template = quiz(
        choice_question(qid="q1"),
        free_text_question(qid="q2"),
        estimation_question(qid="q3"),
    )
    assert template.question_ids() == ("q1", "q2", "q3")
    assert template.question_count() == 3
    assert template.round_of("q2").id == "r1"
    assert template.round_of("nope") is None
    assert template.total_max_points() == pytest.approx(3.0)
    with pytest.raises(ValidationError):
        template.question("nope")


def test_theme_resolution_inherits_from_quiz_theme():
    round_theme = RoundTheme(accent="#F6C6C0")
    resolved = round_theme.resolve(default_theme())
    assert resolved.accent == "#F6C6C0"
    assert resolved.background == default_theme().background
    assert RoundTheme().is_empty()


def test_invalid_theme_color_is_rejected():
    with pytest.raises(ValidationError):
        RoundTheme(background="pastel-orange")


# -- teams -----------------------------------------------------------------
def test_duplicate_team_ids_and_names_are_rejected():
    with pytest.raises(ValidationError):
        QuizRun(
            template_id="t",
            template_title="t",
            quiz=quiz(choice_question()),
            teams=(Team(id="a", name="X"), Team(id="a", name="Y")),
        )
    with pytest.raises(ValidationError):
        QuizRun(
            template_id="t",
            template_title="t",
            quiz=quiz(choice_question()),
            teams=(Team(id="a", name="X"), Team(id="b", name="x")),
        )


# -- runs ------------------------------------------------------------------
def test_run_snapshots_the_template():
    template = quiz(choice_question())
    run = QuizRun.from_template(template, list(teams()))
    run.quiz.title = "Geändert"
    assert template.title == "Testquiz"
    assert run.quiz.title == "Geändert"


def test_run_starts_unfinished_and_can_be_reopened():
    run = QuizRun.from_template(quiz(choice_question()), list(teams()))
    assert not run.is_finished
    run.start()
    assert run.started_at is not None
    run.finish()
    assert run.is_finished
    run.reopen()
    assert not run.is_finished


def test_set_score_validates_question_team_and_maximum():
    run = QuizRun.from_template(quiz(choice_question(points=1.0)), list(teams(2)))
    run.set_score("q1", "t1", 1.0)
    assert run.team_total("t1") == pytest.approx(1.0)
    with pytest.raises(ValidationError):
        run.set_score("q1", "t1", 2.0)
    with pytest.raises(ValidationError):
        run.set_score("q1", "ghost", 1.0)
    with pytest.raises(ValidationError):
        run.set_score("ghost", "t1", 1.0)
    with pytest.raises(ValidationError):
        run.set_score("q1", "t1", -1)


def test_bonus_points_need_explicit_flag():
    run = QuizRun.from_template(quiz(choice_question(points=1.0)), list(teams(1)))
    run.set_score("q1", "t1", 2.0, allow_bonus=True)
    assert run.team_total("t1") == pytest.approx(2.0)


def test_record_scores_and_notes():
    run = QuizRun.from_template(quiz(choice_question()), list(teams(2)))
    run.record_scores("q1", {"t1": 1.0, "t2": 0.5}, notes="host override")
    assert run.records["q1"].notes == "host override"
    assert run.records["q1"].score("t2") == pytest.approx(0.5)


def test_negative_scores_are_rejected():
    with pytest.raises(ValidationError):
        AnswerRecord(question_id="q1", scores={"t1": -1.0})


@pytest.mark.parametrize("points", [-1.0, "viel", True])
def test_record_scores_rejects_invalid_points(points):
    """record_scores validates like set_score (audit fix, step 4)."""
    run = QuizRun.from_template(quiz(choice_question()), list(teams(1)))
    with pytest.raises(ValidationError):
        run.record_scores("q1", {"t1": points})
    assert run.records == {}


def test_scores_and_totals_are_rounded():
    template = quiz(
        choice_question(qid="q1", points=1.0),
        choice_question(qid="q2", points=1.0),
        choice_question(qid="q3", points=1.0),
    )
    run = QuizRun.from_template(template, list(teams(1)))
    run.record_scores("q1", {"t1": 0.3333333})
    run.record_scores("q2", {"t1": 0.3333333})
    run.record_scores("q3", {"t1": 0.3333333})
    # every single score is rounded, so the total is clean (no float drift)
    assert run.team_total("t1") == 0.99
    assert run.totals()["t1"] == 0.99
    assert sum(record.score("t1") for record in run.records.values()) == 0.99


def test_clear_scores():
    template = quiz(choice_question(qid="q1"), choice_question(qid="q2"))
    run = QuizRun.from_template(template, list(teams(1)))
    run.record_scores("q1", {"t1": 1.0})
    run.record_scores("q2", {"t1": 1.0})
    run.clear_scores("q1")
    assert "q1" not in run.records
    run.clear_scores()
    assert run.records == {}


def test_fill_max_suggestions_fills_only_empty_cells():
    question = choice_question(qid="q1", points=2.0, weight=1.5)
    template = quiz(question, choice_question(qid="q2", points=1.0))
    run = QuizRun.from_template(template, list(teams(3)))
    run.record_scores("q1", {"t1": 0.5})  # a host correction stays untouched
    filled = run.fill_max_suggestions("q1")
    assert filled == 2
    scores = run.records["q1"].scores
    assert scores == {"t1": 0.5, "t2": 3.0, "t3": 3.0}
    # only_empty=False overwrites everything, including host entries
    assert run.fill_max_suggestions("q1", only_empty=False) == 3
    assert run.records["q1"].scores == {"t1": 3.0, "t2": 3.0, "t3": 3.0}


def test_leaderboard_shares_ranks_on_ties():
    template = quiz(choice_question(qid="q1"), choice_question(qid="q2"))
    run = QuizRun.from_template(template, list(teams(3)))
    run.record_scores("q1", {"t1": 1.0, "t2": 1.0, "t3": 0.5})
    run.record_scores("q2", {"t1": 0.0, "t2": 0.0, "t3": 0.0})
    rows = run.leaderboard()
    assert [(row.rank, row.team.id, row.total) for row in rows] == [
        (1, "t1", 1.0),
        (1, "t2", 1.0),
        (3, "t3", 0.5),
    ]


def test_leaderboard_is_deterministic_for_equal_scores():
    run = QuizRun.from_template(quiz(choice_question()), list(teams(3)))
    first = [(row.team.id, row.total) for row in run.leaderboard()]
    second = [(row.team.id, row.total) for row in run.leaderboard()]
    assert first == second
    assert all(row.rank == 1 for row in run.leaderboard())


def test_run_without_teams_is_possible_but_scores_need_teams():
    run = QuizRun.from_template(quiz(choice_question()), [])
    assert run.totals() == {}
    with pytest.raises(ValidationError):
        run.set_score("q1", "t1", 1.0)


def test_payload_serialisation_round_trip_on_question():
    question = choice_question()
    restored = Question.from_dict(question.to_dict(), default_registry())
    assert restored == question
    assert isinstance(restored.payload, SingleChoicePayload)


def test_template_snapshot_is_deep():
    template = quiz(choice_question())
    snapshot = template.snapshot()
    snapshot.rounds[0].questions[0].prompt = "anders"
    assert template.rounds[0].questions[0].prompt != "anders"
    assert copy.deepcopy(template) == template
