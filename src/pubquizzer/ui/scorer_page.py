"""Scorer page (step 4): score a running quiz team by team (3.3, Q4-Q7).

Thin Qt view - the run itself lives in :mod:`pubquizzer.core.models`
(``QuizRun``) and is written with ``core.quiz_io.save_run`` (7.1). Layout:
round list on the left, a questions x teams table for the selected round on
the right (all questions of one round visible at once) and a live
leaderboard below (D8, Q7).
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDoubleSpinBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QListWidget,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..core.errors import PubquizzerError
from ..core.models import QuizRun
from ..core.quiz_io import load_run, save_run
from ..i18n import tr

#: run autosave debounce in milliseconds (Q7: always on, debounced)
_AUTOSAVE_DELAY_MS = 1500


class ScorerPage(QWidget):
    """Score one running quiz; emits ``state_changed`` for the window title."""

    back_requested = Signal()
    state_changed = Signal()
    #: carries the run's quiz template to the presenter window (step 5)
    present_requested = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.run: QuizRun | None = None
        self.path: Path | None = None
        self._current_round = 0
        self._loading = False  # suppress valueChanged while (re)building widgets

        self._autosave_timer = QTimer(self)
        self._autosave_timer.setSingleShot(True)
        self._autosave_timer.setInterval(_AUTOSAVE_DELAY_MS)
        self._autosave_timer.timeout.connect(lambda: self.save(silent=True))

        layout = QVBoxLayout(self)
        self._build_toolbar(layout)

        splitter = QSplitter(Qt.Orientation.Vertical, self)
        layout.addWidget(splitter, 1)

        top = QSplitter(self)
        splitter.addWidget(top)
        self.rounds_list = QListWidget()
        self.rounds_list.setMaximumWidth(260)
        self.rounds_list.currentRowChanged.connect(self._round_selected)
        top.addWidget(self.rounds_list)

        self.table = QTableWidget()
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        top.addWidget(self.table)
        top.setStretchFactor(0, 0)
        top.setStretchFactor(1, 1)

        self.leaderboard_label = QLabel("")
        splitter.addWidget(self.leaderboard_label)
        self.leaderboard = QListWidget()
        self.leaderboard.setMaximumHeight(180)
        splitter.addWidget(self.leaderboard)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 0)
        splitter.setStretchFactor(2, 0)
        splitter.setStretchFactor(3, 0)

        self.status = QLabel("")
        layout.addWidget(self.status)
        self.retranslate()

    # -- toolbar ----------------------------------------------------------
    def _build_toolbar(self, layout: QVBoxLayout) -> None:
        toolbar = QHBoxLayout()
        self.back_button = QPushButton(tr("← Library"))
        self.back_button.clicked.connect(lambda: self.back_requested.emit())
        toolbar.addWidget(self.back_button)
        self.title_label = QLabel("")
        toolbar.addWidget(self.title_label, 1)
        self.fill_button = QPushButton(tr("Suggest max points"))
        self.fill_button.setToolTip(
            tr("Pre-fill empty scores of the round with the questions' max points (Q6)")
        )
        self.fill_button.clicked.connect(self._fill_round)
        toolbar.addWidget(self.fill_button)
        self.clear_button = QPushButton(tr("Clear round scores"))
        self.clear_button.clicked.connect(self._clear_round)
        toolbar.addWidget(self.clear_button)
        self.present_button = QPushButton(tr("Presenter…"))
        self.present_button.clicked.connect(self._present)
        toolbar.addWidget(self.present_button)
        self.end_button = QPushButton(tr("End quiz"))
        self.end_button.clicked.connect(self._end_quiz)
        toolbar.addWidget(self.end_button)
        self.reopen_button = QPushButton(tr("Reopen quiz"))
        self.reopen_button.clicked.connect(self._reopen_quiz)
        toolbar.addWidget(self.reopen_button)

    # -- opening / saving ---------------------------------------------------
    def open_run(self, path: str | Path) -> None:
        """Load a ``*.pubquizrun.json`` into the page (raises on bad files).

        The load happens *before* the state is re-pointed: if the file is bad,
        the page keeps its previous run and path, so the always-on autosave
        can never write a stale run over the failed file.
        """
        self._autosave_timer.stop()
        run = load_run(path)
        self.path = Path(path)
        self.run = run
        self._current_round = 0
        self._rebuild()

    def save(self, silent: bool = False) -> bool:
        """Write the run to its file; ``silent`` reports failures in the status
        bar instead of a dialog (autosave). Returns whether the file was written.
        """
        if self.run is None or self.path is None:
            return False
        try:
            save_run(self.run, self.path)
        except (OSError, PubquizzerError) as exc:
            if not silent:
                QMessageBox.warning(self, tr("Scorer"), str(exc))
            else:
                self.status.setText(tr("Autosave failed: {error}").format(error=exc))
            return False
        self.state_changed.emit()
        return True

    def flush(self) -> None:
        """Stop the debounce and save immediately (leaving the page)."""
        self._autosave_timer.stop()
        self.save(silent=True)

    def confirm_leave(self) -> bool:
        """Runs autosave always (Q7), so leaving only needs a flush."""
        self.flush()
        return True

    def _changed(self) -> None:
        """Any edit: live leaderboard + always-on debounced autosave (Q7)."""
        if self.run is None:
            return
        self._update_leaderboard()
        self._autosave_timer.start()
        self.state_changed.emit()

    # -- rendering ----------------------------------------------------------
    def _rebuild(self) -> None:
        run = self.run
        assert run is not None
        self._loading = True
        title = run.template_title or run.quiz.title
        finished = run.is_finished
        mark = tr(" (finished)") if finished else ""
        self.title_label.setText(f"{title}{mark}")
        self.end_button.setVisible(not finished)
        self.reopen_button.setVisible(finished)
        self.fill_button.setEnabled(not finished)
        self.clear_button.setEnabled(not finished)

        self.rounds_list.clear()
        for index, round_ in enumerate(run.quiz.rounds, start=1):
            self.rounds_list.addItem(
                tr("Round {n}: {title} ({count} questions)").format(
                    n=index, title=round_.title or round_.id, count=len(round_.questions)
                )
            )
        if run.quiz.rounds:
            self.rounds_list.setCurrentRow(min(self._current_round, len(run.quiz.rounds) - 1))

        self.table.clear()
        self.table.setColumnCount(2 + len(run.teams))
        self.table.setHorizontalHeaderLabels(
            [tr("Question"), tr("Max. points")] + [team.name for team in run.teams]
        )
        for column, team in enumerate(run.teams, start=2):
            self.table.horizontalHeaderItem(column).setForeground(QColor(team.color))
        self._build_table_rows()
        self._update_leaderboard()
        self.status.setText(
            tr("Finished: {time}").format(time=run.finished_at)
            if finished
            else tr("Autosave is always on.")
        )
        self._loading = False

    def _build_table_rows(self) -> None:
        """One row per question of the selected round; spin boxes per team."""
        run = self.run
        assert run is not None
        if not run.quiz.rounds:
            self.table.setRowCount(0)
            return
        round_ = run.quiz.rounds[self._current_round]
        record_by_question = run.records
        self.table.setRowCount(len(round_.questions))
        for row, question in enumerate(round_.questions):
            prompt = QTableWidgetItem(question.prompt or tr("(no prompt)"))
            prompt.setToolTip(question.prompt)
            self.table.setItem(row, 0, prompt)
            maximum = QTableWidgetItem(f"{question.max_points:g}")
            maximum.setFlags(maximum.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 1, maximum)
            record = record_by_question.get(question.id)
            for column, team in enumerate(run.teams, start=2):
                spin = QDoubleSpinBox(self.table)
                spin.setRange(0.0, question.max_points)
                spin.setDecimals(2)
                spin.setSingleStep(0.5)
                spin.setValue(record.scores.get(team.id, 0.0) if record else 0.0)
                spin.valueChanged.connect(
                    lambda value, qid=question.id, tid=team.id: self._set_score(qid, tid, value)
                )
                spin.setEnabled(not run.is_finished)
                self.table.setCellWidget(row, column, spin)

    def _update_leaderboard(self) -> None:
        run = self.run
        self.leaderboard.clear()
        if run is None:
            return
        for row in run.leaderboard():
            self.leaderboard.addItem(
                tr("{rank}. {team} - {points} pts").format(
                    rank=row.rank, team=row.team.name, points=f"{row.total:g}"
                )
            )

    # -- editing ------------------------------------------------------------
    def _round_selected(self, row: int) -> None:
        if self._loading or self.run is None:
            return
        self._current_round = max(row, 0)
        self._refresh_table()

    def _set_score(self, question_id: str, team_id: str, value: float) -> None:
        run = self.run
        if run is None or self._loading or run.is_finished:
            return
        try:
            run.set_score(question_id, team_id, value)
        except PubquizzerError as exc:
            QMessageBox.warning(self, tr("Scorer"), str(exc))
        self._changed()

    def _present(self) -> None:
        """Open the presenter window with the run's snapshot (step 5, D9)."""
        if self.run is not None:
            self.present_requested.emit(self.run.quiz)

    def _fill_round(self) -> None:
        """Q6: pre-fill empty cells of the current round with max points."""
        run = self.run
        if run is None or not run.quiz.rounds:
            return
        for question in run.quiz.rounds[self._current_round].questions:
            run.fill_max_suggestions(question.id)
        self._refresh_table()
        self._changed()

    def _clear_round(self) -> None:
        """Q7: delete the scores of the current round (host may correct)."""
        run = self.run
        if run is None or not run.quiz.rounds:
            return
        answer = QMessageBox.question(
            self,
            tr("Clear round scores"),
            tr("Delete all scores of this round?"),
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        for question in run.quiz.rounds[self._current_round].questions:
            run.clear_scores(question.id)
        self._refresh_table()
        self._changed()

    def _refresh_table(self) -> None:
        self._loading = True
        self._build_table_rows()
        self._loading = False

    # -- lifecycle ----------------------------------------------------------
    def _end_quiz(self) -> None:
        run = self.run
        if run is None:
            return
        answer = QMessageBox.question(
            self, tr("End quiz"), tr("End this quiz? The run becomes read-only.")
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        run.finish()
        if self.save():
            self._rebuild()

    def _reopen_quiz(self) -> None:
        run = self.run
        if run is None:
            return
        run.reopen()
        if self.save():
            self._rebuild()

    # -- translation ----------------------------------------------------------
    def retranslate(self) -> None:
        self.back_button.setText(tr("← Library"))
        self.fill_button.setText(tr("Suggest max points"))
        self.clear_button.setText(tr("Clear round scores"))
        self.present_button.setText(tr("Presenter…"))
        self.end_button.setText(tr("End quiz"))
        self.reopen_button.setText(tr("Reopen quiz"))
        self.leaderboard_label.setText(tr("Leaderboard"))
        if self.run is not None:
            self._rebuild()
