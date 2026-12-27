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
from pubquizzer.core.creator import load_draft  # noqa: E402
from pubquizzer.core.library import Settings, SettingsStore  # noqa: E402
from pubquizzer.ui.app import MainWindow  # noqa: E402
from pubquizzer.ui.creator_page import CreatorPage  # noqa: E402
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


# --------------------------------------------------------------------------
# creator (step 3)
# --------------------------------------------------------------------------
@pytest.fixture
def example_copy(tmp_path):
    """A writable copy of the example quiz so saves never touch examples/."""
    import shutil

    src = sorted(EXAMPLES.glob("*.pubquiz.json"))[0]
    target = tmp_path / src.name
    shutil.copy(src, target)
    return target


def test_creator_opens_example_quiz(qapp, example_copy):
    page = CreatorPage()
    page.open_quiz(example_copy)
    assert page.dirty is False
    quiz_item = page.tree.topLevelItem(0)
    assert quiz_item.text(0) == "Quiz"
    assert quiz_item.childCount() == 2  # both rounds
    assert quiz_item.child(0).childCount() == 4  # questions in round 1
    assert page.current_selection[0] == "quiz"
    assert page.quiz_title_edit.text()  # quiz panel filled
    assert "Ready" in page.status.text()


def test_creator_selection_switches_panels(qapp, example_copy):
    page = CreatorPage()
    page.open_quiz(example_copy)
    quiz_item = page.tree.topLevelItem(0)
    round_item = quiz_item.child(0)
    question_item = round_item.child(0)

    page.tree.setCurrentItem(round_item)
    assert page.current_selection == ("round", 0, None)
    assert page.panels.currentIndex() == 1

    page.tree.setCurrentItem(question_item)
    assert page.current_selection == ("question", 0, 0)
    assert page.panels.currentIndex() == 2
    assert page.prompt_edit.toPlainText()
    assert page.editor is not None


def test_creator_dirty_flag_and_save_roundtrip(qapp, example_copy):
    page = CreatorPage()
    states = []
    page.state_changed.connect(lambda: states.append(page.dirty))
    page.open_quiz(example_copy)

    page.quiz_title_edit.setText("Neu bearbeiteter Titel")
    assert page.dirty is True
    assert True in states  # dirty transition emitted for the title bar

    assert page.save(silent=True) is True
    assert page.dirty is False
    assert load_draft(example_copy)["title"] == "Neu bearbeiteter Titel"


def test_creator_save_blocked_while_invalid(qapp, example_copy):
    page = CreatorPage()
    page.open_quiz(example_copy)
    page.quiz_title_edit.setText("   ")  # empty title is invalid
    assert page.save(silent=True) is False
    assert page.dirty is True
    assert "problem" in page.status.text()


def test_creator_duplicate_question_roundtrip(qapp, example_copy):
    page = CreatorPage()
    page.open_quiz(example_copy)
    quiz_item = page.tree.topLevelItem(0)
    page.tree.setCurrentItem(quiz_item.child(0).child(1))

    page.duplicate_button.click()
    assert page.dirty is True
    assert page.current_selection == ("question", 0, 2)

    assert page.save(silent=True) is True
    draft = load_draft(example_copy)
    questions = draft["rounds"][0]["questions"]
    assert len(questions) == 5
    assert questions[1]["id"] != questions[2]["id"]


def test_creator_add_question_menu(qapp, example_copy):
    """The 'Add question' button menu must be populated on show (InstantPopup
    never emits `clicked`), and triggering an entry must append a question."""
    page = CreatorPage()
    page.open_quiz(example_copy)
    page.tree.setCurrentItem(page.tree.topLevelItem(0).child(0))  # round 1

    menu = page.add_question_button.menu()
    menu.aboutToShow.emit()  # what QToolButton does when the button is clicked
    assert len(menu.actions()) >= 5  # four types + separator + custom entry

    before = len(load_draft(example_copy)["rounds"][0]["questions"])
    menu.actions()[0].trigger()  # first registered question type
    assert page.dirty is True
    assert page.current_selection == ("question", 0, before)


