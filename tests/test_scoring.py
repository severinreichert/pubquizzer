from __future__ import annotations

import pytest
from helpers import (
    choice_question,
    estimation_question,
    free_text_question,
    multi_choice_question,
    quiz,
    teams,
)

from pubquizzer.core.errors import UnknownQuestionType
from pubquizzer.core.models import Question, QuizRun, Round
from pubquizzer.core.question_types import (
    EstimationScoring,
    Payload,
    QuestionType,
    ScoringMode,
    default_registry,
)
from pubquizzer.core.scoring import (
    auto_fractions,
    auto_points,
    awarded_points,
    register_scorer,
)


# -- single choice ---------------------------------------------------------
def test_single_choice_exact_answer_scores_full():
    question = choice_question(correct="a")
    assert auto_fractions(question, {"t1": ["a"], "t2": ["b"]}) == {"t1": 1.0, "t2": 0.0}


def test_single_choice_accepts_a_bare_option_id():
    question = choice_question(correct="a")
    assert auto_fractions(question, {"t1": "a"}) == {"t1": 1.0}


def test_single_choice_rejects_a_second_selection():
    question = choice_question(correct="a")
    assert auto_fractions(question, {"t1": ["a", "b"]}) == {"t1": 0.0}


def test_single_choice_without_answer_scores_zero():
    question = choice_question()
    assert auto_fractions(question, {"t1": []}) == {"t1": 0.0}


# -- multiple choice -------------------------------------------------------
def test_multiple_choice_all_or_nothing():
    question = multi_choice_question(
        correct=("a", "b"), scoring=ScoringMode.ALL_OR_NOTHING
    )
    assert auto_fractions(question, {"t1": ["a"]}) == {"t1": 0.0}
    assert auto_fractions(question, {"t1": ["a", "b"]}) == {"t1": 1.0}


def test_multiple_choice_partial_credit():
    question = multi_choice_question(correct=("a", "b"), scoring=ScoringMode.PARTIAL)
    fractions = auto_fractions(question, {"t1": ["a", "c"], "t2": ["a"]})
    assert fractions["t1"] == 0.0  # one hit, one wrong -> nothing
    assert fractions["t2"] == 0.5


def test_multiple_choice_without_answer_scores_zero():
    question = multi_choice_question()
    assert auto_fractions(question, {"t1": []}) == {"t1": 0.0}


# -- free text -------------------------------------------------------------
def test_free_text_matches_ignoring_case_punctuation_and_accents():
    question = free_text_question(answers=("Paris",))
    assert auto_fractions(question, {"t1": "paris!", "t2": "  PARIS  "}) == {"t1": 1.0, "t2": 1.0}


def test_free_text_with_umlauts():
    question = free_text_question(answers=("Müller",))
    # "Mueller" and "müller" both normalise to "mueller"
    assert auto_fractions(question, {"t1": "Mueller", "t2": "müller"}) == {"t1": 1.0, "t2": 1.0}
    assert auto_fractions(question, {"t1": "muller"}) == {"t1": 0.0}


def test_free_text_wrong_answer_scores_zero():
    question = free_text_question(answers=("Paris",))
    assert auto_fractions(question, {"t1": "London"}) == {"t1": 0.0}


def test_free_text_without_accepted_answers_is_left_to_the_host():
    question = free_text_question(answers=())
    assert auto_fractions(question, {"t1": "egal"}) == {"t1": 0.0}


def test_free_text_fuzzy_matching_gives_partial_credit():
    question = free_text_question(answers=("Paris",), fuzzy=0.6)
    fractions = auto_fractions(question, {"t1": "Pariis", "t2": "Madrid"})
    assert 0.0 < fractions["t1"] < 1.0
    assert fractions["t2"] == 0.0


def test_free_text_fuzzy_threshold_is_respected():
    question = free_text_question(answers=("Frankreich",), fuzzy=0.95)
    assert auto_fractions(question, {"t1": "Frankreih"}) == {"t1": 0.0}


# -- estimation ------------------------------------------------------------
def test_estimation_relative_tolerance_band():
    question = estimation_question(target=1000, tolerance=10)
    fractions = auto_fractions(question, {"t1": 1100, "t2": 1200, "t3": 900})
    assert fractions == {"t1": 1.0, "t2": 0.0, "t3": 1.0}


