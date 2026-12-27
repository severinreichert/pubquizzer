"""Domain model: quizzes, rounds, questions, teams and live quiz runs.

Pure Python, no UI and no file access - see project sheet 7.1.
"""

from __future__ import annotations

import copy
import re
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from .errors import ValidationError
from .media import MediaRef
from .question_types import Payload, QuestionTypeRegistry
from .rounding import round_score

_HEX_COLOR = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


def new_id(prefix: str) -> str:
    """Return a short unique id such as ``q-1f3c9a2b``."""
    return f"{prefix}-{uuid4().hex[:8]}"


def utc_now() -> str:
    """Current time as ISO-8601 string in UTC."""
    return datetime.now(UTC).replace(microsecond=0).isoformat()


def _check_color(value: str, name: str) -> None:
    if value and not _HEX_COLOR.match(value):
        raise ValidationError(f"{name} must be a hex colour like '#A8D5BA' or empty")


def _check_positive(value: Any, name: str) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
        raise ValidationError(f"{name} must be a positive number, got {value!r}")


def _check_text(value: Any, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{name} must be a non-empty string")
    return value


@dataclass(slots=True)
class RoundTheme:
    """Pastel colour scheme (6.1/6.2).

    Empty values inherit from the quiz level theme, so a round only stores what
    it actually overrides.
    """

    background: str = ""
    foreground: str = ""
    accent: str = ""
    font: str = ""
    media: MediaRef | None = None

    def __post_init__(self) -> None:
        for name in ("background", "foreground", "accent"):
            _check_color(getattr(self, name), f"theme.{name}")

    def is_empty(self) -> bool:
        return not (
            self.background
            or self.foreground
            or self.accent
            or self.font
            or self.media
        )

    def resolve(self, fallback: RoundTheme) -> RoundTheme:
        """Return a fully specified theme, filling gaps from ``fallback``."""
        return RoundTheme(
            background=self.background or fallback.background,
            foreground=self.foreground or fallback.foreground,
            accent=self.accent or fallback.accent,
            font=self.font or fallback.font,
            media=self.media or fallback.media,
        )

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {}
        for name in ("background", "foreground", "accent", "font"):
            value = getattr(self, name)
            if value:
                data[name] = value
        if self.media is not None:
            data["media"] = self.media.to_dict()
        return data

    @classmethod
    def from_dict(cls, data: Mapping[str, Any] | None) -> RoundTheme:
        data = dict(data or {})
        media = data.get("media")
        return cls(
            background=str(data.get("background", "")),
            foreground=str(data.get("foreground", "")),
            accent=str(data.get("accent", "")),
            font=str(data.get("font", "")),
            media=MediaRef.from_dict(media) if media else None,
        )


def default_theme() -> RoundTheme:
    """Pastel default theme for a new quiz."""
    return RoundTheme(background="#FDF6EC", foreground="#3B3B3B", accent="#A8D5BA")


@dataclass(slots=True)
class Question:
    """One question of a round.

    ``points`` is the base value, ``weight`` a multiplier for this instance
    (5.3), so ``max_points = points * weight``.
    """

    id: str
    type: str
    payload: Payload
    prompt: str = ""
    points: float = 1.0
    weight: float = 1.0
    media: MediaRef | None = None
    notes: str = ""

    def __post_init__(self) -> None:
        _check_text(self.id, "question id")
        _check_text(self.type, "question type")
        _check_text(self.prompt, f"question '{self.id}' prompt")
        _check_positive(self.points, f"question '{self.id}' points")
        _check_positive(self.weight, f"question '{self.id}' weight")
        if not isinstance(self.payload, Payload):
            raise ValidationError(f"question '{self.id}' needs a question-type payload")

    @property
    def max_points(self) -> float:
        return self.points * self.weight

    def validate_with(self, registry: QuestionTypeRegistry) -> None:
        question_type = registry.get(self.type)  # raises UnknownQuestionType
        if not isinstance(self.payload, question_type.payload_class):
            raise ValidationError(
                f"question '{self.id}' of type '{self.type}' expects a "
                f"{question_type.payload_class.__name__} payload"
            )

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "id": self.id,
            "type": self.type,
            "prompt": self.prompt,
            "points": self.points,
            "weight": self.weight,
        }
        if self.media is not None:
            data["media"] = self.media.to_dict()
        if self.notes:
            data["notes"] = self.notes
        data["data"] = self.payload.to_dict()
        return data

    @classmethod
    def from_dict(cls, data: Mapping[str, Any], registry: QuestionTypeRegistry) -> Question:
        data = dict(data)
        question_id = str(data.get("id", ""))
        type_id = str(data.get("type", ""))
        question_type = registry.get(type_id)
        media = data.get("media")
        try:
            points = float(data.get("points", 1.0))
            weight = float(data.get("weight", 1.0))
        except (TypeError, ValueError) as exc:
            raise ValidationError(
                f"question '{question_id}' has non-numeric points or weight"
            ) from exc
        question = cls(
            id=question_id,
            type=type_id,
            payload=question_type.build_payload(data.get("data")),
            prompt=str(data.get("prompt", "")),
            points=points,
            weight=weight,
            media=MediaRef.from_dict(media) if media else None,
            notes=str(data.get("notes", "")),
        )
        question.validate_with(registry)
        return question