def test_main_window_close_prompted_when_dirty(qapp, store, tmp_path, example_copy, monkeypatch):
    """Closing the window with unsaved changes must not silently lose them."""
    from PySide6.QtGui import QCloseEvent
    from PySide6.QtWidgets import QMessageBox

    store.save(Settings(library_folder=tmp_path))
    window = MainWindow(store)
    window.open_creator(example_copy)
    window.creator_page.quiz_title_edit.setText("Unsaved title")
    assert window.creator_page.dirty is True

    # Simulate the user pressing "Cancel" in the unsaved-changes prompt.
    monkeypatch.setattr(
        QMessageBox, "question",
        staticmethod(lambda *a, **k: QMessageBox.StandardButton.Cancel),
    )
    event = QCloseEvent()
    window.closeEvent(event)
    assert event.isAccepted() is False

    # "Discard" accepts the close.
    monkeypatch.setattr(
        QMessageBox, "question",
        staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard),
    )
    event = QCloseEvent()
    window.closeEvent(event)
    assert event.isAccepted() is True


def test_open_creator_protects_dirty_draft(qapp, store, tmp_path, example_copy, monkeypatch):
    """Opening another quiz must prompt before replacing a dirty draft."""
    import shutil

    from PySide6.QtWidgets import QMessageBox

    other = tmp_path / "other.pubquiz.json"
    shutil.copy(sorted(EXAMPLES.glob("*.pubquiz.json"))[0], other)

    store.save(Settings(library_folder=tmp_path))
    window = MainWindow(store)
    window.open_creator(example_copy)
    window.creator_page.quiz_title_edit.setText("Unsaved title")

    monkeypatch.setattr(
        QMessageBox, "question",
        staticmethod(lambda *a, **k: QMessageBox.StandardButton.Cancel),
    )
    window.open_creator(other)
    assert window.creator_page.path == example_copy  # still on the dirty quiz

    monkeypatch.setattr(
        QMessageBox, "question",
        staticmethod(lambda *a, **k: QMessageBox.StandardButton.Save),
    )
    window.open_creator(other)
    assert window.creator_page.path == other
    # "Save" wrote the dirty draft to disk before switching.
    assert load_draft(example_copy)["title"] == "Unsaved title"


# --------------------------------------------------------------------------
# step 4: scorer page (Q4-Q7)
# --------------------------------------------------------------------------
def _two_round_template():
    from helpers import choice_question

    from pubquizzer.core.models import QuizTemplate, Round

    return QuizTemplate(
        id="quiz-scorer",
        title="Scorer quiz",
        rounds=(
            Round(id="r1", title="Runde 1", questions=(choice_question("q1", points=2.0),)),
            Round(id="r2", title="Runde 2", questions=(choice_question("q2", points=1.0),)),
        ),
    )


def _start_test_run(tmp_path):
    from pubquizzer.core.library import start_run
    from pubquizzer.core.quiz_io import save_quiz

    template_path = save_quiz(_two_round_template(), tmp_path / "scorer-quiz.pubquiz.json")
    return start_run(tmp_path, template_path, ["Alpha", "Beta"])


def test_scorer_page_shows_round_table_and_leaderboard(qapp, store, tmp_path):
    from pubquizzer.core.quiz_io import load_run
    from pubquizzer.ui.scorer_page import ScorerPage

    run_path = _start_test_run(tmp_path)
    page = ScorerPage()
    page.open_run(run_path)

    # one row per question of the selected round, one column per team (Q4)
    assert page.table.rowCount() == 1
    assert page.table.columnCount() == 2 + 2
    assert page.rounds_list.count() == 2
    assert page.leaderboard.count() == 2

    # entering a score updates the run and the leaderboard live (Q7)
    spin = page.table.cellWidget(0, 2)
    spin.setValue(1.5)
    page.flush()  # autosave is debounced; flush to inspect the file
    run = load_run(run_path)
    scores = run.records["q1"].scores
    assert scores[run.teams[0].id] == 1.5
    assert scores.get(run.teams[1].id, 0.0) == 0.0
    assert page.leaderboard.item(0).text().startswith("1. ")

    # switching the round shows that round's questions
    page.rounds_list.setCurrentRow(1)
    assert page.table.item(0, 0).text() == "Welche Antwort ist richtig?"
    page.flush()


