"""Create the example quiz and its placeholder asset.

Run from the repository root::

    python scripts/make_example.py

The script only uses the standard library so it also works on a fresh clone.
"""

from __future__ import annotations

import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from pubquizzer.core.media import MediaRef  # noqa: E402
from pubquizzer.core.models import (  # noqa: E402
    Question,
    QuizTemplate,
    Round,
    RoundTheme,
)
from pubquizzer.core.question_types import (  # noqa: E402
    EstimationPayload,
    EstimationScoring,
    FreeTextPayload,
    Option,
    ScoringMode,
    SingleChoicePayload,
)
from pubquizzer.core.quiz_io import save_quiz  # noqa: E402


def write_placeholder_png(path: Path, width: int = 180, height: int = 120) -> None:
    """Write a tiny pastel PNG without any third-party dependency."""
    top = (168, 213, 186)
    bottom = (246, 198, 192)
    rows = bytearray()
    for y in range(height):
        ratio = y / max(height - 1, 1)
        colour = tuple(
            int(top[i] + (bottom[i] - top[i]) * ratio) for i in range(3)
        )
        rows.append(0)  # filter type 0
        rows.extend(bytes(colour) * width)

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(bytes(rows), 9))
        + chunk(b"IEND", b"")
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)


def build_quiz() -> QuizTemplate:
    quiz = QuizTemplate(
        id="beispiel-abendfuellend",
        title="Abendfüllend: Bier, Musik & Weltwissen",
        author="Pubquizzer",
        description=(
            "Beispielquiz mit zwei Runden. Datei ist reiner Text und kann "
            "hier auch direkt bearbeitet werden."
        ),
        theme=RoundTheme(background="#FDF6EC", foreground="#3B3B3B", accent="#A8D5BA"),
    )

    round_one = Round(
        id="r-1",
        title="Runde 1: Stammisches Basiswissen",
        duration_seconds=300,
        theme=RoundTheme(accent="#F6C6C0"),
        questions=(
            Question(
                id="q-1-1",
                type="single_choice",
                prompt="Welches Bier ist das typische Kölner Bier?",
                points=1.0,
                payload=SingleChoicePayload(
                    options=(
                        Option(id="a", text="Kölsch"),
                        Option(id="b", text="Altbier"),
                        Option(id="c", text="Bockbier"),
                    ),
                    correct=("a",),
                ),
            ),
            Question(
                id="q-1-2",
                type="single_choice",
                prompt="Welches Instrument seht ihr auf dem Bild?",
                points=1.0,
                media=MediaRef(kind="image", path="assets/instrument.png"),
                payload=SingleChoicePayload(
                    options=(
                        Option(id="a", text="Tuba"),
                        Option(id="b", text="Akkordeon"),
                        Option(id="c", text="Schlagzeug"),
                    ),
                    correct=("b",),
                ),
            ),
            Question(
                id="q-1-3",
                type="free_text",
                prompt="In welcher Stadt findet das Oktoberfest statt?",
                points=1.0,
                payload=FreeTextPayload(
                    accepted_answers=("München", "Muenchen", "Münch'n"),
                    fuzzy_threshold=0.8,
                ),
            ),
            Question(
                id="q-1-4",
                type="estimation",
                prompt="Wie viel Tausend Einwohner hat Köln?",
                points=2.0,
                weight=1.0,
                payload=EstimationPayload(
                    target=1100.0,
                    unit="Tausend",
                    tolerance_kind="relative",
                    tolerance=10.0,
                ),
                notes="Toleranz: +/- 10 %",
            ),
        ),
    )

    round_two = Round(
        id="r-2",
        title="Runde 2: Weltwissen mit Pointern",
        duration_seconds=240,
        theme=RoundTheme(accent="#BFD7EA"),
        questions=(
            Question(
                id="q-2-1",
                type="single_choice",
                prompt="Welche Städte liegen am Rhein? (2 Antworten)",
                points=2.0,
                payload=SingleChoicePayload(
                    options=(
                        Option(id="a", text="Köln"),
                        Option(id="b", text="Wien"),
                        Option(id="c", text="Basel"),
                        Option(id="d", text="Madrid"),
                    ),
                    correct=("a", "c"),
                    multiple_correct=True,
                    scoring=ScoringMode.PARTIAL,
                ),
            ),
            Question(
                id="q-2-2",
                type="free_text",
                prompt="Wer war der erste Bundeskanzler der Bundesrepublik Deutschland?",
                points=1.0,
                payload=FreeTextPayload(
                    accepted_answers=("Konrad Adenauer", "Adenauer"),
                    fuzzy_threshold=0.75,
                ),
            ),
            Question(
                id="q-2-3",
                type="estimation",
                prompt="Wie hoch ist der Mount Everest in Metern?",
                points=2.0,
                payload=EstimationPayload(
                    target=8849.0,
                    unit="m",
                    tolerance_kind="absolute",
                    tolerance=250.0,
                    scoring=EstimationScoring.CLOSEST_WINS,
                ),
                notes="Nur die nächstgelegene Antwort bekommt Punkte.",
            ),
            Question(
                id="q-2-4",
                type="estimation",
                prompt="Wie viel Prozent unseres Körpers besteht aus Wasser?",
                points=1.0,
                payload=EstimationPayload(
                    target=60.0,
                    unit="%",
                    tolerance_kind="relative",
                    tolerance=10.0,
                    scoring=EstimationScoring.LINEAR_DECAY,
                    decay_distance=30.0,
                ),
            ),
        ),
    )

    quiz.rounds = (round_one, round_two)
    return quiz


def main() -> None:
    examples = ROOT / "examples"
    write_placeholder_png(examples / "assets" / "instrument.png")
    path = save_quiz(build_quiz(), examples / "beispiel-quiz.pubquiz.json")
    print(f"written: {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