@dataclass(slots=True)
class Round:
    """A round bundles questions, optionally themed and timed (4, 10, 11)."""

    id: str
    title: str = ""
    questions: tuple[Question, ...] = ()
    theme: RoundTheme = field(default_factory=RoundTheme)
    duration_seconds: int | None = None

    def __post_init__(self) -> None:
        _check_text(self.id, "round id")
        self.questions = tuple(self.questions)
        ids = [question.id for question in self.questions]
        if len(set(ids)) != len(ids):
            raise ValidationError(f"round '{self.id}' contains duplicate question ids")
        if self.duration_seconds is not None and (
            isinstance(self.duration_seconds, bool)
            or not isinstance(self.duration_seconds, int)
            or self.duration_seconds <= 0
        ):
            raise ValidationError(
                f"round '{self.id}' duration_seconds must be a positive integer or null"
            )

    @property
    def question_ids(self) -> tuple[str, ...]:
        return tuple(question.id for question in self.questions)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "duration_seconds": self.duration_seconds,
            "theme": self.theme.to_dict(),
            "questions": [question.to_dict() for question in self.questions],
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any], registry: QuestionTypeRegistry) -> Round:
        data = dict(data)
        duration = data.get("duration_seconds")
        return cls(
            id=str(data.get("id", "")),
            title=str(data.get("title", "")),
            questions=tuple(
                Question.from_dict(q, registry) for q in data.get("questions", [])
            ),
            theme=RoundTheme.from_dict(data.get("theme")),
            duration_seconds=None if duration is None else int(duration),
        )


@dataclass(slots=True)
class QuizTemplate:
    """A reusable quiz: rounds, questions and the default theme.

    This is the object that is stored in the library and shared as a single
    JSON file (2.1, 2.2).
    """

    id: str
    title: str
    rounds: tuple[Round, ...] = ()
    author: str = ""
    description: str = ""
    theme: RoundTheme = field(default_factory=default_theme)

    def __post_init__(self) -> None:
        _check_text(self.id, "quiz id")
        _check_text(self.title, "quiz title")
        self.rounds = tuple(self.rounds)
        round_ids = [round_.id for round_ in self.rounds]
        if len(set(round_ids)) != len(round_ids):
            raise ValidationError("round ids must be unique")
        question_ids = list(self.question_ids())
        if len(set(question_ids)) != len(question_ids):
            raise ValidationError("question ids must be unique within a quiz")

    # -- queries ---------------------------------------------------------
    def iter_questions(self) -> Iterator[Question]:
        for round_ in self.rounds:
            yield from round_.questions

    def question_ids(self) -> tuple[str, ...]:
        return tuple(question.id for question in self.iter_questions())

    def question(self, question_id: str) -> Question:
        for question in self.iter_questions():
            if question.id == question_id:
                return question
        raise ValidationError(f"unknown question id '{question_id}'")

    def round_of(self, question_id: str) -> Round | None:
        for round_ in self.rounds:
            if question_id in round_.question_ids:
                return round_
        return None

    def total_max_points(self) -> float:
        return sum(question.max_points for question in self.iter_questions())

    def question_count(self) -> int:
        return sum(len(round_.questions) for round_ in self.rounds)

    def snapshot(self) -> QuizTemplate:
        """Deep copy - used to freeze a template inside a running quiz (3.3)."""
        return copy.deepcopy(self)

    def validate_with(self, registry: QuestionTypeRegistry) -> None:
        for question in self.iter_questions():
            question.validate_with(registry)

    # -- serialisation ---------------------------------------------------
    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "id": self.id,
            "title": self.title,
            "author": self.author,
            "description": self.description,
            "theme": self.theme.to_dict(),
            "rounds": [round_.to_dict() for round_ in self.rounds],
        }
        return data

    @classmethod
    def from_dict(cls, data: Mapping[str, Any], registry: QuestionTypeRegistry) -> QuizTemplate:
        data = dict(data)
        quiz = cls(
            id=str(data.get("id", "")),
            title=str(data.get("title", "")),
            rounds=tuple(
                Round.from_dict(r, registry) for r in data.get("rounds", [])
            ),
            author=str(data.get("author", "")),
            description=str(data.get("description", "")),
            theme=RoundTheme.from_dict(data.get("theme")),
        )
        quiz.validate_with(registry)
        return quiz