def test_scorer_suggest_max_and_end_reopen(qapp, store, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from pubquizzer.core.quiz_io import load_run
    from pubquizzer.ui.scorer_page import ScorerPage

    monkeypatch.setattr(
        QMessageBox, "question",
        staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes),
    )
    run_path = _start_test_run(tmp_path)
    page = ScorerPage()
    page.open_run(run_path)

    # Q6: suggestion pre-fills empty cells with the question's max points
    page._fill_round()
    spin = page.table.cellWidget(0, 2)
    assert spin.value() == 2.0
    page.flush()
    run = load_run(run_path)
    assert run.records["q1"].scores[run.teams[0].id] == 2.0

    # Q7: "End quiz" makes the run read-only, "Reopen" restores editing
    page._end_quiz()
    run = load_run(run_path)
    assert run.finished_at is not None
    assert not page.table.cellWidget(0, 2).isEnabled()
    assert page.reopen_button.isVisible()
    page._reopen_quiz()
    assert page.table.cellWidget(0, 2).isEnabled()
    assert load_run(run_path).finished_at is None


def test_main_window_opens_scorer(qapp, store, tmp_path):
    from pubquizzer.ui.scorer_page import ScorerPage

    run_path = _start_test_run(tmp_path)
    store.save(Settings(library_folder=tmp_path))
    window = MainWindow(store)
    window.open_scorer(run_path)
    assert isinstance(window.stack.currentWidget(), ScorerPage)
    assert window.scorer_page.run is not None
    assert "scorer-quiz" in window.windowTitle()


def test_picker_start_button_only_for_templates(qapp, store, tmp_path):
    from pubquizzer.ui.library_page import LibraryPage

    run_path = _start_test_run(tmp_path)
    store.save(Settings(library_folder=tmp_path))
    page = LibraryPage(store)

    quiz_item = page.tree.topLevelItem(0).child(0)
    page.tree.setCurrentItem(quiz_item)
    assert page.buttons["start"].isEnabled()

    run_item = page.tree.topLevelItem(1).child(0)
    page.tree.setCurrentItem(run_item)
    assert not page.buttons["start"].isEnabled()
    assert run_path.name == "scorer-quiz.pubquizrun.json"


def test_scorer_failed_open_keeps_previous_run(qapp, store, tmp_path):
    """A bad run file must not re-point the page (audit fix, step 4).

    Otherwise the always-on autosave would flush the previously opened run
    over the bad file and silently destroy it.
    """
    from pubquizzer.core.errors import PubquizzerError
    from pubquizzer.ui.scorer_page import ScorerPage

    run_path = _start_test_run(tmp_path)
    bad_path = tmp_path / "broken.pubquizrun.json"
    bad_content = "{ not valid json"
    bad_path.write_text(bad_content, encoding="utf-8")

    page = ScorerPage()
    page.open_run(run_path)
    with pytest.raises(PubquizzerError):
        page.open_run(bad_path)

    # the page still points at the good file; flushing must not touch the bad one
    assert page.path == Path(run_path)
    page.flush()
    assert bad_path.read_text(encoding="utf-8") == bad_content


def test_creator_failed_open_keeps_previous_draft(qapp, store, tmp_path, example_copy):
    """Opening a bad quiz file leaves the previous draft and path untouched."""
    from pubquizzer.core.errors import PubquizzerError
    from pubquizzer.ui.creator_page import CreatorPage

    bad_path = tmp_path / "broken.pubquiz.json"
    bad_content = "{ not valid json"
    bad_path.write_text(bad_content, encoding="utf-8")

    page = CreatorPage()
    page.open_quiz(example_copy)
    with pytest.raises(PubquizzerError):
        page.open_quiz(bad_path)

    assert page.path == Path(example_copy)
    page.save(silent=True)  # autosave target is still the good file
    assert bad_path.read_text(encoding="utf-8") == bad_content


