"""Library folder handling: scan, import, export, delete, settings (step 2).

Pure logic, no Qt imports (7.1). The library is a user chosen folder
(D2) that contains quiz templates (``*.pubquiz.json``) and running quizzes
(``*.pubquizrun.json``). Media lives next to the JSON files, usually in an
``assets/`` subfolder.

Settings are stored as JSON in the platform user-config directory:

* Linux:   ``~/.config/pubquizzer/settings.json`` (respects ``XDG_CONFIG_HOME``)
* Windows: ``%APPDATA%\\Pubquizzer\\settings.json``
* macOS:   ``~/Library/Application Support/Pubquizzer/settings.json``
"""

from __future__ import annotations

import json
import os
import re
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

from .errors import PubquizzerError
from .models import QuizRun, QuizTemplate, Team, new_id
from .quiz_io import (
    QUIZ_FILE_EXTENSION,
    RUN_FILE_EXTENSION,
    RUN_KIND,
    TEMPLATE_KIND,
    empty_template,
    iter_media,
    load_quiz,
    load_run,
    save_quiz,
    save_run,
)
from .themes import DEFAULT_FONT_PT, DEFAULT_STYLE, check_font_pt, check_style

#: kind values used by :class:`LibraryEntry`
KIND_QUIZ = "quiz"
KIND_RUN = "run"

SUPPORTED_EXTENSIONS = (QUIZ_FILE_EXTENSION, RUN_FILE_EXTENSION)

#: name of the settings file inside the platform config directory
SETTINGS_FILENAME = "settings.json"
DEFAULT_LANGUAGE = "en"
SUPPORTED_LANGUAGES = ("en", "de")


# --------------------------------------------------------------------------
# settings
# --------------------------------------------------------------------------
def config_dir(app_name: str = "pubquizzer") -> Path:
    """Platform specific user configuration directory (never inside the repo)."""
    if sys.platform.startswith("win"):
        base = Path(os.environ.get("APPDATA") or Path.home())
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / app_name


@dataclass(slots=True)
class Settings:
    """Persisted user settings (2.1, D2)."""

    library_folder: Path | None = None
    language: str = DEFAULT_LANGUAGE
    #: optional debounced autosave in the creator (step 3, D20; off by default)
    autosave: bool = False
    #: presenter presentation style and base font size (step 6)
    presenter_style: str = DEFAULT_STYLE
    presenter_font_pt: int = DEFAULT_FONT_PT

    def __post_init__(self) -> None:
        if self.language not in SUPPORTED_LANGUAGES:
            self.language = DEFAULT_LANGUAGE
        self.presenter_style = check_style(self.presenter_style)
        self.presenter_font_pt = check_font_pt(self.presenter_font_pt)


class SettingsStore:
    """Reads/writes :class:`Settings` as JSON in the platform config dir."""

    def __init__(self, directory: str | Path | None = None) -> None:
        self.directory = Path(directory) if directory is not None else config_dir()
        self.path = self.directory / SETTINGS_FILENAME

    def load(self) -> Settings:
        try:
            with self.path.open(encoding="utf-8") as stream:
                data = json.load(stream)
        except (OSError, json.JSONDecodeError):
            return Settings()
        if not isinstance(data, dict):
            return Settings()
        folder = data.get("library_folder")
        language = data.get("language", DEFAULT_LANGUAGE)
        return Settings(
            library_folder=Path(folder) if isinstance(folder, str) and folder else None,
            language=str(language),
            autosave=bool(data.get("autosave", False)),
            presenter_style=str(data.get("presenter_style", DEFAULT_STYLE)),
            presenter_font_pt=check_font_pt(data.get("presenter_font_pt", DEFAULT_FONT_PT)),
        )

    def save(self, settings: Settings) -> None:
        payload = {
            "library_folder": str(settings.library_folder) if settings.library_folder else None,
            "language": settings.language,
            "autosave": bool(settings.autosave),
            "presenter_style": settings.presenter_style,
            "presenter_font_pt": int(settings.presenter_font_pt),
        }
        self.directory.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_suffix(".tmp")
        with temp.open("w", encoding="utf-8", newline="\n") as stream:
            json.dump(payload, stream, indent=2, ensure_ascii=False)
            stream.write("\n")
        os.replace(temp, self.path)


# --------------------------------------------------------------------------
# library entries and scanning
# --------------------------------------------------------------------------
@dataclass(slots=True)
class LibraryEntry:
    """One file in the library folder with the metadata shown in the picker."""

    path: Path
    kind: str  # KIND_QUIZ or KIND_RUN
    title: str
    author: str = ""
    question_count: int = 0
    max_points: float = 0.0
    #: set when the file could not be read; the entry stays visible but marked
    error: str | None = None
    missing_media: tuple[str, ...] = ()

    @property
    def readable(self) -> bool:
        return self.error is None