@dataclass(slots=True)
class Team:
    """A competing team (8: only teams, no player names)."""

    id: str
    name: str
    color: str = "#A8D5BA"

    def __post_init__(self) -> None:
        _check_text(self.id, "team id")
        _check_text(self.name, "team name")
        _check_color(self.color, "team color")

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "name": self.name, "color": self.color}

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Team:
        data = dict(data)
        return cls(
            id=str(data.get("id", "")),
            name=str(data.get("name", "")),
            color=str(data.get("color", "#A8D5BA")),
        )


@dataclass(slots=True)
class AnswerRecord:
    """Scores of all teams for one question of a running quiz."""

    question_id: str
    scores: dict[str, float] = field(default_factory=dict)
    notes: str = ""

    def __post_init__(self) -> None:
        _check_text(self.question_id, "answer record question_id")
        self.scores = dict(self.scores)
        for team_id, value in self.scores.items():
            if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
                raise ValidationError(
                    f"score for team '{team_id}' on question '{self.question_id}' must be >= 0"
                )

    def score(self, team_id: str) -> float:
        return float(self.scores.get(team_id, 0.0))

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "question_id": self.question_id,
            "scores": {k: v for k, v in self.scores.items()},
        }
        if self.notes:
            data["notes"] = self.notes
        return data

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> AnswerRecord:
        data = dict(data)
        return cls(
            question_id=str(data.get("question_id", "")),
            scores={str(k): float(v) for k, v in dict(data.get("scores", {})).items()},
            notes=str(data.get("notes", "")),
        )


@dataclass(slots=True, frozen=True)
class LeaderboardRow:
    """One row of the final ranking; equal totals share a rank (1, 1, 3)."""

    rank: int
    team: Team
    total: float