def test_team_names_dialog_parses_lines(qapp, store):
    from pubquizzer.ui.team_dialog import TeamNamesDialog

    dialog = TeamNamesDialog("Mein Quiz")
    dialog.names_edit.setPlainText("Alpha\n  \nBeta\n")
    assert dialog.team_names() == ["Alpha", "Beta"]


# --------------------------------------------------------------------------
# step 5: presenter window (D9, D10, 3.4)
# --------------------------------------------------------------------------
def _presenter_quiz():
    from helpers import choice_question, free_text_question

    from pubquizzer.core.models import QuizTemplate, Round, RoundTheme

    return QuizTemplate(
        id="quiz-present",
        title="Present quiz",
        rounds=(
            Round(
                id="r1",
                title="Fast round",
                duration_seconds=60,
                questions=(choice_question("q1"), free_text_question("q2")),
            ),
            Round(id="r2", title="Slow round", questions=(choice_question("q3"),)),
        ),
        theme=RoundTheme(background="#101010", foreground="#EFEFEF", accent="#A8D5BA"),
    )


def test_presenter_navigates_and_reveals(qapp):
    from pubquizzer.ui.presenter_window import PresenterWindow

    window = PresenterWindow(_presenter_quiz())
    assert len(window.items) == 3
    assert window.prompt.text() == "Welche Antwort ist richtig?"

    # navigation is clamped and resets the reveal
    window.previous()
    assert window.index == 0
    assert not window.prev_button.isEnabled()
    window.next()
    window.next()
    assert window.index == 2
    assert not window.next_button.isEnabled()

    # reveal marks the correct option and shows accepted answers for free text
    window.show_question(0)
    window.toggle_reveal()
    assert window.revealed
    assert any("✓" in label.text() for label in window.option_labels)
    assert window.reveal_button.text() == "Conceal"
    # free text reveals its accepted answers (D9)
    window.show_question(1)
    window.toggle_reveal()
    assert "Accepted answers:" in window.answer_label.text()
    assert "Paris" in window.answer_label.text()


def test_presenter_timer_emits_time_up(qapp):
    from pubquizzer.ui.presenter_window import PresenterWindow

    window = PresenterWindow(_presenter_quiz())
    emissions = []
    window.time_up.connect(lambda: emissions.append(True))

    window.start_timer()  # round 1 has duration_seconds=60 (D10)
    assert window.remaining == 60
    for _ in range(60):
        window._tick()
    assert emissions == [True]
    assert window.status.text() == "Time's up!"
    assert not window._ticker.isActive()

    # round 2 has no timer: the button is hidden and start_timer is a no-op
    window.show_question(2)
    assert not window.timer_button.isVisible()
    window.start_timer()
    assert window.remaining == 0


def test_presenter_applies_round_theme_and_dual_monitor_guard(qapp):
    from PySide6.QtGui import QGuiApplication

    from pubquizzer.ui.presenter_window import PresenterWindow

    window = PresenterWindow(_presenter_quiz())
    assert "#101010" in window.styleSheet()  # quiz-level theme inherited
    # a second screen is used when there is one, never crashes without it
    expected = len(QGuiApplication.screens()) >= 2
    assert window.go_to_second_screen() is expected


def test_main_window_opens_presenter(qapp, store, tmp_path):
    run_path = _start_test_run(tmp_path)
    store.save(Settings(library_folder=tmp_path))
    window = MainWindow(store)
    window.open_scorer(run_path)
    window.scorer_page._present()
    assert window.presenter is not None
    assert window.presenter.quiz.title == "Scorer quiz"
    window.presenter.close()


