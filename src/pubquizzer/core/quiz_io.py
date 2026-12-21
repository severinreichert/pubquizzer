"""Human readable JSON import/export for quizzes and runs (project sheet 2.2).

File formats
------------
``*.pubquiz.json``      a quiz template (library entry, shareable single file)
``*.pubquizrun.json``   a running quiz: template snapshot + teams + scores

Both files start with ``kind`` and ``schema_version`` so the format can evolve
without breaking old files. Media is referenced by relative paths and stored
next to the JSON file (usually in ``assets/``).
"""

from __future__ import annotations

import json
import os
import tempfile
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from .errors import SchemaError
from .media import MediaRef
from .models import QuizRun, QuizTemplate, default_theme
from .question_types import DEFAULT_REGISTRY, QuestionTypeRegistry

#: Current format version. Bump it and add a migrator when the format changes.
SCHEMA_VERSION = 2
TEMPLATE_KIND = "pubquizzer.quiz_template"
RUN_KIND = "pubquizzer.quiz_run"
QUIZ_FILE_EXTENSION = ".pubquiz.json"
RUN_FILE_EXTENSION = ".pubquizrun.json"
ASSETS_FOLDER = "assets"


# --------------------------------------------------------------------------
# writing
# --------------------------------------------------------------------------
def _atomic_write(path: Path, text: str) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temp_name = tempfile.mkstemp(
        dir=str(path.parent), prefix=f".{path.name}.", suffix=".tmp"
    )
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
        os.replace(temp_name, path)
    except BaseException:
        Path(temp_name).unlink(missing_ok=True)
        raise
    return path


def dumps_quiz(template: QuizTemplate, registry: QuestionTypeRegistry | None = None) -> str:
    payload: dict[str, Any] = {
        "kind": TEMPLATE_KIND,
        "schema_version": SCHEMA_VERSION,
        **template.to_dict(),
    }
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


def save_quiz(
    template: QuizTemplate, path: str | Path, registry: QuestionTypeRegistry | None = None
) -> Path:
    """Write a quiz template as JSON (atomic, UTF-8, 2 space indent)."""
    return _atomic_write(Path(path), dumps_quiz(template, registry))


def dumps_run(run: QuizRun) -> str:
    payload: dict[str, Any] = {
        "kind": RUN_KIND,
        "schema_version": SCHEMA_VERSION,
        **run.to_dict(),
    }
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


def save_run(run: QuizRun, path: str | Path, registry: QuestionTypeRegistry | None = None) -> Path:
    """Write a running quiz (autosave target, 3.3)."""
    return _atomic_write(Path(path), dumps_run(run))


# --------------------------------------------------------------------------
# migrations
# --------------------------------------------------------------------------
def _migrate_v1_to_v2(quiz: dict[str, Any]) -> dict[str, Any]:
    """Schema 1 -> 2: 'single_choice' with several correct options becomes the
    separate question type 'multiple_choice'.
    """
    for round_ in quiz.get("rounds", []):
        for question in round_.get("questions", []):
            if question.get("type") != "single_choice":
                continue
            data = dict(question.get("data") or {})
            correct = data.pop("correct", [])
            if isinstance(correct, str):
                correct = [correct]
            correct = [str(cid) for cid in correct]
            multiple = bool(data.pop("multiple_correct", False)) or len(correct) > 1
            scoring = data.pop("scoring", None)
            question["data"] = data
            if multiple:
                question["type"] = "multiple_choice"
                question["data"]["correct"] = correct
                if scoring:
                    question["data"]["scoring"] = scoring
            else:
                question["data"]["correct"] = correct[0] if correct else ""
    return quiz


#: schema version -> migration to the next version
MIGRATIONS: dict[int, Callable[[dict[str, Any]], dict[str, Any]]] = {
    1: _migrate_v1_to_v2,
}