@dataclass(slots=True)
class QuizRun:
    """A live quiz: snapshot of the template plus teams and scores (3.3).

    The run stores its own copy of the quiz, therefore it can be edited and
    resumed later without touching the template (8: reeditable, autosave).
    """

    template_id: str
    template_title: str
    quiz: QuizTemplate
    teams: tuple[Team, ...] = ()
    records: dict[str, AnswerRecord] = field(default_factory=dict)
    current_question_id: str | None = None
    started_at: str | None = None
    updated_at: str | None = None
    finished_at: str | None = None

    def __post_init__(self) -> None:
        _check_text(self.template_id, "run template_id")
        self.teams = tuple(self.teams)
        self.records = dict(self.records)
        ids = [team.id for team in self.teams]
        if len(set(ids)) != len(ids):
            raise ValidationError("team ids must be unique")
        names = [team.name.casefold() for team in self.teams]
        if len(set(names)) != len(names):
            raise ValidationError("team names must be unique")

    @classmethod
    def from_template(
        cls,
        template: QuizTemplate,
        teams: list[Team] | tuple[Team, ...],
        *,
        started: bool = False,
    ) -> QuizRun:
        """Create a run from a template, snapshotting the quiz."""
        now = utc_now()
        return cls(
            template_id=template.id,
            template_title=template.title,
            quiz=template.snapshot(),
            teams=tuple(teams),
            started_at=now if started else None,
        )

    # -- questions / teams ------------------------------------------------
    @property
    def team_ids(self) -> tuple[str, ...]:
        return tuple(team.id for team in self.teams)

    def team(self, team_id: str) -> Team:
        for team in self.teams:
            if team.id == team_id:
                return team
        raise ValidationError(f"unknown team id '{team_id}'")

    def add_team(self, name: str, color: str = "#A8D5BA") -> Team:
        """Add a team mid-run (host action, Q7); returns the new team."""
        name = name.strip()
        _check_text(name, "team name")
        if any(team.name.casefold() == name.casefold() for team in self.teams):
            raise ValidationError(f"team '{name}' already exists")
        team = Team(id=new_id("team"), name=name, color=color)
        self.teams = self.teams + (team,)
        self.touch()
        return team

    def record(self, question_id: str) -> AnswerRecord:
        """Return (creating if needed) the answer record of a question."""
        if question_id not in self.quiz.question_ids():
            raise ValidationError(f"unknown question id '{question_id}'")
        existing = self.records.get(question_id)
        if existing is None:
            existing = AnswerRecord(question_id=question_id)
            self.records[question_id] = existing
        return existing

    def set_score(
        self,
        question_id: str,
        team_id: str,
        points: float,
        *,
        allow_bonus: bool = False,
    ) -> None:
        """Enter the score of one team for one question (host entered, 8)."""
        question = self.quiz.question(question_id)
        if team_id not in self.team_ids:
            raise ValidationError(f"unknown team id '{team_id}'")
        if isinstance(points, bool) or not isinstance(points, (int, float)) or points < 0:
            raise ValidationError("points must be a number >= 0")
        if points > question.max_points and not allow_bonus:
            raise ValidationError(
                f"{points} points exceed the maximum of {question.max_points} for "
                f"question '{question_id}' (use allow_bonus for bonus points)"
            )
        record = self.record(question_id)
        record.scores[team_id] = round_score(points)
        self.touch()

    def record_scores(
        self,
        question_id: str,
        scores: Mapping[str, float],
        *,
        notes: str = "",
        allow_bonus: bool = False,
    ) -> None:
        """Enter scores for several teams at once (automatic suggestion helper)."""
        question = self.quiz.question(question_id)
        for team_id, points in scores.items():
            if team_id not in self.team_ids:
                raise ValidationError(f"unknown team id '{team_id}'")
            if isinstance(points, bool) or not isinstance(points, (int, float)) or points < 0:
                raise ValidationError("points must be a number >= 0")
            if points > question.max_points and not allow_bonus:
                raise ValidationError(
                    f"{points} points exceed the maximum of {question.max_points} "
                    f"for question '{question_id}'"
                )
        record = self.record(question_id)
        record.scores.update({str(k): round_score(v) for k, v in scores.items()})
        if notes:
            record.notes = notes
        self.touch()

    def fill_max_suggestions(self, question_id: str, *, only_empty: bool = True) -> int:
        """Automatic suggestion (Q6): pre-fill scores with the question's max
        points. Returns how many team scores were filled; ``only_empty`` keeps
        scores the host already entered (Q7 corrections stay untouched).
        """
        question = self.quiz.question(question_id)
        record = self.record(question_id)
        filled = 0
        for team_id in self.team_ids:
            if only_empty and team_id in record.scores:
                continue
            self.set_score(question_id, team_id, question.max_points)
            filled += 1
        return filled

    def clear_scores(self, question_id: str | None = None) -> None:
        """Reset all scores or the scores of a single question."""
        if question_id is None:
            self.records.clear()
        else:
            self.records.pop(question_id, None)
        self.touch()

    # -- results ----------------------------------------------------------
    def team_total(self, team_id: str) -> float:
        """Sum of all scores of a team, rounded to two decimals (Q2)."""
        return round_score(sum(record.score(team_id) for record in self.records.values()))

    def totals(self) -> dict[str, float]:
        return {team.id: self.team_total(team.id) for team in self.teams}

    def leaderboard(self) -> tuple[LeaderboardRow, ...]:
        """Ranking, highest score first, equal totals share a rank."""
        scored = sorted(
            self.totals().items(),
            key=lambda item: (-item[1], self.team(item[0]).name.casefold(), item[0]),
        )
        rows: list[LeaderboardRow] = []
        rank = 0
        previous: float | None = None
        for position, (team_id, total) in enumerate(scored, start=1):
            if previous is None or total < previous:
                rank = position
                previous = total
            rows.append(LeaderboardRow(rank=rank, team=self.team(team_id), total=total))
        return tuple(rows)

    # -- lifecycle ---------------------------------------------------------
    def touch(self) -> None:
        self.updated_at = utc_now()

    @property
    def is_finished(self) -> bool:
        return self.finished_at is not None

    def start(self) -> None:
        self.started_at = self.started_at or utc_now()
        self.touch()

    def finish(self) -> None:
        self.finished_at = utc_now()
        self.touch()

    def reopen(self) -> None:
        self.finished_at = None
        self.touch()

    def to_dict(self) -> dict[str, Any]:
        return {
            "run": {
                "template_id": self.template_id,
                "template_title": self.template_title,
                "teams": [team.to_dict() for team in self.teams],
                "records": [record.to_dict() for record in self.records.values()],
                "current_question_id": self.current_question_id,
                "started_at": self.started_at,
                "updated_at": self.updated_at,
                "finished_at": self.finished_at,
            },
            "quiz": self.quiz.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any], registry: QuestionTypeRegistry) -> QuizRun:
        data = dict(data)
        run_data = dict(data.get("run", {}))
        quiz = QuizTemplate.from_dict(data.get("quiz", {}), registry)
        run = cls(
            template_id=str(run_data.get("template_id", "")),
            template_title=str(run_data.get("template_title", "")),
            quiz=quiz,
            teams=tuple(Team.from_dict(t) for t in run_data.get("teams", [])),
            records={
                record.question_id: record
                for record in (
                    AnswerRecord.from_dict(r) for r in run_data.get("records", [])
                )
            },
            current_question_id=run_data.get("current_question_id"),
            started_at=run_data.get("started_at"),
            updated_at=run_data.get("updated_at"),
            finished_at=run_data.get("finished_at"),
        )
        return run