def test_estimation_absolute_tolerance_band():
    question = estimation_question(target=1000, tolerance=25, kind="absolute")
    assert auto_fractions(question, {"t1": 1020}) == {"t1": 1.0}
    assert auto_fractions(question, {"t1": 1030}) == {"t1": 0.0}


def test_estimation_linear_decay():
    question = estimation_question(
        target=100, decay=50, scoring=EstimationScoring.LINEAR_DECAY
    )
    fractions = auto_fractions(question, {"t1": 125, "t2": 150, "t3": 100})
    assert fractions["t1"] == pytest.approx(0.5)
    assert fractions["t2"] == pytest.approx(0.0)
    assert fractions["t3"] == pytest.approx(1.0)


def test_estimation_closest_wins():
    question = estimation_question(target=1000, scoring=EstimationScoring.CLOSEST_WINS)
    fractions = auto_fractions(question, {"t1": 1400, "t2": 1100, "t3": None})
    assert fractions == {"t1": 0.0, "t2": 1.0, "t3": 0.0}


def test_estimation_closest_wins_on_tie():
    question = estimation_question(target=1000, scoring=EstimationScoring.CLOSEST_WINS)
    fractions = auto_fractions(question, {"t1": 900, "t2": 1100})
    assert fractions == {"t1": 1.0, "t2": 1.0}


def test_estimation_missing_guess_scores_zero():
    question = estimation_question()
    assert auto_fractions(question, {"t1": None}) == {"t1": 0.0}


# -- points and registration -----------------------------------------------
def test_awarded_points_uses_points_and_weight():
    question = choice_question(points=2.0, weight=1.5)  # max 3.0
    assert awarded_points(question, 0.5) == pytest.approx(1.5)
    assert awarded_points(question, 1.0) == pytest.approx(3.0)


def test_awarded_points_clamps_out_of_range_fractions():
    question = choice_question(points=1.0)
    assert awarded_points(question, 4.0) == pytest.approx(1.0)
    assert awarded_points(question, -1.0) == pytest.approx(0.0)


def test_auto_points_returns_points_per_team():
    question = choice_question(points=2.0)
    assert auto_points(question, {"t1": ["a"], "t2": ["c"]}) == {"t1": 2.0, "t2": 0.0}


def test_points_are_rounded_to_two_decimals():
    question = choice_question(points=1.0)
    assert awarded_points(question, 2 / 3) == 0.67
    assert awarded_points(question, 1 / 3) == 0.33


def test_partial_credit_stays_within_two_decimals():
    question = multi_choice_question(correct=("a", "b", "c"), points=1.0)
    assert auto_points(question, {"t1": ["a"]})["t1"] == 0.33


def test_unknown_question_type_has_no_scorer():
    registry = default_registry()

    class MysteryPayload(Payload):
        def to_dict(self):
            return {}

    registry.register(QuestionType("mystery", "Mystery", MysteryPayload))
    question = Question(id="q", type="mystery", payload=MysteryPayload(), prompt="?")
    with pytest.raises(UnknownQuestionType):
        auto_fractions(question, {"t1": 1})


def test_custom_scorer_can_be_registered():
    registry = default_registry()

    class MysteryPayload(Payload):
        def to_dict(self):
            return {}

    registry.register(QuestionType("mystery", "Mystery", MysteryPayload))
    register_scorer("mystery", lambda payload, answers: {t: 1.0 for t in answers})
    question = Question(id="q", type="mystery", payload=MysteryPayload(), prompt="?")
    assert auto_fractions(question, {"t1": None, "t2": None}) == {"t1": 1.0, "t2": 1.0}


# -- integration with a run ------------------------------------------------
def test_automatic_suggestions_can_be_entered_into_a_run():
    run = QuizRun.from_template(quiz(choice_question(points=1.0)), list(teams(2)))
    suggestion = auto_points(run.quiz.question("q1"), {"t1": ["a"], "t2": ["b"]})
    run.record_scores("q1", suggestion)
    assert run.leaderboard()[0].total == pytest.approx(1.0)


def test_scorers_do_not_depend_on_round_timer():
    template = quiz(choice_question())
    questions = template.rounds[0].questions
    template.rounds = (Round(id="r1", title="Blitz", duration_seconds=60, questions=questions),)
    run = QuizRun.from_template(template, list(teams(1)))
    assert auto_points(run.quiz.question("q1"), {"t1": ["a"]}) == {"t1": 1.0}