# --------------------------------------------------------------------------
# step 5 audit fixes (2026-12-27): F1 retranslate keeps state, F3 option
# letters wrap, F4 correct ids come from the payload, F5 default window size
# --------------------------------------------------------------------------
def test_presenter_retranslate_keeps_reveal_and_timer(qapp):
    from pubquizzer.i18n import set_language
    from pubquizzer.ui.presenter_window import PresenterWindow

    window = PresenterWindow(_presenter_quiz())
    window.show_question(0)
    window.toggle_reveal()
    window.start_timer()
    for _ in range(10):
        window._tick()
    try:
        set_language("de")
        window.retranslate()
    finally:
        set_language("en")
    # F1: reveal and countdown survive a language switch
    assert window.revealed
    assert any("✓" in label.text() for label in window.option_labels)
    assert window.remaining == 50
    assert window._ticker.isActive()
    assert window.next_button.text() == "Weiter →"


def test_presenter_option_letters_wrap_past_26(qapp):
    from pubquizzer.core.models import Question, QuizTemplate, Round, RoundTheme
    from pubquizzer.core.question_types import Option, SingleChoicePayload
    from pubquizzer.ui.presenter_window import PresenterWindow, option_letter

    assert option_letter(0) == "A"
    assert option_letter(25) == "Z"
    assert option_letter(26) == "a"
    assert option_letter(52) == "53"

    many = tuple(Option(id=f"o{i}", text=f"t{i}") for i in range(28))
    payload = SingleChoicePayload(options=many, correct="o1")
    quiz = QuizTemplate(
        id="quiz-many",
        title="T",
        rounds=(Round(id="r", title="R", questions=(
            Question(id="qm", type="single_choice", prompt="many", payload=payload),
        )),),
        theme=RoundTheme(),
    )
    window = PresenterWindow(quiz)
    # F3: no punctuation overflow - A-Z, then a-z, then numbers from 53 on
    assert window.option_labels[26].text().startswith("a. ")
    assert window.option_labels[27].text().startswith("b. ")


def test_presenter_reveal_uses_payload_correct_ids(qapp):
    from pubquizzer.core.models import Question, QuizTemplate, Round, RoundTheme
    from pubquizzer.core.question_types import Option, SingleChoicePayload
    from pubquizzer.ui.presenter_window import PresenterWindow

    options = (
        Option(id="o1", text="a"),
        Option(id="o2", text="b"),
        Option(id="o3", text="c"),
    )
    payload = SingleChoicePayload(options=options, correct="o2")
    quiz = QuizTemplate(
        id="quiz-ids",
        title="T",
        rounds=(Round(id="r", title="R", questions=(
            Question(id="q", type="single_choice", prompt="one", payload=payload),
        )),),
        theme=RoundTheme(),
    )
    window = PresenterWindow(quiz)
    window.show_question(0)
    window.toggle_reveal()
    # F4: exactly the payload's correct option is marked
    marked = [label.text() for label in window.option_labels if "✓" in label.text()]
    assert marked == ["B. b  ✓"]


def test_presenter_has_default_size_for_centering(qapp):
    from pubquizzer.ui.presenter_window import PresenterWindow

    window = PresenterWindow(_presenter_quiz())
    # F5: a usable size exists before show()/layout, so go_to_second_screen()
    # centres sensibly
    assert window.width() >= 640
    assert window.height() >= 480


# --------------------------------------------------------------------------
# step 6: design pass - preset palettes, presentation styles, remembered
# --------------------------------------------------------------------------

def test_creator_preset_combo_matches_and_applies(qapp, example_copy):
    from pubquizzer.core.themes import get_preset
    from pubquizzer.ui.creator_page import CreatorPage

    page = CreatorPage()
    page.open_quiz(example_copy)
    combo = page.quiz_theme.preset_box
    # the example quiz uses the Cream & Mint preset colours exactly
    assert combo.currentData() == "cream-mint"

    # picking a preset fills the three colour fields and marks the draft dirty
    blush = get_preset("blush")
    assert blush is not None
    combo.setCurrentIndex(combo.findData("blush"))
    assert page.dirty
    assert page.quiz_theme.buttons["background"].color() == blush.background
    assert page.quiz_theme.buttons["accent"].color() == blush.accent

    # clearing falls back to “(custom)” - empty colours are not a preset
    # (via the real button, audit F5: exercise the public wiring)
    page.quiz_theme.clear_button.click()
    assert combo.currentData() == ""
    assert not page.quiz_theme.buttons["background"].color()


