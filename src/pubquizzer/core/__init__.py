"""Core (logic) layer: no Qt imports, fully unit testable.

Modules
-------
errors          custom exceptions
media           image/audio/video references stored next to a quiz file
question_types  pluggable question types and their answer payloads
text            answer normalisation and similarity helpers
models          QuizTemplate / Round / Question / Team / QuizRun
scoring         scoring rules and leaderboard with shared ranks
quiz_io         human readable JSON import/export of quizzes and runs
rounding        point rounding (two decimals, half-up)
"""

from __future__ import annotations

__all__ = [
    "errors",
    "media",
    "models",
    "question_types",
    "quiz_io",
    "rounding",
    "scoring",
    "text",
]
