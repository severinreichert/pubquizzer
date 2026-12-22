"""Tests for the lightweight translation layer (D12)."""

from __future__ import annotations

import pytest

from pubquizzer import i18n


@pytest.fixture(autouse=True)
def reset_language():
    yield
    i18n.set_language("en")


def test_default_language_is_english():
    assert i18n.language() == "en"
    assert i18n.tr("Delete") == "Delete"


def test_german_translations():
    i18n.set_language("de")
    assert i18n.tr("Delete") == "Löschen"
    assert i18n.tr("New quiz") == "Neues Quiz"


def test_unknown_language_falls_back_to_english():
    i18n.set_language("fr")
    assert i18n.language() == "en"
    assert i18n.tr("Delete") == "Delete"


def test_untranslated_key_is_returned_as_is():
    i18n.set_language("de")
    assert i18n.tr("Not a known key") == "Not a known key"


def test_format_arguments():
    i18n.set_language("de")
    assert i18n.tr("Library folder not found: {folder}").format(folder="X") == (
        "Bibliotheksordner nicht gefunden: X"
    )