def test_presenter_style_and_font_options(qapp):
    from PySide6.QtWidgets import QGridLayout

    from pubquizzer.ui.presenter_window import PresenterWindow

    window = PresenterWindow(_presenter_quiz(), style="grid", font_pt=28)
    assert window.style == "grid"
    assert isinstance(window.options_container.layout(), QGridLayout)
    assert window._effective_font_pt() == 28

    emissions = []
    window.options_changed.connect(lambda style, font: emissions.append((style, font)))

    # compact: single column with scaled-down text, change reported
    window.style_box.setCurrentIndex(window.style_box.findData("compact"))
    assert emissions == [("compact", 28)]
    assert window._effective_font_pt() == round(28 * 0.75)
    assert not isinstance(window.options_container.layout(), QGridLayout)

    # font change carries the current style
    window.font_box.setCurrentIndex(window.font_box.findData(20))
    assert emissions[-1] == ("compact", 20)

    # unknown constructor values fall back safely
    fallback = PresenterWindow(_presenter_quiz(), style="bogus", font_pt=3)
    assert fallback.style == "classic"
    assert fallback.font_pt == 14


def test_main_window_remembers_presenter_options(qapp, store, tmp_path):
    run_path = _start_test_run(tmp_path)
    store.save(
        Settings(library_folder=tmp_path, presenter_style="grid", presenter_font_pt=28)
    )
    window = MainWindow(store)
    window.open_scorer(run_path)
    window.scorer_page._present()
    assert window.presenter is not None
    assert window.presenter.style == "grid"
    assert window.presenter.font_pt == 28

    # changing the style in the presenter persists into the settings
    style_box = window.presenter.style_box
    style_box.setCurrentIndex(style_box.findData("compact"))
    saved = store.load()
    assert saved.presenter_style == "compact"
    assert saved.presenter_font_pt == 28
    window.presenter.close()


# --------------------------------------------------------------------------
# step 6 audit fixes (2026-12-27): F2 readable control text on accents,
# F3 style/font labels survive retranslate
# --------------------------------------------------------------------------
def test_presenter_controls_use_readable_text_on_dark_accent(qapp):
    from helpers import choice_question

    from pubquizzer.core.models import QuizTemplate, Round
    from pubquizzer.core.themes import get_preset
    from pubquizzer.ui.presenter_window import PresenterWindow

    slate = get_preset("slate")
    assert slate is not None
    quiz = QuizTemplate(
        id="quiz-slate",
        title="Slate quiz",
        rounds=(Round(id="r1", title="Round", questions=(choice_question("q1"),)),),
        theme=slate.to_theme(),
    )
    window = PresenterWindow(quiz)
    qss = window.styleSheet()
    # controls on the mid-blue accent get dark text, body text keeps the
    # theme foreground (audit F2)
    assert f"QPushButton {{ background-color: {slate.accent}; color: #000000;" in qss
    assert f"QComboBox {{ background-color: {slate.accent}; color: #000000;" in qss
    assert f"QWidget {{ background-color: {slate.background}; color: {slate.foreground};" in qss


def test_presenter_retranslate_covers_style_and_font_labels(qapp):
    from pubquizzer.i18n import set_language
    from pubquizzer.ui.presenter_window import PresenterWindow

    window = PresenterWindow(_presenter_quiz())
    try:
        set_language("de")
        window.retranslate()
    finally:
        set_language("en")
    # audit F3: the control labels were built inline and stayed English
    assert window.style_label.text() == "Stil:"
    assert window.font_label.text() == "Schrift:"
