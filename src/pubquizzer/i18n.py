"""Lightweight interface translations (D12: English and German).

A minimal dict based layer instead of QTranslator files: keys are the English
source strings, ``tr()`` returns the translation of the active language and
falls back to the key itself. Languages are switched with :func:`set_language`
(usually from the settings, step 2).
"""

from __future__ import annotations

from .core.library import DEFAULT_LANGUAGE, SUPPORTED_LANGUAGES

_TRANSLATIONS: dict[str, dict[str, str]] = {
    "en": {},
    "de": {
        # app / main window
        "Pubquizzer": "Pubquizzer",
        "File": "Datei",
        "Settings…": "Einstellungen…",
        "Quit": "Beenden",
        "Help": "Hilfe",
        "About Pubquizzer": "Über Pubquizzer",
        # library page
        "Library": "Bibliothek",
        "Quizzes": "Quizze",
        "Running quizzes": "laufende Quizze",
        "Library folder…": "Bibliotheksordner…",
        "New quiz": "Neues Quiz",
        "Import…": "Importieren…",
        "Export…": "Exportieren…",
        "Delete": "Löschen",
        "Refresh": "Aktualisieren",
        "Open": "Öffnen",
        "Title": "Titel",
        "Author": "Autor",
        "Questions": "Fragen",
        "Max. points": "Max. Punkte",
        "No library folder selected. Choose a folder with “Library folder…”.":
            "Kein Bibliotheksordner gewählt. Wähle einen Ordner über „Bibliotheksordner…“.",
        "Library folder not found: {folder}":
            "Bibliotheksordner nicht gefunden: {folder}",
        "{count} quizzes, {runs} running": "{count} Quizze, {runs} laufend",
        "Missing media: {media}": "Fehlende Medien: {media}",
        "Question editing arrives in step 3; the file was created so it is ready there.":
            "Das Bearbeiten kommt mit Schritt 3; die Datei ist dafür schon angelegt.",
        # detail dialog
        "Quiz details": "Quiz-Details",
        "Run details": "Details zum laufenden Quiz",
        "Close": "Schließen",
        "Rounds": "Runden",
        "Teams": "Teams",
        "Round": "Runde",
        "(unreadable file)": "(nicht lesbare Datei)",
        "Cannot open file: {error}": "Datei kann nicht geöffnet werden: {error}",
        # settings dialog
        "Settings": "Einstellungen",
        "Library folder:": "Bibliotheksordner:",
        "Browse…": "Durchsuchen…",
        "Language:": "Sprache:",
        "English": "Englisch",
        "German": "Deutsch",
        "OK": "OK",
        "Cancel": "Abbrechen",
    },
}

_language = DEFAULT_LANGUAGE


def set_language(language: str) -> None:
    """Activate a language; unknown codes fall back to the default (English)."""
    global _language
    _language = language if language in _SUPPORTED else DEFAULT_LANGUAGE


_SUPPORTED = tuple(_TRANSLATIONS)
assert DEFAULT_LANGUAGE in _SUPPORTED and set(SUPPORTED_LANGUAGES) <= set(_SUPPORTED)


def language() -> str:
    return _language


def tr(text: str, **kwargs: object) -> str:
    """Translate ``text`` into the active language and fill ``{kwargs}``."""
    translated = _TRANSLATIONS.get(_language, {}).get(text, text)
    return translated.format(**kwargs) if kwargs else translated
