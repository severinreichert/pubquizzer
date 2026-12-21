"""Pluggable question types (project sheet 5).

A question type consists of

* a ``type_id`` used inside the JSON file ("single_choice", ...),
* a ``label`` for the user interface,
* a *payload* dataclass that holds the type specific data and knows how to
  (de)serialise itself.

New types (v2: picture, matching, anagram, ...) are added by registering a
:class:`QuestionType` - no change to the core model is required.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from .errors import UnknownQuestionType, ValidationError
from .media import MediaRef


class ScoringMode(StrEnum):
    """How much of the points an answer can earn."""

    ALL_OR_NOTHING = "all_or_nothing"
    PARTIAL = "partial"


class EstimationScoring(StrEnum):
    """Scoring variants for estimation questions (5.1)."""

    TOLERANCE_BAND = "tolerance_band"  # inside tolerance -> full points
    LINEAR_DECAY = "linear_decay"  # points fall linearly with the distance
    CLOSEST_WINS = "closest_wins"  # only the closest team scores


@dataclass(slots=True, frozen=True)
class Option:
    """One selectable answer of a single-choice question."""

    id: str
    text: str = ""
    media: MediaRef | None = None

    def __post_init__(self) -> None:
        if not self.id.strip():
            raise ValidationError("option id must not be empty")
        if not self.text.strip() and self.media is None:
            raise ValidationError(
                f"option '{self.id}' needs either text or media"
            )

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {"id": self.id}
        if self.text:
            data["text"] = self.text
        if self.media is not None:
            data["media"] = self.media.to_dict()
        return data

    @classmethod
    def from_dict(cls, data: Mapping[str, Any] | None) -> Option:
        data = dict(data or {})
        media = data.get("media")
        return cls(
            id=str(data.get("id", "")),
            text=str(data.get("text", "")),
            media=MediaRef.from_dict(media) if media else None,
        )


class Payload:
    """Marker base class for question-type specific data."""

    def to_dict(self) -> dict[str, Any]:  # pragma: no cover - interface
        raise NotImplementedError


def _validate_options(options: tuple[Option, ...]) -> set[str]:
    """Shared checks for option based question types."""
    if len(options) < 2:
        raise ValidationError("an option based question needs at least 2 options")
    ids = [option.id for option in options]
    if len(set(ids)) != len(ids):
        raise ValidationError("option ids must be unique")
    return set(ids)


@dataclass(slots=True)
class SingleChoicePayload(Payload):
    """Single choice: exactly one correct option, all or nothing.

    Several correct answers belong to :class:`MultipleChoicePayload`.
    """

    options: tuple[Option, ...] = ()
    correct: str = ""

    def __post_init__(self) -> None:
        self.options = tuple(self.options)
        ids = _validate_options(self.options)
        if not self.correct:
            raise ValidationError("a single-choice question needs one 'correct' option id")
        if self.correct not in ids:
            raise ValidationError(
                f"correct option '{self.correct}' is not one of the options"
            )

    def correct_ids(self) -> tuple[str, ...]:
        return (self.correct,)

    def to_dict(self) -> dict[str, Any]:
        return {
            "options": [option.to_dict() for option in self.options],
            "correct": self.correct,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any] | None) -> SingleChoicePayload:
        data = dict(data or {})
        return cls(
            options=tuple(Option.from_dict(o) for o in data.get("options", [])),
            correct=str(data.get("correct", "")),
        )


@dataclass(slots=True)
class MultipleChoicePayload(Payload):
    """Multiple choice: one or more options are correct ("select all that apply").

    ``scoring`` decides between all-or-nothing and partial credit, where a
    wrong selection reduces the score: ``(hits - wrong) / correct``.
    """

    options: tuple[Option, ...] = ()
    correct: tuple[str, ...] = ()
    scoring: ScoringMode = ScoringMode.PARTIAL

    def __post_init__(self) -> None:
        self.options = tuple(self.options)
        self.correct = tuple(self.correct)
        self.scoring = ScoringMode(self.scoring)  # accepts "partial" as well
        ids = _validate_options(self.options)
        if not self.correct:
            raise ValidationError("a multiple-choice question needs at least one correct option")
        unknown = [cid for cid in self.correct if cid not in ids]
        if unknown:
            raise ValidationError(f"correct option ids not found in options: {unknown}")

    def correct_ids(self) -> tuple[str, ...]:
        return self.correct

    def to_dict(self) -> dict[str, Any]:
        return {
            "options": [option.to_dict() for option in self.options],
            "correct": list(self.correct),
            "scoring": self.scoring.value,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any] | None) -> MultipleChoicePayload:
        data = dict(data or {})
        return cls(
            options=tuple(Option.from_dict(o) for o in data.get("options", [])),
            correct=tuple(str(c) for c in data.get("correct", [])),
            scoring=ScoringMode(data.get("scoring", ScoringMode.PARTIAL.value)),
        )


@dataclass(slots=True)
class FreeTextPayload(Payload):
    """Free text: automatic matching plus manual host override (D4)."""

    accepted_answers: tuple[str, ...] = ()
    case_sensitive: bool = False
    ignore_punctuation: bool = True
    fold_accents: bool = True
    fuzzy_threshold: float | None = None
    scoring: ScoringMode = ScoringMode.PARTIAL

    def __post_init__(self) -> None:
        self.accepted_answers = tuple(a for a in self.accepted_answers if a.strip())
        if self.fuzzy_threshold is not None and not 0.0 < self.fuzzy_threshold <= 1.0:
            raise ValidationError("fuzzy_threshold must be within (0.0, 1.0]")

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "accepted_answers": list(self.accepted_answers),
            "scoring": self.scoring.value,
        }
        if self.case_sensitive:
            data["case_sensitive"] = True
        if not self.ignore_punctuation:
            data["ignore_punctuation"] = False
        if not self.fold_accents:
            data["fold_accents"] = False
        if self.fuzzy_threshold is not None:
            data["fuzzy_threshold"] = self.fuzzy_threshold
        return data

    @classmethod
    def from_dict(cls, data: Mapping[str, Any] | None) -> FreeTextPayload:
        data = dict(data or {})
        threshold = data.get("fuzzy_threshold")
        return cls(
            accepted_answers=tuple(str(a) for a in data.get("accepted_answers", [])),
            case_sensitive=bool(data.get("case_sensitive", False)),
            ignore_punctuation=bool(data.get("ignore_punctuation", True)),
            fold_accents=bool(data.get("fold_accents", True)),
            fuzzy_threshold=None if threshold is None else float(threshold),
            scoring=ScoringMode(data.get("scoring", ScoringMode.PARTIAL.value)),
        )


@dataclass(slots=True)
class EstimationPayload(Payload):
    """Estimation of a number with relative or absolute tolerance (D5)."""

    target: float
    unit: str = ""
    tolerance_kind: str = "relative"  # "relative" (percent) | "absolute"
    tolerance: float = 10.0
    scoring: EstimationScoring = EstimationScoring.TOLERANCE_BAND
    decay_distance: float | None = None

    def __post_init__(self) -> None:
        self.scoring = EstimationScoring(self.scoring)  # accepts "closest_wins" as well
        if self.tolerance_kind not in ("relative", "absolute"):
            raise ValidationError(
                f"tolerance_kind must be 'relative' or 'absolute', got {self.tolerance_kind!r}"
            )
        if self.tolerance <= 0:
            raise ValidationError("tolerance must be greater than 0")
        if self.scoring is EstimationScoring.LINEAR_DECAY and (
            self.decay_distance is None or self.decay_distance <= 0
        ):
            raise ValidationError("linear_decay scoring requires 'decay_distance' > 0")

    def absolute_tolerance(self) -> float:
        """Tolerance in the unit of the target."""
        if self.tolerance_kind == "absolute":
            return self.tolerance
        if self.target == 0:
            return self.tolerance  # percent of zero is undefined -> absolute fallback
        return abs(self.tolerance) / 100.0 * abs(self.target)

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "target": self.target,
            "tolerance_kind": self.tolerance_kind,
            "tolerance": self.tolerance,
            "scoring": self.scoring.value,
        }
        if self.unit:
            data["unit"] = self.unit
        if self.decay_distance is not None:
            data["decay_distance"] = self.decay_distance
        return data

    @classmethod
    def from_dict(cls, data: Mapping[str, Any] | None) -> EstimationPayload:
        data = dict(data or {})
        try:
            target = float(data["target"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValidationError(
                "estimation question needs a numeric 'target'"
            ) from exc
        decay = data.get("decay_distance")
        return cls(
            target=target,
            unit=str(data.get("unit", "")),
            tolerance_kind=str(data.get("tolerance_kind", "relative")),
            tolerance=float(data.get("tolerance", 10.0)),
            scoring=EstimationScoring(
                data.get("scoring", EstimationScoring.TOLERANCE_BAND.value)
            ),
            decay_distance=None if decay is None else float(decay),
        )


@dataclass(slots=True, frozen=True)
class QuestionType:
    """Registration entry of one question type."""

    type_id: str
    label: str
    payload_class: type[Payload]

    def build_payload(self, data: Mapping[str, Any] | None) -> Payload:
        return self.payload_class.from_dict(data)


class QuestionTypeRegistry:
    """Collection of known question types; open for extension (5.2)."""

    def __init__(self, types: Sequence[QuestionType] = ()) -> None:
        self._types: dict[str, QuestionType] = {}
        for question_type in types:
            self.register(question_type)

    def register(self, question_type: QuestionType) -> None:
        type_id = question_type.type_id.strip()
        if not type_id:
            raise ValidationError("question type id must not be empty")
        if type_id in self._types:
            raise ValidationError(f"question type '{type_id}' is already registered")
        self._types[type_id] = question_type

    def get(self, type_id: str) -> QuestionType:
        try:
            return self._types[type_id]
        except KeyError as exc:
            raise UnknownQuestionType(
                f"unknown question type {type_id!r}; known types: {sorted(self._types)}"
            ) from exc

    def copy(self) -> QuestionTypeRegistry:
        return QuestionTypeRegistry(list(self._types.values()))

    def ids(self) -> tuple[str, ...]:
        return tuple(self._types)

    def __contains__(self, type_id: object) -> bool:
        return type_id in self._types

    def __iter__(self) -> Iterator[QuestionType]:
        return iter(self._types.values())

    def __len__(self) -> int:
        return len(self._types)


def default_registry() -> QuestionTypeRegistry:
    """Registry with the standard question types (5.1/5.2)."""
    return QuestionTypeRegistry(
        [
            QuestionType("single_choice", "Single choice", SingleChoicePayload),
            QuestionType("multiple_choice", "Multiple choice", MultipleChoicePayload),
            QuestionType("free_text", "Free text", FreeTextPayload),
            QuestionType("estimation", "Estimation", EstimationPayload),
        ]
    )


#: Ready to use registry. Call :func:`default_registry` if you want to extend it.
DEFAULT_REGISTRY = default_registry()
