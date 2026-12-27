"""Presenter window (step 5, 3.4): a separate top-level window for the room.

Shows one question at a time with its options, a per-round countdown timer
with a time-up signal (D10) and an answer reveal (D9). Dual-monitor capable:
with a second screen attached the window moves there on open (F toggles
fullscreen). All question/theme data comes from the Qt-free domain model; this
module holds no quiz logic (7.1).

Keys: Right/Space next, Left previous, R reveal/conceal, T start the timer,
F or F11 fullscreen. The shortcuts are window-wide by design: Space advances
to the next question even while a control has keyboard focus (audit F2).
"""

from __future__ import annotations

import string

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..core.models import Question, QuizTemplate, Round
from ..core.text import format_clock
from ..i18n import tr


def option_letter(position: int) -> str:
    """Label letter for option ``position``: A-Z, then a-z, then 1..99 (F3).

    Pub quizzes can have more than 26 options (e.g. 'order the facts'), so the
    naive ``chr(ord('A') + position)`` would overflow into punctuation.
    """
    letters = string.ascii_uppercase + string.ascii_lowercase
    if position < len(letters):
        return letters[position]
    return str(position + 1)


class PresenterWindow(QWidget):
    """Top-level window presenting one quiz template (or a run's snapshot)."""

    #: emitted when the round timer runs out (D10); hosts may react to it
    time_up = Signal()

    def __init__(self, quiz: QuizTemplate, parent: QWidget | None = None):
        super().__init__(parent, Qt.WindowType.Window)
        self.quiz = quiz
        self.index = 0
        self.revealed = False
        self.remaining = 0
        self._accent_color = "#A8D5BA"

        #: flat (round, question) list in the fixed order of the quiz (D11)
        self.items: list[tuple[Round, Question]] = [
            (round_, question)
            for round_ in quiz.rounds
            for question in round_.questions
        ]

        self.setWindowTitle(tr("Presenter"))
        layout = QVBoxLayout(self)

        self.header = QLabel("")
        self.header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.header)

        self.prompt = QLabel("")
        self.prompt.setWordWrap(True)
        self.prompt.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.prompt, 2)

        self.options_box = QVBoxLayout()
        layout.addLayout(self.options_box, 3)
        self.option_labels: list[QLabel] = []

        self.answer_label = QLabel("")
        self.answer_label.setWordWrap(True)
        self.answer_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.answer_label)

        self.timer_label = QLabel("")
        self.timer_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.timer_label)

        self.status = QLabel("")
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.status)

        controls = QHBoxLayout()
        self.prev_button = QPushButton(tr("← Previous"))
        self.prev_button.clicked.connect(self.previous)
        controls.addWidget(self.prev_button)
        self.next_button = QPushButton(tr("Next →"))
        self.next_button.clicked.connect(self.next)
        controls.addWidget(self.next_button)
        self.reveal_button = QPushButton(tr("Reveal"))
        self.reveal_button.clicked.connect(self.toggle_reveal)
        controls.addWidget(self.reveal_button)
        self.timer_button = QPushButton(tr("Start timer"))
        self.timer_button.clicked.connect(self.start_timer)
        controls.addWidget(self.timer_button)
        self.fullscreen_button = QPushButton(tr("Fullscreen"))
        self.fullscreen_button.clicked.connect(self.toggle_fullscreen)
        controls.addWidget(self.fullscreen_button)
        layout.addLayout(controls)

        # A sensible default size so go_to_second_screen() can centre the
        # window before the layout has run (audit F5).
        self.resize(1280, 720)

        self._ticker = QTimer(self)
        self._ticker.setInterval(1000)
        self._ticker.timeout.connect(self._tick)

        for sequence, slot in (
            (QKeySequence(Qt.Key.Key_Right), self.next),
            (QKeySequence(Qt.Key.Key_Space), self.next),
            (QKeySequence(Qt.Key.Key_Left), self.previous),
            (QKeySequence(Qt.Key.Key_R), self.toggle_reveal),
            (QKeySequence(Qt.Key.Key_T), self.start_timer),
            (QKeySequence(Qt.Key.Key_F), self.toggle_fullscreen),
            (QKeySequence(Qt.Key.Key_F11), self.toggle_fullscreen),
        ):
            shortcut = QShortcut(sequence, self)
            shortcut.activated.connect(slot)

        self._apply_theme(self.quiz.theme)
        self.show_first()

    # -- opening / navigation ---------------------------------------------
    def show_first(self) -> None:
        if self.items:
            self.show_question(0)

    def show_question(self, index: int) -> None:
        """Show the question at ``index`` (clamped) and reset reveal + timer."""
        if not self.items:
            return
        self.index = min(max(index, 0), len(self.items) - 1)
        self.revealed = False
        self._stop_timer()
        self._render()

    def _render(self) -> None:
        """Draw the current question without touching reveal or timer state."""
        if not self.items:
            return
        round_, question = self.items[self.index]
        theme = round_.theme.resolve(self.quiz.theme)
        self._accent_color = theme.accent or "#A8D5BA"
        self._apply_theme(theme)

        self.header.setText(
            tr("Round {n}: {title}").format(
                n=self.quiz.rounds.index(round_) + 1, title=round_.title or round_.id
            )
            + "  ·  "
            + tr("Question {n} of {total}").format(n=self.index + 1, total=len(self.items))
        )
        self.prompt.setText(question.prompt)
        self._build_options(question)
        self._update_reveal()
        self._update_timer_label(round_)
        self.prev_button.setEnabled(self.index > 0)
        self.next_button.setEnabled(self.index < len(self.items) - 1)
        duration = round_.duration_seconds
        self.timer_button.setVisible(duration is not None)
        self.timer_button.setEnabled(duration is not None)

    def next(self) -> None:
        self.show_question(self.index + 1)

    def previous(self) -> None:
        self.show_question(self.index - 1)

    # -- options and reveal (D9) ---------------------------------------------
    def _build_options(self, question: Question) -> None:
        for label in self.option_labels:
            self.options_box.removeWidget(label)
            label.deleteLater()
        self.option_labels.clear()
        payload = question.payload
        options = getattr(payload, "options", ())
        for position, option in enumerate(options):
            letter = option_letter(position)
            label = QLabel(f"{letter}. {option.text or option.id}")
            label.setWordWrap(True)
            label.setProperty("option_id", option.id)
            self.options_box.addWidget(label)
            self.option_labels.append(label)

    def _correct_option_ids(self, question: Question) -> set[str]:
        """Correct option ids, taken from the payload's own ``correct_ids()``.

        The payload classes own this knowledge (audit F4); questions without
        a ``correct_ids`` accessor simply have no marked options.
        """
        correct_ids = getattr(question.payload, "correct_ids", None)
        if callable(correct_ids):
            return {str(cid) for cid in correct_ids()}
        return set()

    def toggle_reveal(self) -> None:
        self.revealed = not self.revealed
        self._update_reveal()

    def _update_reveal(self) -> None:
        if not self.items:
            return
        question = self.items[self.index][1]
        correct = self._correct_option_ids(question)
        for label in self.option_labels:
            option_id = label.property("option_id")
            base = label.text().replace("  ✓", "")
            is_correct = self.revealed and option_id in correct
            label.setText(base + ("  ✓" if is_correct else ""))
            label.setStyleSheet(
                f"font-weight: bold; color: {self._accent_color};"
                if is_correct
                else ""
            )
        # answer text for non-option types
        text = ""
        payload = question.payload
        if self.revealed:
            accepted = getattr(payload, "accepted_answers", ())
            if accepted:
                text = tr("Accepted answers:") + " " + ", ".join(accepted)
            elif hasattr(payload, "target"):
                unit = getattr(payload, "unit", "")
                text = tr("Target:") + f" {payload.target:g}{' ' + unit if unit else ''}"
        self.answer_label.setText(text)
        self.reveal_button.setText(tr("Conceal") if self.revealed else tr("Reveal"))

    # -- per-round timer (D10) ---------------------------------------------
    def current_round(self) -> Round | None:
        return self.items[self.index][0] if self.items else None

    def start_timer(self) -> None:
        """(Re)start the countdown of the current round; T key or button."""
        round_ = self.current_round()
        if round_ is None or round_.duration_seconds is None:
            return
        self.remaining = round_.duration_seconds
        self._update_timer_label(round_)
        self._ticker.start()
        self.status.setText("")

    def _stop_timer(self) -> None:
        self._ticker.stop()
        self.remaining = 0

    def _tick(self) -> None:
        self.remaining = max(self.remaining - 1, 0)
        self._update_timer_label(self.current_round())
        if self.remaining == 0:
            self._ticker.stop()
            self.status.setText(tr("Time's up!"))
            self.time_up.emit()

    def _update_timer_label(self, round_: Round | None) -> None:
        duration = round_.duration_seconds if round_ else None
        if duration is None:
            self.timer_label.setText("")
        elif self.remaining > 0 or self._ticker.isActive():
            self.timer_label.setText(format_clock(self.remaining))
        else:
            self.timer_label.setText(format_clock(duration))

    # -- fullscreen / dual monitor (3.4) ------------------------------------
    def toggle_fullscreen(self) -> None:
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    def go_to_second_screen(self) -> bool:
        """Move the window to a second monitor; True when one was found."""
        screens = QGuiApplication.screens()
        if len(screens) < 2:
            return False
        screen = screens[1]
        geometry = screen.geometry()
        self.move(
            geometry.x() + (geometry.width() - self.width()) // 2,
            geometry.y() + (geometry.height() - self.height()) // 2,
        )
        return True

    # -- theming -------------------------------------------------------------
    def _apply_theme(self, theme) -> None:
        background = theme.background or "#FDF6EC"
        foreground = theme.foreground or "#3B3B3B"
        accent = theme.accent or "#A8D5BA"
        self.setStyleSheet(
            f"QWidget {{ background-color: {background}; color: {foreground};"
            f" font-size: 20pt; }}"
            f" QPushButton {{ background-color: {accent}; color: {foreground};"
            f" padding: 8px 18px; font-size: 12pt; }}"
        )

    def retranslate(self) -> None:
        self.setWindowTitle(tr("Presenter"))
        self.prev_button.setText(tr("← Previous"))
        self.next_button.setText(tr("Next →"))
        self.timer_button.setText(tr("Start timer"))
        self.fullscreen_button.setText(tr("Fullscreen"))
        if self.items:
            # Re-render without resetting reveal or the running timer (F1).
            self._render()
