from __future__ import annotations

from pubquizzer.core.text import fold_accents, format_clock, normalize, similarity


def test_normalize_trims_lowercases_and_collapses_whitespace():
    assert normalize("  Die   Antwort ") == "die antwort"


def test_normalize_removes_punctuation_by_default():
    assert normalize("Es war, der 10.!?") == "es war der 10"


def test_normalize_can_keep_punctuation():
    assert normalize("a.b", ignore_punctuation=False) == "a.b"


def test_normalize_can_be_case_sensitive():
    assert normalize("PARIS", case_sensitive=True) == "PARIS"


def test_fold_accents_transliterates_umlauts_and_folds_other_accents():
    assert fold_accents("Müllerstraße") == "Muellerstrasse"
    assert fold_accents("Ärzte Café") == "Aerzte Cafe"


def test_normalize_folds_accents_by_default():
    assert normalize("Müller", fold=True) == "mueller"
    assert normalize("Müller", fold=False) == "müller"


def test_format_clock_pads_minutes_and_seconds():
    assert format_clock(0) == "0:00"
    assert format_clock(5) == "0:05"
    assert format_clock(65) == "1:05"
    assert format_clock(90) == "1:30"
    assert format_clock(-5) == "0:00"  # never negative (D10)


def test_similarity_bounds():
    assert similarity("abc", "abc") == 1.0
    assert 0.0 < similarity("Paris", "Parii") < 1.0
    assert similarity("", "") == 1.0
