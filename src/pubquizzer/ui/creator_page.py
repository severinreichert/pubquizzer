"""Pubquiz-Creator (3.2): edit a quiz template with tree + detail panels.

Thin Qt view (A8/D18): all validation and structure logic lives in
:mod:`pubquizzer.core.creator`. The page edits *drafts* (plain dicts) and only
writes to disk when the draft is fully valid (D19).
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView,
    QColorDialog,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QSplitter,
    QStackedWidget,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..core.creator import (
    add_question,
    add_round,
    build_quiz,
    collect_problems,
    duplicate_question,
    duplicate_round,
    load_draft,
    move_question,
    move_round,
    remove_question,
)
from ..core.errors import PubquizzerError
from ..core.question_types import DEFAULT_REGISTRY
from ..core.quiz_io import save_quiz
from ..core.themes import PRESETS, find_preset, get_preset
from ..i18n import tr
from .question_editors import create_editor

#: autosave debounce in milliseconds (D20: optional, off by default)
_AUTOSAVE_DELAY_MS = 2000

#: tree selection stored in UserRole: (kind, round index, question index)
QuizSelection = tuple[str, int | None, int | None]


class _ColorButton(QPushButton):
    """Small button showing one theme colour; opens a colour picker."""

    picked = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._color = ""
        self.clicked.connect(self._pick)

    def set_color(self, color: str) -> None:
        self._color = color or ""
        style = (
            f"background-color: {self._color};"
            if self._color
            else "background-color: palette(base);"
        )
        self.setStyleSheet(style)
        self.setText(self._color or tr("(inherit)"))

    def color(self) -> str:
        return self._color

    def _pick(self) -> None:
        start = QColor(self._color) if self._color else QColor("#FDF6EC")
        color = QColorDialog.getColor(start, self, tr("Choose colour…"))
        if color.isValid():
            self.set_color(color.name().upper())
            self.picked.emit(self._color)


class _ThemeGroup(QWidget):
    """Preset palette combo plus background/foreground/accent pickers.

    The combo offers the curated pastel presets (step 6); picking one fills
    the three colours, custom colours still work and simply mark the theme
    as “(custom)” (6.1).
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.preset_box = QComboBox()
        self.preset_box.addItem(tr("(custom)"), "")
        for preset in PRESETS:
            self.preset_box.addItem(tr(preset.name), preset.id)
        self.preset_box.currentIndexChanged.connect(self._preset_chosen)
        layout.addWidget(self.preset_box)
        self.buttons: dict[str, _ColorButton] = {}
        for name in ("background", "foreground", "accent"):
            button = _ColorButton()
            button.picked.connect(lambda _color, n=name: self._changed(n))
            self.buttons[name] = button
            layout.addWidget(button)
        self.clear_button = QPushButton(tr("Clear"))
        self.clear_button.clicked.connect(self._clear)
        layout.addWidget(self.clear_button)
        layout.addStretch(1)
        self._target: dict[str, object] | None = None

    #: callback(str theme key) set by the page
    changed = None

    def bind(self, theme: dict) -> None:
        """Show the values of ``theme``; pickers write back into it."""
        self._target = theme
        for name, button in self.buttons.items():
            button.set_color(str(theme.get(name, "")))
        preset = find_preset(
            str(theme.get("background", "")),
            str(theme.get("foreground", "")),
            str(theme.get("accent", "")),
        )
        self.preset_box.blockSignals(True)
        index = self.preset_box.findData(preset.id if preset else "")
        self.preset_box.setCurrentIndex(max(index, 0))
        self.preset_box.blockSignals(False)

    def _preset_chosen(self, _index: int) -> None:
        """Fill the three colour fields with the selected preset (step 6)."""
        preset_id = self.preset_box.currentData()
        if not preset_id or self._target is None:
            return  # “(custom)”: keep manual editing
        preset = get_preset(str(preset_id))
        if preset is None:
            return
        for name, value in (
            ("background", preset.background),
            ("foreground", preset.foreground),
            ("accent", preset.accent),
        ):
            self._target[name] = value
            self.buttons[name].set_color(value)
        if self.changed is not None:
            self.changed()

    def _changed(self, _name: str) -> None:
        if self._target is not None and self.changed is not None:
            self.changed()

    def _clear(self) -> None:
        if self._target is None:
            return
        for name in self.buttons:
            self._target[name] = ""
            self.buttons[name].set_color("")
        self.preset_box.blockSignals(True)
        self.preset_box.setCurrentIndex(0)  # “(custom)” - empty is not a preset
        self.preset_box.blockSignals(False)
        if self.changed is not None:
            self.changed()

    def retranslate(self) -> None:
        self.preset_box.setItemText(0, tr("(custom)"))
        for index, preset in enumerate(PRESETS, start=1):
            self.preset_box.setItemText(index, tr(preset.name))
        for button in self.buttons.values():
            button.set_color(button.color())
        self.clear_button.setText(tr("Clear"))


