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
        # detail dialog
        "Edit…": "Bearbeiten…",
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
        "Autosave in the creator (only while the quiz is valid)":
            "Autospeichern im Creator (nur solange das Quiz gültig ist)",
        "OK": "OK",
        "Cancel": "Abbrechen",
        # creator page
        "Creator": "Creator",
        "← Library": "← Bibliothek",
        "Add round": "Runde hinzufügen",
        "Add question": "Frage hinzufügen",
        "Add a round first.": "Füge zuerst eine Runde hinzu.",
        "Custom type…": "Eigener Typ…",
        "Registered question type id:": "Registrierte Fragen-Typ-ID:",
        "Up": "Hoch",
        "Down": "Runter",
        "Duplicate": "Duplizieren",
        "Save": "Speichern",
        "Quiz": "Quiz",
        "Round {n}": "Runde {n}",
        "(no prompt)": "(kein Fragetext)",
        "Custom ({type_id})": "Eigen ({type_id})",
        "Title:": "Titel:",
        "Author:": "Autor:",
        "Description:": "Beschreibung:",
        "Theme:": "Design:",
        "Background": "Hintergrund",
        "Foreground": "Vordergrund",
        "Accent": "Akzent",
        "(inherit)": "(vererben)",
        "Clear": "Leeren",
        "Choose colour…": "Farbe wählen…",
        "Timer (seconds):": "Timer (Sekunden):",
        "Type:": "Typ:",
        "Prompt:": "Fragetext:",
        "Points:": "Punkte:",
        "Weight:": "Gewichtung:",
        "Notes:": "Notizen:",
        "Delete question": "Frage löschen",
        "Delete this question?": "Diese Frage löschen?",
        "Ready to save.": "Bereit zum Speichern.",
        "{count} problem(s) - the quiz cannot be saved yet.":
            "{count} Problem(e) - das Quiz kann noch nicht gespeichert werden.",
        "Cannot save yet": "Noch nicht speicherbar",
        "Quiz saved": "Quiz gespeichert",
        "Unsaved changes": "Nicht gespeicherte Änderungen",
        "The quiz has unsaved changes. Save before leaving?":
            "Das Quiz hat nicht gespeicherte Änderungen. Vor dem Verlassen speichern?",
        # question types (menu labels)
        "Single choice": "Einfachauswahl",
        "Multiple choice": "Mehrfachauswahl",
        "Free text": "Freitext",
        "Estimation": "Schätzung",
        # question editors
        "Remove": "Entfernen",
        "Add option": "Option hinzufügen",
        "Scoring:": "Punktevergabe:",
        "Partial points": "Teilweise Punkte",
        "All or nothing": "Alles oder nichts",
        "Accepted answers (one per line):":
            "Akzeptierte Antworten (eine pro Zeile):",
        "Target:": "Zielwert:",
        "Unit:": "Einheit:",
        "Tolerance kind:": "Toleranzart:",
        "Relative (percent)": "Relativ (Prozent)",
        "Absolute": "Absolut",
        "Tolerance:": "Toleranz:",
        "Decay distance:": "Abstand für Abfall:",
        "Tolerance band": "Toleranzbereich",
        "Linear decay": "Linearer Abfall",
        "Closest wins": "Nächstgelegener gewinnt",
        "Raw JSON - no dedicated editor for this type.":
            "Rohes JSON - kein eigener Editor für diesen Typ.",
        "Invalid JSON - the last valid version is kept.":
            "Ungültiges JSON - die letzte gültige Version bleibt.",
        "JSON must be an object.": "JSON muss ein Objekt sein.",
        # scorer page (step 4)
        "Start quiz…": "Quiz starten…",
        "Teams of “{title}”, one name per line:":
            "Teams von “{title}”, ein Name pro Zeile:",
        "One team name per line": "Ein Teamname pro Zeile",
        "Scorer": "Scorer",
        "Scorer…": "Scorer…",
        "Suggest max points": "Maximalpunkte vorschlagen",
        "Pre-fill empty scores of the round with the questions' max points (Q6)":
            "Leere Punktezellen der Runde mit den Maximalpunkten der Fragen füllen (Q6)",
        "Clear round scores": "Rundenpunkte löschen",
        "Delete all scores of this round?": "Alle Punkte dieser Runde löschen?",
        "End quiz": "Quiz beenden",
        "End this quiz? The run becomes read-only.":
            "Dieses Quiz beenden? Das laufende Quiz wird schreibgeschützt.",
        "Reopen quiz": "Quiz wieder öffnen",
        " (finished)": " (beendet)",
        "Round {n}: {title} ({count} questions)":
            "Runde {n}: {title} ({count} Fragen)",
        "Question": "Frage",
        "Finished: {time}": "Beendet: {time}",
        "Autosave is always on.": "Autospeichern ist immer aktiv.",
        "Autosave failed: {error}": "Autospeichern fehlgeschlagen: {error}",
        "Leaderboard": "Rangliste",
        "{rank}. {team} - {points} pts": "{rank}. {team} - {points} Pkt.",
        # presenter window (step 5)
        "Presenter": "Präsentation",
        "Presenter…": "Präsentation…",
        "← Previous": "← Zurück",
        "Next →": "Weiter →",
        "Reveal": "Aufdecken",
        "Conceal": "Verdecken",
        "Start timer": "Timer starten",
        "Fullscreen": "Vollbild",
        "Time's up!": "Zeit abgelaufen!",
        "Question {n} of {total}": "Frage {n} von {total}",
        "Round {n}: {title}": "Runde {n}: {title}",
        "Accepted answers:": "Akzeptierte Antworten:",
        # design pass (step 6)
        "Style:": "Stil:",
        "Font:": "Schrift:",
        "(custom)": "(eigene)",
        "Classic": "Klassisch",
        "Grid": "Raster",
        "Compact": "Kompakt",
        "Cream & Mint": "Creme & Minze",
        "Blush": "Rosé",
        "Sky": "Himmelblau",
        "Lavender": "Lavendel",
        "Sage": "Salbei",
        "Slate": "Schiefer",
    },
}

_language = DEFAULT_LANGUAGE
_SUPPORTED = tuple(_TRANSLATIONS)
assert DEFAULT_LANGUAGE in _SUPPORTED and set(SUPPORTED_LANGUAGES) <= set(_SUPPORTED)


def set_language(language: str) -> None:
    """Activate a language; unknown codes fall back to the default (English)."""
    global _language
    _language = language if language in _SUPPORTED else DEFAULT_LANGUAGE


def language() -> str:
    return _language


def tr(text: str, **kwargs: object) -> str:
    """Translate ``text`` into the active language and fill ``{kwargs}``."""
    translated = _TRANSLATIONS.get(_language, {}).get(text, text)
    return translated.format(**kwargs) if kwargs else translated