# --------------------------------------------------------------------------
# reading
# --------------------------------------------------------------------------
def _read_json(path: str | Path) -> dict[str, Any]:
    path = Path(path)
    try:
        with path.open(encoding="utf-8") as stream:
            data = json.load(stream)
    except json.JSONDecodeError as exc:
        raise SchemaError(f"{path.name} is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise SchemaError(f"{path.name} must contain a JSON object at the top level")
    return data


def _check_envelope(data: Mapping[str, Any], expected_kind: str, path: Path) -> dict[str, Any]:
    """Validate kind and schema version, migrate older files, return the data."""
    kind = data.get("kind")
    if kind != expected_kind:
        raise SchemaError(
            f"{path.name} has kind {kind!r}, expected {expected_kind!r}"
        )
    version = data.get("schema_version")
    if version is None:
        raise SchemaError(f"{path.name} has no 'schema_version'")
    try:
        version = int(version)
    except (TypeError, ValueError) as exc:
        raise SchemaError(f"{path.name} has an invalid 'schema_version'") from exc
    if version > SCHEMA_VERSION:
        raise SchemaError(
            f"{path.name} uses schema version {version}, this build of Pubquizzer "
            f"supports up to version {SCHEMA_VERSION}"
        )
    while version < SCHEMA_VERSION:
        migration = MIGRATIONS.get(version)
        if migration is None:
            raise SchemaError(
                f"{path.name} uses schema version {version} and no migration to "
                f"version {version + 1} is available"
            )
        quiz = data.get("quiz") if expected_kind == RUN_KIND else data
        if not isinstance(quiz, dict):
            raise SchemaError(f"{path.name} has no quiz data to migrate")
        quiz = migration(quiz)
        data = {**data, "quiz": quiz} if expected_kind == RUN_KIND else quiz
        version += 1
    return data


def loads_quiz(text: str, registry: QuestionTypeRegistry | None = None) -> QuizTemplate:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise SchemaError(f"quiz file is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise SchemaError("quiz file must contain a JSON object at the top level")
    data = _check_envelope(data, TEMPLATE_KIND, Path("<string>"))
    return QuizTemplate.from_dict(data, registry or DEFAULT_REGISTRY)


def load_quiz(
    path: str | Path, registry: QuestionTypeRegistry | None = None
) -> QuizTemplate:
    path = Path(path)
    data = _read_json(path)
    data = _check_envelope(data, TEMPLATE_KIND, path)
    return QuizTemplate.from_dict(data, registry or DEFAULT_REGISTRY)


def loads_run(text: str, registry: QuestionTypeRegistry | None = None) -> QuizRun:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise SchemaError(f"run file is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise SchemaError("run file must contain a JSON object at the top level")
    data = _check_envelope(data, RUN_KIND, Path("<string>"))
    return QuizRun.from_dict(data, registry or DEFAULT_REGISTRY)


def load_run(path: str | Path, registry: QuestionTypeRegistry | None = None) -> QuizRun:
    path = Path(path)
    data = _read_json(path)
    data = _check_envelope(data, RUN_KIND, path)
    return QuizRun.from_dict(data, registry or DEFAULT_REGISTRY)


# --------------------------------------------------------------------------
# media helpers
# --------------------------------------------------------------------------
def iter_media(template: QuizTemplate) -> tuple[MediaRef, ...]:
    """All media referenced by a quiz (questions, options and themes)."""
    found: list[MediaRef] = []

    def add_theme(theme: Any) -> None:
        if theme is not None and theme.media is not None:
            found.append(theme.media)

    add_theme(template.theme)
    for round_ in template.rounds:
        add_theme(round_.theme)
        for question in round_.questions:
            if question.media is not None:
                found.append(question.media)
            options = getattr(question.payload, "options", ())
            for option in options:
                if option.media is not None:
                    found.append(option.media)
    unique: dict[tuple[str, str], MediaRef] = {}
    for ref in found:
        unique[(ref.kind, ref.path)] = ref
    return tuple(unique.values())


def missing_media(template: QuizTemplate, base_dir: str | Path) -> tuple[str, ...]:
    """Media paths that do not exist relative to ``base_dir`` (the quiz folder)."""
    base = Path(base_dir)
    return tuple(
        ref.path for ref in iter_media(template) if not (base / ref.path).exists()
    )


def empty_template(title: str = "Neues Quiz", quiz_id: str | None = None) -> QuizTemplate:
    """Starter template used by the creator view (3.2)."""
    return QuizTemplate(id=quiz_id or "quiz-new", title=title, theme=default_theme())
