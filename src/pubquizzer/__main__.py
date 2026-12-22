"""Command line entry point.

Running ``python -m pubquizzer`` starts the Qt desktop application (library
view from step 2 on). The CLI subcommands stay available for quick inspection
without a GUI.

Usage::

    python -m pubquizzer info examples/beispiel-quiz.pubquiz.json
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import APP_NAME, __version__
from .core.errors import PubquizzerError
from .core.quiz_io import load_quiz
from .core.scoring import known_scorers


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="pubquizzer", description=f"{APP_NAME} {__version__}")
    parser.add_argument("--version", action="version", version=f"{APP_NAME} {__version__}")
    subparsers = parser.add_subparsers(dest="command")

    info = subparsers.add_parser("info", help="show a summary of a quiz file")
    info.add_argument("file", type=Path)

    types = subparsers.add_parser("types", help="list question types with automatic scoring")
    types.add_argument("--verbose", action="store_true")

    gui = subparsers.add_parser("gui", help="start the desktop application (default)")
    gui.add_argument("--folder", type=Path, help="override the library folder for this run")
    return parser


def quiz_report(path: str | Path) -> str:
    """Human readable summary of a quiz file."""
    quiz = load_quiz(path)
    lines = [
        f"{quiz.title}  (id: {quiz.id})",
        f"author: {quiz.author or '-'}   questions: {quiz.question_count()}   "
        f"max points: {quiz.total_max_points():g}",
    ]
    for round_ in quiz.rounds:
        timer = f"{round_.duration_seconds}s" if round_.duration_seconds else "no timer"
        lines.append(f"- {round_.title or round_.id} ({len(round_.questions)} questions, {timer})")
        for question in round_.questions:
            lines.append(
                f"    [{question.type}] {question.prompt} "
                f"({question.max_points:g} points)"
            )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "info":
        try:
            print(quiz_report(args.file))
        except FileNotFoundError:
            print(f"file not found: {args.file}", file=sys.stderr)
            return 2
        except PubquizzerError as error:
            print(f"{type(error).__name__}: {error}", file=sys.stderr)
            return 1
        return 0

    if args.command == "types":
        for type_id in known_scorers():
            print(type_id)
        return 0

    # no subcommand (or "gui"): start the desktop application
    from .ui.app import run

    if args.command == "gui" and args.folder is not None:
        from .core.library import Settings, SettingsStore

        store = SettingsStore()
        store.save(Settings(library_folder=args.folder, language=store.load().language))
    return run([sys.argv[0]])


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