class CreatorPage(QWidget):
    """Edit one quiz template; emits ``state_changed`` for the window title."""

    back_requested = Signal()
    state_changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.draft: dict | None = None
        self.path: Path | None = None
        self.dirty = False
        self.autosave_enabled = False
        self.current_selection: QuizSelection | None = None

        self._autosave_timer = QTimer(self)
        self._autosave_timer.setSingleShot(True)
        self._autosave_timer.setInterval(_AUTOSAVE_DELAY_MS)
        self._autosave_timer.timeout.connect(lambda: self.save(silent=True))

        layout = QVBoxLayout(self)
        self._build_toolbar(layout)
        splitter = QSplitter(self)
        layout.addWidget(splitter, 1)

        self.tree = QTreeWidget()
        self.tree.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tree.itemSelectionChanged.connect(self._selection_changed)
        splitter.addWidget(self.tree)

        self.panels = QStackedWidget()
        splitter.addWidget(self.panels)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)

        self._build_quiz_panel()
        self._build_round_panel()
        self._build_question_panel()

        self.status = QLabel("")
        layout.addWidget(self.status)

        shortcut = QShortcut(QKeySequence.Save, self)
        shortcut.activated.connect(lambda: self.save())

        self.retranslate()

    # ------------------------------------------------------------------
    # building the UI
    # ------------------------------------------------------------------
    def _build_toolbar(self, layout: QVBoxLayout) -> None:
        toolbar = QHBoxLayout()
        self.buttons: dict[str, QPushButton | QMenu] = {}
        self.back_button = QPushButton("")
        self.back_button.clicked.connect(self.back_requested)
        toolbar.addWidget(self.back_button)
        toolbar.addSpacing(12)

        self.add_round_button = QPushButton("")
        self.add_round_button.clicked.connect(self._add_round)
        toolbar.addWidget(self.add_round_button)

        self.add_question_button = QToolButton()
        self.add_question_button.setPopupMode(QToolButton.InstantPopup)
        self.add_question_button.setMenu(QMenu(self))
        # InstantPopup never emits `clicked`; the menu must be (re)built right
        # before it is shown so it is also fresh after a language switch.
        self.add_question_button.menu().aboutToShow.connect(self._show_type_menu)
        toolbar.addWidget(self.add_question_button)

        for key, slot in (("up", lambda: self._move(1)), ("down", lambda: self._move(-1))):
            button = QPushButton("")
            button.clicked.connect(slot)
            self.buttons[key] = button
            toolbar.addWidget(button)
        self.duplicate_button = QPushButton("")
        self.duplicate_button.clicked.connect(self._duplicate)
        toolbar.addWidget(self.duplicate_button)
        toolbar.addStretch(1)
        self.save_button = QPushButton("")
        self.save_button.clicked.connect(lambda: self.save())
        toolbar.addWidget(self.save_button)
        layout.addLayout(toolbar)

    def _build_quiz_panel(self) -> None:
        panel = QWidget()
        form = QFormLayout(panel)
        self.quiz_title_edit = QLineEdit()
        self.quiz_title_edit.textChanged.connect(self._mark_dirty)
        form.addRow(tr("Title:"), self.quiz_title_edit)
        self.quiz_author_edit = QLineEdit()
        self.quiz_author_edit.textChanged.connect(self._mark_dirty)
        form.addRow(tr("Author:"), self.quiz_author_edit)
        self.quiz_desc_edit = QPlainTextEdit()
        self.quiz_desc_edit.textChanged.connect(self._mark_dirty)
        form.addRow(tr("Description:"), self.quiz_desc_edit)
        self.quiz_theme = _ThemeGroup()
        self.quiz_theme.changed = self._mark_dirty
        form.addRow(tr("Theme:"), self.quiz_theme)
        self.panels.addWidget(panel)

    def _build_round_panel(self) -> None:
        panel = QWidget()
        form = QFormLayout(panel)
        self.round_title_edit = QLineEdit()
        self.round_title_edit.textChanged.connect(self._mark_dirty)
        form.addRow(tr("Title:"), self.round_title_edit)
        self.round_timer_spin = QSpinBox()
        self.round_timer_spin.setRange(0, 24 * 3600)
        self.round_timer_spin.valueChanged.connect(self._mark_dirty)
        form.addRow(tr("Timer (seconds):"), self.round_timer_spin)
        self.round_theme = _ThemeGroup()
        self.round_theme.changed = self._mark_dirty
        form.addRow(tr("Theme:"), self.round_theme)
        self.panels.addWidget(panel)

    def _build_question_panel(self) -> None:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        form = QFormLayout()
        self.type_label = QLabel("")
        form.addRow(tr("Type:"), self.type_label)
        self.prompt_edit = QPlainTextEdit()
        self.prompt_edit.textChanged.connect(self._mark_dirty)
        form.addRow(tr("Prompt:"), self.prompt_edit)
        self.points_spin = QDoubleSpinBox()
        self.points_spin.setRange(0.0, 1e9)
        self.points_spin.setDecimals(2)
        self.points_spin.valueChanged.connect(self._mark_dirty)
        form.addRow(tr("Points:"), self.points_spin)
        self.weight_spin = QDoubleSpinBox()
        self.weight_spin.setRange(0.0, 1e9)
        self.weight_spin.setDecimals(2)
        self.weight_spin.valueChanged.connect(self._mark_dirty)
        form.addRow(tr("Weight:"), self.weight_spin)
        self.notes_edit = QPlainTextEdit()
        self.notes_edit.textChanged.connect(self._mark_dirty)
        form.addRow(tr("Notes:"), self.notes_edit)
        layout.addLayout(form)

        self.editor_host = QVBoxLayout()
        layout.addLayout(self.editor_host, 1)
        self.editor: QWidget | None = None

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self.delete_question_button = QPushButton(tr("Delete question"))
        self.delete_question_button.clicked.connect(self._delete_question)
        buttons.addWidget(self.delete_question_button)
        layout.addLayout(buttons)
        self.panels.addWidget(panel)

    # ------------------------------------------------------------------
    # opening / loading
    # ------------------------------------------------------------------
    def open_quiz(self, path: str | Path) -> None:
        """Load ``path`` into the editor; raises PubquizzerError/OSError.

        The load happens *before* the state is re-pointed, so a bad file
        leaves the previous draft (and its autosave target) untouched.
        """
        draft = load_draft(path)
        self.path = Path(path)
        self.draft = draft
        self.dirty = False
        self._autosave_timer.stop()
        self._rebuild_tree()
        self.state_changed.emit()
        self._refresh_status()

    def _rebuild_tree(self) -> None:
        self.tree.blockSignals(True)
        self.tree.clear()
        if self.draft is None:
            self.tree.blockSignals(False)
            return
        quiz_item = QTreeWidgetItem([tr("Quiz")])
        quiz_item.setData(0, Qt.UserRole, ("quiz", None, None))
        self.tree.addTopLevelItem(quiz_item)
        for r_index, round_draft in enumerate(self.draft.get("rounds", [])):
            title = str(round_draft.get("title", "")).strip() or tr("Round {n}").format(
                n=r_index + 1
            )
            round_item = QTreeWidgetItem([title])
            round_item.setData(0, Qt.UserRole, ("round", r_index, None))
            quiz_item.addChild(round_item)
            for q_index, question in enumerate(round_draft.get("questions", [])):
                prompt = str(question.get("prompt", "")).strip() or tr(
                    "(no prompt)"
                )
                question_item = QTreeWidgetItem(
                    [f"{q_index + 1}. {prompt} ({question.get('type', '?')})"]
                )
                question_item.setData(
                    0, Qt.UserRole, ("question", r_index, q_index)
                )
                round_item.addChild(question_item)
            round_item.setExpanded(True)
        quiz_item.setExpanded(True)
        self.tree.setCurrentItem(quiz_item)
        self.tree.blockSignals(False)
        self._selection_changed()

    # ------------------------------------------------------------------
    # selection -> panels
    # ------------------------------------------------------------------
    def _current_item_data(self) -> QuizSelection | None:
        item = self.tree.currentItem()
        return item.data(0, Qt.UserRole) if item is not None else None

    def _selection_changed(self) -> None:
        if self.draft is not None:
            self._sync_panels()  # keep edits of the panel we are leaving
        selection = self._current_item_data()
        if self.draft is None or selection is None:
            self.current_selection = None
            self.panels.setCurrentIndex(0)
            return
        self.current_selection = selection
        kind = selection[0]
        if kind == "quiz":
            self._fill_quiz_panel()
            self.panels.setCurrentIndex(0)
        elif kind == "round":
            self._fill_round_panel(selection[1])
            self.panels.setCurrentIndex(1)
        else:
            self._fill_question_panel(selection[1], selection[2])
            self.panels.setCurrentIndex(2)
        self._update_move_buttons()

    def _fill_quiz_panel(self) -> None:
        draft = self.draft or {}
        self._set_guarded(self.quiz_title_edit, str(draft.get("title", "")))
        self._set_guarded(self.quiz_author_edit, str(draft.get("author", "")))
        self._set_guarded(self.quiz_desc_edit, str(draft.get("description", "")))
        self.quiz_theme.bind(draft.setdefault("theme", {}))

    def _fill_round_panel(self, r_index: int) -> None:
        round_draft = self.draft["rounds"][r_index]  # type: ignore[index]
        self._set_guarded(self.round_title_edit, str(round_draft.get("title", "")))
        duration = round_draft.get("duration_seconds")
        self._set_guarded(
            self.round_timer_spin, int(duration) if duration else 0
        )
        self.round_theme.bind(round_draft.setdefault("theme", {}))

    def _fill_question_panel(self, r_index: int, q_index: int) -> None:
        question = self.draft["rounds"][r_index]["questions"][q_index]  # type: ignore[index]
        type_id = str(question.get("type", ""))
        label = tr("Custom ({type_id})").format(type_id=type_id)
        for question_type in DEFAULT_REGISTRY:
            if question_type.type_id == type_id:
                label = tr(question_type.label)
        self._set_guarded(self.type_label, label)
        self._set_guarded(self.prompt_edit, str(question.get("prompt", "")))
        self._set_guarded(self.points_spin, float(question.get("points", 1.0)))
        self._set_guarded(self.weight_spin, float(question.get("weight", 1.0)))
        self._set_guarded(self.notes_edit, str(question.get("notes", "")))
        self._load_editor(question)

    def _load_editor(self, question: dict) -> None:
        while self.editor_host.count():
            item = self.editor_host.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self.editor = create_editor(str(question.get("type", "")), self)
        self.editor.changed = self._mark_dirty
        self.editor.load(question)
        self.editor_host.addWidget(self.editor)

    @staticmethod
    def _set_guarded(widget, value) -> None:
        """Set a widget value without triggering the dirty signal."""
        widget.blockSignals(True)
        try:
            if isinstance(widget, QPlainTextEdit):
                widget.setPlainText(value)
            elif isinstance(widget, (QSpinBox, QDoubleSpinBox)):
                widget.setValue(value)
            else:
                widget.setText(value)
        finally:
            widget.blockSignals(False)

    # ------------------------------------------------------------------
    # actions
    # ------------------------------------------------------------------
    def _selected_question(self) -> dict | None:
        selection = self.current_selection
        if self.draft is None or selection is None or selection[0] != "question":
            return None
        return self.draft["rounds"][selection[1]]["questions"][selection[2]]  # type: ignore[index]

    def _add_round(self) -> None:
        if self.draft is None:
            return
        add_round(self.draft)
        self._after_structure_change(select=("round", None, None))

    def _show_type_menu(self) -> None:
        menu = self.add_question_button.menu()
        menu.clear()
        for question_type in DEFAULT_REGISTRY:
            action = menu.addAction(tr(question_type.label))
            action.triggered.connect(
                lambda _checked=False, t=question_type.type_id: self._add_question(t)
            )
        menu.addSeparator()
        custom = menu.addAction(tr("Custom type…"))
        custom.triggered.connect(self._add_custom_question)

    def _add_question(self, type_id: str) -> None:
        if self.draft is None:
            return
        target = self.current_selection
        if target is not None and target[0] in ("round", "question"):
            r_index = target[1]
        else:
            r_index = 0 if self.draft.get("rounds") else None
        if r_index is None or r_index >= len(self.draft["rounds"]):
            QMessageBox.information(
                self, tr("Add question"), tr("Add a round first.")
            )
            return
        try:
            add_question(self.draft["rounds"][r_index], type_id, DEFAULT_REGISTRY)
        except PubquizzerError as exc:
            QMessageBox.warning(self, tr("Add question"), str(exc))
            return
        # select the new question (appended at the end of the round)
        new_index = len(self.draft["rounds"][r_index]["questions"]) - 1
        self._after_structure_change(select=("question", r_index, new_index))

    def _add_custom_question(self) -> None:
        from PySide6.QtWidgets import QInputDialog

        type_id, ok = QInputDialog.getText(
            self, tr("Custom type…"), tr("Registered question type id:")
        )
        if not ok or not type_id.strip():
            return
        self._add_question(type_id.strip())

    def _delete_question(self) -> None:
        selection = self.current_selection
        if self.draft is None or selection is None or selection[0] != "question":
            return
        answer = QMessageBox.question(self, tr("Delete question"), tr("Delete this question?"))
        if answer != QMessageBox.StandardButton.Yes:
            return
        remove_question(self.draft["rounds"][selection[1]], selection[2])
        self._after_structure_change(select=selection)

    def _move(self, delta: int) -> None:
        selection = self.current_selection
        if self.draft is None or selection is None:
            return
        kind, r_index, q_index = selection
        moved = False
        if kind == "question":
            moved = move_question(self.draft["rounds"][r_index], q_index, -delta)
        elif kind == "round":
            moved = move_round(self.draft, r_index, -delta)
        if moved:
            new_r = r_index + (-delta if kind == "round" else 0)
            new_q = q_index - delta if kind == "question" else None
            self._after_structure_change(select=(kind, new_r, new_q))

    def _duplicate(self) -> None:
        selection = self.current_selection
        if self.draft is None or selection is None:
            return
        kind, r_index, q_index = selection
        if kind == "question":
            new_index = duplicate_question(self.draft["rounds"][r_index], q_index)
            selection = (kind, r_index, new_index)
        elif kind == "round":
            new_index = duplicate_round(self.draft, r_index)
            selection = (kind, new_index, None)
        else:
            return
        if new_index is not None:
            self._after_structure_change(select=selection)

    def _after_structure_change(self, select: QuizSelection | None = None) -> None:
        self._rebuild_tree()
        if select is not None:
            self._select_item(select)
        self._mark_dirty()

    def _select_item(self, selection: QuizSelection) -> None:
        kind, r_index, q_index = selection
        stack = [self.tree.topLevelItem(0)]
        if kind == "quiz" or r_index is None:
            target = stack[0]
        else:
            target = stack[0].child(r_index) if stack[0].childCount() > r_index else None
            if (
                kind == "question"
                and target is not None
                and q_index is not None
                and target.childCount() > q_index
            ):
                target = target.child(q_index)
        if target is not None:
            self.tree.setCurrentItem(target)

    def _update_move_buttons(self) -> None:
        selection = self.current_selection
        movable = (
            self.draft is not None
            and selection is not None
            and selection[0] in ("round", "question")
        )
        for key in ("up", "down"):
            button = self.buttons.get(key)
            if isinstance(button, QPushButton):
                button.setEnabled(bool(movable))
        if isinstance(self.duplicate_button, QPushButton):
            self.duplicate_button.setEnabled(bool(movable))
        self.add_question_button.setEnabled(self.draft is not None)
        self.add_round_button.setEnabled(self.draft is not None)

    # ------------------------------------------------------------------
    # saving (D19/D20)
    # ------------------------------------------------------------------
    def _sync_panels(self) -> None:
        """Write the visible panel widgets back into the draft."""
        selection = self.current_selection
        if self.draft is None or selection is None:
            return
        kind, r_index, q_index = selection
        if kind == "quiz":
            self.draft["title"] = self.quiz_title_edit.text()
            self.draft["author"] = self.quiz_author_edit.text()
            self.draft["description"] = self.quiz_desc_edit.toPlainText()
        elif kind == "round" and r_index is not None:
            round_draft = self.draft["rounds"][r_index]
            round_draft["title"] = self.round_title_edit.text()
            round_draft["duration_seconds"] = self.round_timer_spin.value()
        elif kind == "question" and r_index is not None and q_index is not None:
            question = self.draft["rounds"][r_index]["questions"][q_index]
            question["prompt"] = self.prompt_edit.toPlainText()
            question["points"] = self.points_spin.value()
            question["weight"] = self.weight_spin.value()
            question["notes"] = self.notes_edit.toPlainText()
            if self.editor is not None:
                self.editor.apply()

    def _mark_dirty(self, *_args) -> None:
        if self.draft is None:
            return
        self._sync_panels()
        if not self.dirty:
            self.dirty = True
        self._refresh_status()
        self.state_changed.emit()
        if self.autosave_enabled:
            self._autosave_timer.start()

    def _refresh_status(self) -> None:
        if self.draft is None:
            self.status.setText("")
            return
        problems = collect_problems(self.draft)
        if not problems:
            self.status.setText(tr("Ready to save."))
        else:
            self.status.setText(
                tr("{count} problem(s) - the quiz cannot be saved yet.").format(
                    count=len(problems)
                )
            )

    def save(self, silent: bool = False) -> bool:
        """Validate and write the draft; ``silent`` is used by autosave."""
        if self.draft is None or self.path is None:
            return False
        self._sync_panels()
        quiz, problems = build_quiz(self.draft)
        if quiz is None:
            if not silent:
                QMessageBox.warning(
                    self,
                    tr("Cannot save yet"),
                    "\n".join(f"• {problem}" for problem in problems),
                )
            return False
        try:
            save_quiz(quiz, self.path)
        except (OSError, PubquizzerError) as exc:
            if not silent:
                QMessageBox.warning(self, tr("Cannot save yet"), str(exc))
            return False
        self.dirty = False
        self._autosave_timer.stop()
        self._refresh_status()
        self.state_changed.emit()
        if not silent:
            QMessageBox.information(
                self, tr("Quiz saved"), str(self.path)
            )
        return True

    def confirm_leave(self) -> bool:
        """Prompt for unsaved changes; True means it is safe to leave."""
        if not self.dirty:
            return True
        answer = QMessageBox.question(
            self,
            tr("Unsaved changes"),
            tr("The quiz has unsaved changes. Save before leaving?"),
            QMessageBox.StandardButton.Save
            | QMessageBox.StandardButton.Discard
            | QMessageBox.StandardButton.Cancel,
        )
        if answer == QMessageBox.StandardButton.Cancel:
            return False
        if answer == QMessageBox.StandardButton.Save:
            return self.save(silent=True)
        return True

    # ------------------------------------------------------------------
    # translation
    # ------------------------------------------------------------------
    def retranslate(self) -> None:
        self.back_button.setText(tr("← Library"))
        self.add_round_button.setText(tr("Add round"))
        self.add_question_button.setText(tr("Add question"))
        self.buttons["up"].setText(tr("Up"))
        self.buttons["down"].setText(tr("Down"))
        self.duplicate_button.setText(tr("Duplicate"))
        self.save_button.setText(tr("Save"))
        self.delete_question_button.setText(tr("Delete question"))
        self.quiz_theme.retranslate()
        self.round_theme.retranslate()
        if self.editor is not None:
            self.editor.retranslate()
        if self.draft is not None:
            self._rebuild_tree()
        self._refresh_status()
        self.state_changed.emit()