def _entry_from_quiz(path: Path, quiz: QuizTemplate) -> LibraryEntry:
    return LibraryEntry(
        path=path,
        kind=KIND_QUIZ,
        title=quiz.title,
        author=quiz.author,
        question_count=quiz.question_count(),
        max_points=quiz.total_max_points(),
        missing_media=_missing_media(quiz, path.parent),
    )


def _entry_from_run(path: Path, run: QuizRun) -> LibraryEntry:
    return LibraryEntry(
        path=path,
        kind=KIND_RUN,
        title=run.template_title or run.quiz.title,
        author=run.quiz.author,
        question_count=run.quiz.question_count(),
        max_points=run.quiz.total_max_points(),
        missing_media=_missing_media(run.quiz, path.parent),
    )


def _missing_media(quiz: QuizTemplate, base_dir: Path) -> tuple[str, ...]:
    return tuple(ref.path for ref in iter_media(quiz) if not (base_dir / ref.path).exists())


def _read_entry(path: Path) -> LibraryEntry:
    """Load one file; unreadable files become visible error entries."""
    try:
        with path.open(encoding="utf-8") as stream:
            data = json.load(stream)
        kind = data.get("kind") if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError) as exc:
        return LibraryEntry(path=path, kind=KIND_QUIZ, title=path.name, error=str(exc))
    try:
        if kind == RUN_KIND:
            return _entry_from_run(path, load_run(path))
        if kind == TEMPLATE_KIND:
            return _entry_from_quiz(path, load_quiz(path))
        raise PubquizzerError(f"unknown kind {kind!r}")
    except PubquizzerError as exc:
        title = path.name
        if isinstance(data, dict) and isinstance(data.get("title"), str):
            title = data["title"]
        return LibraryEntry(path=path, kind=KIND_QUIZ, title=title, error=str(exc))


@dataclass(slots=True)
class LibraryScan:
    """Result of scanning the library folder (templates and runs in sections)."""

    folder: Path | None
    quizzes: tuple[LibraryEntry, ...] = ()
    runs: tuple[LibraryEntry, ...] = ()

    @property
    def entries(self) -> tuple[LibraryEntry, ...]:
        return self.quizzes + self.runs

    def entry(self, path: Path) -> LibraryEntry | None:
        for entry in self.entries:
            if entry.path == path:
                return entry
        return None


def scan_library(folder: str | Path | None) -> LibraryScan:
    """Scan the library folder (top level only) for quiz and run files."""
    if folder is None:
        return LibraryScan(folder=None)
    folder = Path(folder)
    if not folder.is_dir():
        return LibraryScan(folder=folder)
    quizzes: list[LibraryEntry] = []
    runs: list[LibraryEntry] = []
    for path in sorted(folder.iterdir(), key=lambda p: p.name.casefold()):
        if not path.is_file() or not path.name.endswith(SUPPORTED_EXTENSIONS):
            continue
        entry = _read_entry(path)
        (runs if entry.kind == KIND_RUN else quizzes).append(entry)
    quizzes.sort(key=lambda e: (not e.readable, e.title.casefold(), e.path.name))
    runs.sort(key=lambda e: (not e.readable, e.title.casefold(), e.path.name))
    return LibraryScan(folder=folder, quizzes=tuple(quizzes), runs=tuple(runs))


# --------------------------------------------------------------------------
# file name helpers
# --------------------------------------------------------------------------
_SLUG_RE = re.compile(r"[^a-z0-9_-]+")


def slugify(title: str, fallback: str = "quiz") -> str:
    """File-name safe slug for a quiz title, e.g. 'Beispiel-Quiz!' -> 'beispiel-quiz'."""
    slug = _SLUG_RE.sub("-", title.casefold()).strip("-")
    slug = re.sub(r"-{2,}", "-", slug)
    return slug or fallback


def unique_path(folder: str | Path, name: str) -> Path:
    """Return ``folder/name`` or a free variant like ``name (2).pubquiz.json``."""
    folder = Path(folder)
    target = folder / name
    if not target.exists():
        return target
    # compound extensions first ("x.pubquiz.json"), then a plain suffix
    stem, extension = name, ""
    for compound in SUPPORTED_EXTENSIONS:
        if name.endswith(compound):
            stem, extension = name[: -len(compound)], compound
            break
    else:
        stem, _, suffix = name.rpartition(".")
        stem, extension = (stem or name), (f".{suffix}" if suffix else "")
    counter = 2
    while True:
        candidate = folder / f"{stem} ({counter}){extension}"
        if not candidate.exists():
            return candidate
        counter += 1


