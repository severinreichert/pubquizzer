"""Text helpers for automatic free-text matching."""

from __future__ import annotations

import string
import unicodedata
from difflib import SequenceMatcher

# ASCII punctuation is taken from the stdlib, the rest are typographic
# quotes, dashes and ellipses that occur in German text.
_TYPOGRAPHIC = "„“”‚‘’›‹«»–—…´"
_ASCII_EXTRA = "`'\",;:!?()[]{}<>/\\|-+*_="
_PUNCTUATION = set(string.punctuation) | set(_TYPOGRAPHIC) | set(_ASCII_EXTRA)

# German umlauts are transliterated ("Müller" -> "Mueller") because pub quiz
# answers are often typed without umlauts; other accents are folded to their
# base letter ("Café" -> "Cafe").
_TRANSLITERATE = {
    "ä": "ae",
    "ö": "oe",
    "ü": "ue",
    "Ä": "Ae",
    "Ö": "Oe",
    "Ü": "Ue",
    "ß": "ss",
    "Æ": "Ae",
    "æ": "ae",
    "Ø": "O",
    "ø": "o",
    "đ": "d",
    "Đ": "D",
}


def fold_accents(text: str) -> str:
    """Replace accented characters by their ASCII equivalent.

    Umlauts follow the German transliteration (\u00e4 -> ae), all other accents
    are folded to the base letter (\u00e9 -> e).
    """
    result = []
    for char in text:
        if char in _TRANSLITERATE:
            result.append(_TRANSLITERATE[char])
            continue
        decomposed = unicodedata.normalize("NFD", char)
        base = "".join(c for c in decomposed if not unicodedata.combining(c))
        result.append(base if base else char)
    return "".join(result)


def normalize(
    text: str,
    *,
    case_sensitive: bool = False,
    ignore_punctuation: bool = True,
    fold: bool = True,
) -> str:
    """Normalise an answer for comparison.

    Trims whitespace, optionally folds accents, strips punctuation and
    collapses inner whitespace.
    """
    value = text.strip()
    if fold:
        value = fold_accents(value)
    if ignore_punctuation:
        value = "".join("" if c in _PUNCTUATION else c for c in value)
    if not case_sensitive:
        value = value.casefold()
    return " ".join(value.split())


def format_clock(total_seconds: int) -> str:
    """Format a non-negative second count as ``m:ss`` (presenter timer, D10)."""
    seconds = max(int(total_seconds), 0)
    return f"{seconds // 60}:{seconds % 60:02d}"


def similarity(left: str, right: str) -> float:
    """Similarity of two strings as a value within ``0.0`` and ``1.0``."""
    if not left and not right:
        return 1.0
    return SequenceMatcher(None, left, right).ratio()
