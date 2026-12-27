"""Read-only detail view for a quiz or run file (step 2, D18: "Edit…" from step 3)."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QPushButton,
    QTreeWidget,
    QVBoxLayout,
    QWidget,
)

from ..core.errors import PubquizzerError
from ..core.library import KIND_RUN, LibraryEntry
from ..core.quiz_io import load_quiz, load_run
from ..i18n import tr


def _row(tree: QTreeWidget, parent: QTreeWidget.TopLevelItem | None, left: str, right: str):
    from PySide6.QtWidgets import QTreeWidgetItem

    item = QTreeWidgetItem([left, right])
    if parent is None:
        tree.addTopLevelItem(item)
    else:
        parent.addChild(item)
    return item


class DetailDialog(QDialog):
    """Rounds and questions of a quiz template, or teams of a running quiz."""

    def __init__(
        self,
        entry: LibraryEntry,
        parent: QWidget | None = None,
        on_edit=None,
        on_open_run=None,
    ) -> None:
        super().__init__(parent)
        self.entry = entry
        self.on_edit = on_edit
        self.on_open_run = on_open_run
        self.setWindowTitle(
            tr("Run details") if entry.kind == KIND_RUN else tr("Quiz details")
        )
        self.resize(560, 460)
        layout = QVBoxLayout(self)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels([tr("Title"), tr("Questions")])
        layout.addWidget(self.tree)
        buttons = QHBoxLayout()
        self.edit_button = QPushButton(tr("Edit…"))
        self.edit_button.setEnabled(
            on_edit is not None and entry.kind != KIND_RUN and entry.readable
        )
        self.edit_button.clicked.connect(self._edit)
        buttons.addWidget(self.edit_button)
        # step 4: reopen a run (also a finished one) in the scorer
        self.scorer_button = QPushButton(tr("Scorer…"))
        self.scorer_button.setEnabled(
            on_open_run is not None and entry.kind == KIND_RUN and entry.readable
        )
        self.scorer_button.clicked.connect(self._open_run)
        buttons.addWidget(self.scorer_button)
        buttons.addStretch(1)
        close_button = QPushButton(tr("Close"))
        close_button.clicked.connect(self.accept)
        buttons.addWidget(close_button)
        layout.addLayout(buttons)
        self._fill()

    def _edit(self) -> None:
        if self.on_edit is not None and self.entry.readable:
            self.accept()
            self.on_edit(self.entry.path)

    def _open_run(self) -> None:
        if self.on_open_run is not None and self.entry.readable:
            self.accept()
            self.on_open_run(self.entry.path)

    def _fill(self) -> None:
        entry = self.entry
        if not entry.readable:
            _row(self.tree, None, entry.title, tr("(unreadable file)"))
            return
        try:
            if entry.kind == KIND_RUN:
                run = load_run(entry.path)
                if run.teams:
                    for team in run.teams:
                        _row(self.tree, None, team.name, f"{run.team_total(team.id):g}")
                else:
                    _row(self.tree, None, tr("Teams"), "-")
                quiz = run.quiz
            else:
                quiz = load_quiz(entry.path)
        except PubquizzerError as exc:
            _row(self.tree, None, entry.title, tr("Cannot open file: {error}").format(error=exc))
            return
        for round_ in quiz.rounds:
            node = _row(self.tree, None, round_.title or round_.id, "")
            for question in round_.questions:
                _row(self.tree, node, question.prompt, f"{question.max_points:g}")