# --------------------------------------------------------------------------
# import / export / delete / create
# --------------------------------------------------------------------------
def _detect_kind(path: Path) -> tuple[str, QuizTemplate | QuizRun]:
    with path.open(encoding="utf-8") as stream:
        data = json.load(stream)
    if not isinstance(data, dict):
        raise PubquizzerError(f"{path.name} does not contain a JSON object")
    kind = data.get("kind")
    if kind == TEMPLATE_KIND:
        return KIND_QUIZ, load_quiz(path)
    if kind == RUN_KIND:
        return KIND_RUN, load_run(path)
    raise PubquizzerError(f"{path.name} is not a Pubquizzer quiz or run file")


def _quiz_of(loaded: QuizTemplate | QuizRun) -> QuizTemplate:
    return loaded.quiz if isinstance(loaded, QuizRun) else loaded


def _copy_media(
    quiz: QuizTemplate, source_dir: Path, target_dir: Path
) -> tuple[list[str], list[str]]:
    """Copy referenced media files from source to target; return (copied, missing)."""
    copied: list[str] = []
    missing: list[str] = []
    seen: set[str] = set()
    for ref in iter_media(quiz):
        if ref.path in seen:
            continue
        seen.add(ref.path)
        source = source_dir / ref.path
        target = target_dir / ref.path
        if not source.is_file():
            missing.append(ref.path)
        elif source.resolve() != target.resolve():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            copied.append(ref.path)
    return copied, missing


@dataclass(slots=True)
class TransferResult:
    """Outcome of an import or export: target file plus media bookkeeping."""

    path: Path
    media_copied: tuple[str, ...] = ()
    media_missing: tuple[str, ...] = ()


def import_file(source: str | Path, folder: str | Path) -> TransferResult:
    """Copy a quiz/run file into the library folder, including its media.

    The file keeps its name; on collision a `` (2)`` variant is used. Media is
    resolved relative to the source file's folder.
    """
    source = Path(source)
    folder = Path(folder)
    if not source.is_file():
        raise PubquizzerError(f"{source} is not a file")
    kind, loaded = _detect_kind(source)  # validates the file before copying
    folder.mkdir(parents=True, exist_ok=True)
    target = unique_path(folder, source.name)
    shutil.copy2(source, target)
    copied, missing = _copy_media(_quiz_of(loaded), source.parent, target.parent)
    return TransferResult(path=target, media_copied=tuple(copied), media_missing=tuple(missing))


def export_file(path: str | Path, target_folder: str | Path) -> TransferResult:
    """Copy a quiz/run file out of the library, including its media."""
    path = Path(path)
    target_folder = Path(target_folder)
    if not path.is_file():
        raise PubquizzerError(f"{path} is not a file")
    _, loaded = _detect_kind(path)
    target_folder.mkdir(parents=True, exist_ok=True)
    target = unique_path(target_folder, path.name)
    shutil.copy2(path, target)
    copied, missing = _copy_media(_quiz_of(loaded), path.parent, target.parent)
    return TransferResult(path=target, media_copied=tuple(copied), media_missing=tuple(missing))


def delete_file(path: str | Path) -> None:
    """Delete a library file. Media folders are shared and never touched."""
    Path(path).unlink(missing_ok=True)


#: pastel default colours cycled across teams (design pass is step 6)
TEAM_COLORS = ("#A8D5BA", "#F6C6C1", "#BFD7EA", "#FCE8B2", "#D7C7E8", "#C9E4CA")


def start_run(
    folder: str | Path, template_path: str | Path, team_names: list[str] | tuple[str, ...]
) -> Path:
    """Create a ``*.pubquizrun.json`` from a template with the given teams (Q5).

    The template is snapshotted, so later template edits do not affect the run
    (3.3). Returns the path of the new run file; the run starts immediately.
    """
    folder = Path(folder)
    template_path = Path(template_path)
    template = load_quiz(template_path)
    names = [name.strip() for name in team_names]
    if not any(names):
        raise PubquizzerError("a run needs at least one team with a name")
    lowered = [name.casefold() for name in names if name]
    if len(set(lowered)) != len(lowered):
        raise PubquizzerError("team names must be unique")
    folder.mkdir(parents=True, exist_ok=True)
    teams = tuple(
        Team(id=new_id("team"), name=name, color=TEAM_COLORS[index % len(TEAM_COLORS)])
        for index, name in enumerate(names)
        if name
    )
    run = QuizRun.from_template(template, teams, started=True)
    name = unique_path(folder, f"{slugify(template.title)}{RUN_FILE_EXTENSION}").name
    return save_run(run, folder / name)


def create_quiz(folder: str | Path, title: str = "Neues Quiz") -> Path:
    """Create a new empty template in the library folder; return its path."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    template = empty_template(title=title.strip() or "Neues Quiz", quiz_id=new_id("quiz"))
    name = unique_path(folder, f"{slugify(title)}{QUIZ_FILE_EXTENSION}").name
    return save_quiz(template, folder / name)
