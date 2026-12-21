from __future__ import annotations

import pytest

from pubquizzer.core.errors import UnknownQuestionType, ValidationError
from pubquizzer.core.question_types import (
    EstimationPayload,
    EstimationScoring,
    FreeTextPayload,
    MultipleChoicePayload,
    Option,
    Payload,
    QuestionType,
    ScoringMode,
    SingleChoicePayload,
    default_registry,
)


def test_default_registry_has_the_standard_types():
    registry = default_registry()
    assert registry.ids() == (
        "single_choice",
        "multiple_choice",
        "free_text",
        "estimation",
    )
    assert "free_text" in registry
    assert len(registry) == 4


def test_unknown_type_lists_known_types():
    with pytest.raises(UnknownQuestionType) as excinfo:
        default_registry().get("picture")
    assert "single_choice" in str(excinfo.value)


def test_custom_type_can_be_registered():
    class AnagramPayload(Payload):
        def to_dict(self):
            return {"word": "listen"}

        @classmethod
        def from_dict(cls, data):
            return cls()

    registry = default_registry()
    registry.register(QuestionType("anagram", "Anagram", AnagramPayload))
    assert registry.get("anagram").label == "Anagram"
    assert isinstance(registry.get("anagram").build_payload({"word": "listen"}), AnagramPayload)

    with pytest.raises(ValidationError):
        registry.register(QuestionType("anagram", "Again", AnagramPayload))


def test_registry_copy_is_independent():
    registry = default_registry()
    registry.copy().register(QuestionType("x", "X", Payload))
    assert "x" not in registry


# -- single choice ---------------------------------------------------------
def test_single_choice_needs_two_options():
    with pytest.raises(ValidationError):
        SingleChoicePayload(options=(Option(id="a", text="A"),), correct="a")


def test_single_choice_rejects_duplicate_option_ids():
    with pytest.raises(ValidationError):
        SingleChoicePayload(
            options=(Option(id="a", text="A"), Option(id="a", text="B")),
            correct="a",
        )


def test_single_choice_requires_a_known_correct_option():
    options = (Option(id="a", text="A"), Option(id="b", text="B"))
    with pytest.raises(ValidationError):
        SingleChoicePayload(options=options, correct="z")
    with pytest.raises(ValidationError):
        SingleChoicePayload(options=options, correct="")


def test_single_choice_has_exactly_one_correct_option():
    payload = SingleChoicePayload(
        options=(Option(id="a", text="A"), Option(id="b", text="B")),
        correct="b",
    )
    assert payload.correct_ids() == ("b",)
    assert "multiple_correct" not in payload.to_dict()
    assert "scoring" not in payload.to_dict()  # always all-or-nothing


def test_option_needs_text_or_media():
    with pytest.raises(ValidationError):
        Option(id="a")


def test_single_choice_round_trip():
    payload = SingleChoicePayload(
        options=(Option(id="a", text="Kölsch"), Option(id="b", text="Altbier")),
        correct="a",
    )
    assert SingleChoicePayload.from_dict(payload.to_dict()) == payload


# -- multiple choice -------------------------------------------------------
def test_multiple_choice_accepts_several_correct_options():
    payload = MultipleChoicePayload(
        options=(
            Option(id="a", text="Köln"),
            Option(id="b", text="Wien"),
            Option(id="c", text="Basel"),
        ),
        correct=("a", "c"),
    )
    assert payload.correct_ids() == ("a", "c")


def test_multiple_choice_defaults_to_partial_credit():
    payload = MultipleChoicePayload(
        options=(Option(id="a", text="A"), Option(id="b", text="B")),
        correct=("a",),
    )
    assert payload.scoring is ScoringMode.PARTIAL


def test_multiple_choice_can_be_all_or_nothing():
    payload = MultipleChoicePayload(
        options=(Option(id="a", text="A"), Option(id="b", text="B")),
        correct=("a", "b"),
        scoring=ScoringMode.ALL_OR_NOTHING,
    )
    assert payload.scoring is ScoringMode.ALL_OR_NOTHING


def test_multiple_choice_requires_at_least_one_correct_option():
    options = (Option(id="a", text="A"), Option(id="b", text="B"))
    with pytest.raises(ValidationError):
        MultipleChoicePayload(options=options, correct=())


def test_multiple_choice_rejects_unknown_correct_options():
    with pytest.raises(ValidationError):
        MultipleChoicePayload(
            options=(Option(id="a", text="A"), Option(id="b", text="B")),
            correct=("a", "z"),
        )


def test_multiple_choice_round_trip():
    payload = MultipleChoicePayload(
        options=(Option(id="a", text="Köln"), Option(id="b", text="Wien")),
        correct=("a",),
        scoring=ScoringMode.ALL_OR_NOTHING,
    )
    assert MultipleChoicePayload.from_dict(payload.to_dict()) == payload


# -- free text -------------------------------------------------------------
def test_free_text_drops_blank_answers():
    payload = FreeTextPayload(accepted_answers=("Paris", "  ", "Paris"))
    assert payload.accepted_answers == ("Paris", "Paris")


@pytest.mark.parametrize("threshold", [0.0, 1.5, -0.2])
def test_free_text_rejects_invalid_fuzzy_threshold(threshold):
    with pytest.raises(ValidationError):
        FreeTextPayload(accepted_answers=("Paris",), fuzzy_threshold=threshold)


def test_free_text_round_trip():
    payload = FreeTextPayload(
        accepted_answers=("Paris", "Paris"),
        case_sensitive=True,
        ignore_punctuation=False,
        fold_accents=False,
        fuzzy_threshold=0.8,
    )
    assert FreeTextPayload.from_dict(payload.to_dict()) == payload


# -- estimation ------------------------------------------------------------
@pytest.mark.parametrize("kind", ["relative", "absolute"])
def test_estimation_accepts_both_tolerance_kinds(kind):
    assert EstimationPayload(target=100, tolerance=5, tolerance_kind=kind).tolerance_kind == kind


def test_estimation_rejects_invalid_tolerance_kind():
    with pytest.raises(ValidationError):
        EstimationPayload(target=100, tolerance_kind="percent-ish")


def test_estimation_rejects_non_positive_tolerance():
    with pytest.raises(ValidationError):
        EstimationPayload(target=100, tolerance=0)


def test_linear_decay_requires_decay_distance():
    with pytest.raises(ValidationError):
        EstimationPayload(target=100, scoring=EstimationScoring.LINEAR_DECAY)
    payload = EstimationPayload(
        target=100, scoring=EstimationScoring.LINEAR_DECAY, decay_distance=50
    )
    assert payload.decay_distance == 50


def test_relative_tolerance_is_computed_from_target():
    assert EstimationPayload(target=1000, tolerance=10).absolute_tolerance() == pytest.approx(100)
    assert EstimationPayload(target=-200, tolerance=10).absolute_tolerance() == pytest.approx(20)
    assert EstimationPayload(target=0, tolerance=7).absolute_tolerance() == pytest.approx(7)
    assert (
        EstimationPayload(target=1000, tolerance=50, tolerance_kind="absolute").absolute_tolerance()
        == pytest.approx(50)
    )


def test_estimation_requires_numeric_target():
    with pytest.raises(ValidationError):
        EstimationPayload.from_dict({"target": "viele"})
    with pytest.raises(ValidationError):
        EstimationPayload.from_dict({})


def test_estimation_round_trip():
    payload = EstimationPayload(
        target=1234.5,
        unit="km",
        tolerance=15,
        scoring=EstimationScoring.LINEAR_DECAY,
        decay_distance=200,
    )
    assert EstimationPayload.from_dict(payload.to_dict()) == payload
