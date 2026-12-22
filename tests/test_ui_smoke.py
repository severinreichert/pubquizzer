"""Smoke tests for the Qt views (step 2). Run headless via offscreen platform."""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402

pyside = pytest.importorskip("PySide6")  # noqa: E402

from PySide6.QtWidgets import QApplication  # noqa: E402

from pubquizzer import i18n  # noqa: E402
from pubquizzer.core.library import Settings, SettingsStore  # noqa: E402
from pubquizzer.ui.app import MainWindow  # noqa: E402
from pubquizzer.ui.detail_dialog import DetailDialog  # noqa: E402
from pubquizzer.ui.library_page import LibraryPage  # noqa: E402

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([sys.argv[0]])
    yield app


@pytest.fixture
def store(tmp_path):
    return SettingsStore(tmp_path)


def test_main_window_shows_library_sections(qapp, store, tmp_path):
    store.save(Settings(library_folder=EXAMPLES))
    window = MainWindow(store)
    page = window.library_page
    labels = [
        page.tree.topLevelItem(i).text(0) for i in range(page.tree.topLevelItemCount())
    ]
    assert labels == ["Quizzes", "Running quizzes"]
    assert len(page.scan.quizzes) >= 1
    assert window.centralWidget() is window.stack


def test_main_window_without_folder(qapp, store):
    window = MainWindow(store)
    assert window.library_page.tree.topLevelItemCount() == 0
    assert not window.library_page.buttons["new"].isEnabled()


def test_library_page_renders_run_section(qapp, store, tmp_path):
    from pubquizzer.core.library import create_quiz
    from pubquizzer.core.models import QuizRun, Team
    from pubquizzer.core.quiz_io import load_quiz, save_run

    path = create_quiz(tmp_path, "Leer")
    run = QuizRun.from_template(load_quiz(path), [Team(id="t1", name="Solo")])
    save_run(run, tmp_path / "live.pubquizrun.json")
    store.save(Settings(library_folder=tmp_path))
    page = LibraryPage(store)
    assert len(page.scan.quizzes) == 1
    assert len(page.scan.runs) == 1
    runs_section = page.tree.topLevelItem(1)
    assert runs_section.childCount() == 1


def test_detail_dialog_renders_questions(qapp, store):
    from pubquizzer.core.library import scan_library

    entry = scan_library(EXAMPLES).quizzes[0]
    dialog = DetailDialog(entry)
    tree = dialog.tree
    assert tree.topLevelItemCount() >= 1
    assert dialog.windowTitle() == "Quiz details"


def test_detail_dialog_german(qapp, store):
    from pubquizzer.core.library import scan_library

    i18n.set_language("de")
    try:
        entry = scan_library(EXAMPLES).quizzes[0]
        dialog = DetailDialog(entry)
        assert dialog.windowTitle() == "Quiz-Details"
    finally:
        i18n.set_language("en")


def test_german_retranslate(qapp, store):
    i18n.set_language("de")
    try:
        store.save(Settings(library_folder=EXAMPLES, language="de"))
        window = MainWindow(store)
        page = window.library_page
        labels = [
            page.tree.topLevelItem(i).text(0) for i in range(page.tree.topLevelItemCount())
        ]
        assert labels == ["Quizze", "laufende Quizze"]
        assert page.buttons["new"].text() == "Neues Quiz"
    finally:
        i18n.set_language("en")
