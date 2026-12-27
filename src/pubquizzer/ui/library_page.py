"""Pubquiz-Picker (3.1): the library of saved quizzes with import/export/delete.

Thin Qt view - folder scanning, import/export and deletion live in
:mod:`pubquizzer.core.library` (7.1).
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..core.errors import PubquizzerError
from ..core.library import (
    KIND_QUIZ,
    LibraryEntry,
    LibraryScan,
    create_quiz,
    delete_file,
    export_file,
    import_file,
    scan_library,
    start_run,
)
from ..i18n import tr
from .detail_dialog import DetailDialog
from .settings_dialog import SettingsDialog
from .team_dialog import TeamNamesDialog

#: toolbar buttons: (action key, English label used as translation key)
_TOOLBAR: tuple[tuple[str, str], ...] = (
    ("folder", "Library folder…"),
    ("new", "New quiz"),
    ("start", "Start quiz…"),
    ("import", "Import…"),
    ("export", "Export…"),
    ("delete", "Delete"),
    ("refresh", "Refresh"),
)


class LibraryPage(QWidget):
    """Lists templates and running quizzes in separate sections."""

    def __init__(
        self, store, parent: QWidget | None = None, on_edit=None, on_start_run=None
    ) -> None:
        """``store`` is a :class:`core.library.SettingsStore` (or anything with
        ``load()``/``save()``), which keeps this page testable. ``on_edit`` is a
        callable ``path -> None`` that opens the creator (step 3, D18);
        ``on_start_run`` opens the scorer page with the new run (step 4, Q5)."""
        super().__init__(parent)
        self.store = store
        self.settings = store.load()
        self.on_edit = on_edit
        self.on_start_run = on_start_run
        self.scan = LibraryScan(folder=None)
        self.buttons: dict[str, QPushButton] = {}

        layout = QVBoxLayout(self)
        toolbar = QHBoxLayout()
        for key, label in _TOOLBAR:
            button = QPushButton(tr(label))
            button.clicked.connect(lambda _checked=False, k=key: self._action(k))
            self.buttons[key] = button
            toolbar.addWidget(button)
        toolbar.addStretch(1)
        layout.addLayout(toolbar)

        self.tree = QTreeWidget()
        self.tree.setColumnCount(4)
        self.tree.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tree.header().setSectionResizeMode(0, QHeaderView.Stretch)
        self.tree.itemDoubleClicked.connect(lambda _item, _col: self._open_selected())
        self.tree.itemSelectionChanged.connect(self._update_buttons)
        layout.addWidget(self.tree, 1)

        self.status = QLabel("")
        layout.addWidget(self.status)

        self.retranslate()

    # -- refresh ----------------------------------------------------------
    def refresh(self) -> None:
        folder = self.settings.library_folder
        self.scan = scan_library(folder)
        self.tree.clear()
        if folder is None:
            self.status.setText(
                tr("No library folder selected. Choose a folder with “Library folder…”.")
            )
        elif not folder.is_dir():
            self.status.setText(
                tr("Library folder not found: {folder}").format(folder=folder)
            )
        else:
            self._section(tr("Quizzes"), self.scan.quizzes)
            self._section(tr("Running quizzes"), self.scan.runs)
            self.status.setText(
                tr("{count} quizzes, {runs} running").format(
                    count=len(self.scan.quizzes), runs=len(self.scan.runs)
                )
            )
        self._update_buttons()

    def _section(self, label: str, entries: tuple[LibraryEntry, ...]) -> None:
        section = QTreeWidgetItem([label, "", "", ""])
        font = section.font(0)
        font.setBold(True)
        section.setFont(0, font)
        self.tree.addTopLevelItem(section)
        for entry in entries:
            item = QTreeWidgetItem(
                [
                    entry.title + ("  ⚠" if not entry.readable else ""),
                    entry.author,
                    str(entry.question_count),
                    f"{entry.max_points:g}",
                ]
            )
            item.setData(0, Qt.UserRole, str(entry.path))
            item.setToolTip(0, str(entry.path))
            section.addChild(item)
        section.setExpanded(True)

    def _update_buttons(self) -> None:
        has_folder = self.settings.library_folder is not None
        self.buttons["new"].setEnabled(has_folder)
        self.buttons["import"].setEnabled(has_folder)
        entry = self._selected_entry()
        self.buttons["export"].setEnabled(entry is not None)
        self.buttons["delete"].setEnabled(entry is not None)
        # Q5: runs start from a readable template, not from a run file
        self.buttons["start"].setEnabled(
            has_folder and entry is not None and entry.kind == KIND_QUIZ and entry.readable
        )

    # -- selection --------------------------------------------------------
    def _selected_entry(self) -> LibraryEntry | None:
        item = self.tree.currentItem()
        raw = item.data(0, Qt.UserRole) if item is not None else None
        return self.scan.entry(Path(raw)) if raw else None

    # -- actions ----------------------------------------------------------
    def _action(self, key: str) -> None:
        getattr(self, f"_action_{key}")()

    def _action_folder(self) -> None:
        dialog = SettingsDialog(self.settings, self)
        if dialog.exec() == SettingsDialog.DialogCode.Accepted:
            self.settings = dialog.values()
            self.store.save(self.settings)
            self.retranslate()

    def _action_new(self) -> None:
        try:
            path = create_quiz(self.settings.library_folder)  # type: ignore[arg-type]
        except (OSError, PubquizzerError) as exc:
            QMessageBox.warning(self, tr("New quiz"), str(exc))
            return
        self.refresh()
        if self.on_edit is not None:
            self.on_edit(path)
        else:
            QMessageBox.information(self, tr("New quiz"), str(path))

    def _action_start(self) -> None:
        """Q5: collect team names, create the run file, open the scorer."""
        entry = self._selected_entry()
        if entry is None or self.settings.library_folder is None:
            return
        dialog = TeamNamesDialog(entry.title, self)
        if dialog.exec() != TeamNamesDialog.DialogCode.Accepted:
            return
        try:
            run_path = start_run(self.settings.library_folder, entry.path, dialog.team_names())
        except (OSError, PubquizzerError) as exc:
            QMessageBox.warning(self, tr("Start quiz…"), str(exc))
            return
        self.refresh()
        if self.on_start_run is not None:
            self.on_start_run(run_path)
        else:
            QMessageBox.information(self, tr("Start quiz…"), str(run_path))

    def _action_import(self) -> None:
        names, _ = QFileDialog.getOpenFileNames(
            self,
            tr("Import…"),
            str(Path.home()),
            "Pubquizzer (*.pubquiz.json *.pubquizrun.json)",
        )
        problems: list[str] = []
        for name in names:
            try:
                result = import_file(name, self.settings.library_folder)  # type: ignore[arg-type]
                if result.media_missing:
                    problems.append(f"{Path(name).name}: {', '.join(result.media_missing)}")
            except (OSError, PubquizzerError) as exc:
                problems.append(str(exc))
        self.refresh()
        if problems:
            QMessageBox.warning(self, tr("Import…"), "\n".join(problems))

    def _action_export(self) -> None:
        entry = self._selected_entry()
        if entry is None:
            return
        folder = QFileDialog.getExistingDirectory(self, tr("Export…"), str(Path.home()))
        if not folder:
            return
        try:
            result = export_file(entry.path, folder)
        except (OSError, PubquizzerError) as exc:
            QMessageBox.warning(self, tr("Export…"), str(exc))
            return
        if result.media_missing:
            QMessageBox.warning(
                self,
                tr("Export…"),
                tr("Missing media: {media}").format(media=", ".join(result.media_missing)),
            )

    def _action_delete(self) -> None:
        entry = self._selected_entry()
        if entry is None:
            return
        answer = QMessageBox.question(self, tr("Delete"), f"{entry.title}\n{entry.path}")
        if answer == QMessageBox.StandardButton.Yes:
            delete_file(entry.path)
            self.refresh()

    def _action_refresh(self) -> None:
        self.refresh()

    def _open_selected(self) -> None:
        entry = self._selected_entry()
        if entry is not None:
            DetailDialog(
                entry, self, on_edit=self.on_edit, on_open_run=self.on_start_run
            ).exec()

    # -- translation ------------------------------------------------------
    def retranslate(self) -> None:
        for key, label in _TOOLBAR:
            self.buttons[key].setText(tr(label))
        self.tree.setHeaderLabels([tr("Title"), tr("Author"), tr("Questions"), tr("Max. points")])
        self.refresh()
