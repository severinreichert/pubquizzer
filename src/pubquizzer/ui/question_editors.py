"""Per-question-type editor widgets for the creator (step 3, D22).

Every editor owns one question *draft* dict and writes the user's changes into
``draft["data"]``. Editors are registered per question type id; types without a
dedicated editor (or unknown ones) fall back to the raw-JSON editor. The
creator page owns the shared fields (prompt, points, weight, notes) - editors
only handle the type specific payload.
"""

from __future__ import annotations

import json
from typing import Any

from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from ..i18n import tr


class QuestionEditor(QWidget):
    """Base class: edit ``self.question['data']`` for one question type."""

    type_id = ""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        #: the live question draft dict this editor mutates (set by load())
        self.question: dict[str, Any] = {}
        #: callback invoked after every change; the creator page marks dirty
        self.changed = None
        #: True while load() rebuilds widgets; suppresses spurious notifies
        self._loading = False

    # -- interface used by the creator page -------------------------------
    def load(self, question: dict[str, Any]) -> None:
        self.question = question
        self._loading = True
        try:
            self._populate()
        finally:
            self._loading = False

    def apply(self) -> None:
        """Write widgets into ``self.question['data']`` (called on changes)."""

    def retranslate(self) -> None:
        self._populate()

    # -- helpers ------------------------------------------------------------
    def _notify(self) -> None:
        if self._loading:
            return
        self.apply()
        if self.changed is not None:
            self.changed()

    def _rows_widget(self) -> QVBoxLayout:
        box = QVBoxLayout()
        box.setContentsMargins(0, 0, 0, 0)
        self.rows_layout = box
        return box


def _option_row(single: bool):
    """One editable option line: selector + text field (+ remove button)."""
    row = QHBoxLayout()
    selector = QRadioButton() if single else QCheckBox()
    edit = QPlainTextEdit()
    edit.setMaximumHeight(40)
    remove = QPushButton(tr("Remove"))
    row.addWidget(selector)
    row.addWidget(edit, 1)
    row.addWidget(remove, 0)
    return selector, edit, remove, row


class _ChoiceEditor(QuestionEditor):
    """Shared plumbing for single/multiple choice option lists."""

    single = True

    def __init__(self, parent=None):
        super().__init__(parent)
        self.option_rows: list[tuple[Any, Any, Any]] = []
        self.group = QButtonGroup(self)
        self.group.buttonToggled.connect(lambda *_: self._notify())
        layout = QVBoxLayout(self)
        self.list_box = self._rows_widget()
        layout.addLayout(self.list_box)
        add_row = QHBoxLayout()
        self.add_button = QPushButton(tr("Add option"))
        self.add_button.clicked.connect(self._add_option)
        add_row.addWidget(self.add_button)
        add_row.addStretch(1)
        layout.addLayout(add_row)
        self._extras_layout: QFormLayout | None = None

    def _add_option(self, option_id: str = "", text: str = "", selected: bool = False) -> None:
        if self.single:
            selector, edit, remove, row = _option_row(single=True)
            self.group.addButton(selector)
            selector.setChecked(selected)
        else:
            selector, edit, remove, row = _option_row(single=False)
            selector.setChecked(selected)
            selector.toggled.connect(lambda *_: self._notify())
        edit.setPlainText(text)
        edit.textChanged.connect(self._notify)
        remove.clicked.connect(lambda _=False: self._remove_row(len(self.option_rows)))
        self.list_box.addLayout(row)
        self.option_rows.append((selector, edit, remove))

    def _remove_row(self, index: int) -> None:
        if 0 <= index < len(self.option_rows):
            selector = self.option_rows[index][0]
            if self.single:
                self.group.removeButton(selector)
            self.option_rows.pop(index)
        self._rebuild_rows()

    def _clear_rows(self) -> None:
        while self.list_box.count():
            item = self.list_box.takeAt(0)
            layout = item.layout()
            if layout is not None:
                while layout.count():
                    widget = layout.takeAt(0).widget()
                    if widget is not None:
                        widget.deleteLater()
        self.option_rows = []

    def _rebuild_rows(self) -> None:
        state = self._read_widgets()
        self._clear_rows()
        for entry in state:
            self._add_option(*entry)
        self._notify()

    def _read_widgets(self) -> list[tuple[str, str, bool]]:
        entries = []
        for index, (selector, edit, _remove) in enumerate(self.option_rows):
            option_id = chr(ord("a") + index)
            selected = selector.isChecked()
            entries.append((option_id, edit.toPlainText(), selected))
        return entries

    def _options_payload(self) -> list[dict[str, Any]]:
        return [
            {"id": option_id, "text": text}
            for option_id, text, _selected in self._read_widgets()
        ]

    def _populate(self) -> None:
        data = self.question.get("data", {})
        self._clear_rows()
        correct = data.get("correct", "" if self.single else [])
        if isinstance(correct, str):
            correct = (correct,)
        options = data.get("options") or [{"id": "a"}, {"id": "b"}]
        for index, option in enumerate(options):
            option_id = str(option.get("id", "")) or chr(ord("a") + index)
            selected = option_id in correct
            self._add_option(option_id, str(option.get("text", "")), selected)

    def apply(self) -> None:
        data = self.question.setdefault("data", {})
        data["options"] = self._options_payload()
        entries = self._read_widgets()
        if self.single:
            data["correct"] = next(
                (option_id for option_id, _text, selected in entries if selected), ""
            )
        else:
            data["correct"] = [
                option_id for option_id, _text, selected in entries if selected
            ]
        self._apply_extras(data)

    def _apply_extras(self, data: dict[str, Any]) -> None:
        """Hook for subclasses with extra payload fields."""


class SingleChoiceEditor(_ChoiceEditor):
    """Exactly one correct option (all-or-nothing scoring)."""

    type_id = "single_choice"
    single = True


class MultipleChoiceEditor(_ChoiceEditor):
    """One or more correct options, partial or all-or-nothing scoring."""

    type_id = "multiple_choice"
    single = False

    def _build_extras(self) -> None:
        self.scoring_box = QComboBox()
        self.scoring_box.addItem(tr("Partial points"), "partial")
        self.scoring_box.addItem(tr("All or nothing"), "all_or_nothing")
        self.scoring_box.currentIndexChanged.connect(self._notify)
        form = QFormLayout()
        form.addRow(tr("Scoring:"), self.scoring_box)
        self.layout().insertLayout(1, form)

    def _populate(self) -> None:
        if not hasattr(self, "scoring_box"):
            self._build_extras()
        super()._populate()
        scoring = self.question.get("data", {}).get("scoring", "partial")
        index = self.scoring_box.findData(scoring)
        self.scoring_box.setCurrentIndex(max(index, 0))

    def _apply_extras(self, data: dict[str, Any]) -> None:
        data["scoring"] = str(self.scoring_box.currentData())


class FreeTextEditor(QuestionEditor):
    """Accepted answers (one per line) plus the scoring mode."""

    type_id = "free_text"

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(tr("Accepted answers (one per line):")))
        self.answers_edit = QPlainTextEdit()
        self.answers_edit.textChanged.connect(self._notify)
        layout.addWidget(self.answers_edit, 1)
        self.scoring_box = QComboBox()
        self.scoring_box.addItem(tr("Partial points"), "partial")
        self.scoring_box.addItem(tr("All or nothing"), "all_or_nothing")
        self.scoring_box.currentIndexChanged.connect(self._notify)
        form = QFormLayout()
        form.addRow(tr("Scoring:"), self.scoring_box)
        layout.addLayout(form)

    def _populate(self) -> None:
        data = self.question.get("data", {})
        answers = data.get("accepted_answers") or [""]
        self.answers_edit.setPlainText("\n".join(answers))
        index = self.scoring_box.findData(data.get("scoring", "partial"))
        self.scoring_box.setCurrentIndex(max(index, 0))

    def apply(self) -> None:
        data = self.question.setdefault("data", {})
        data["accepted_answers"] = [
            line for line in self.answers_edit.toPlainText().splitlines()
        ]
        data["scoring"] = str(self.scoring_box.currentData())


class EstimationEditor(QuestionEditor):
    """Target value, tolerance and scoring mode for number questions."""

    type_id = "estimation"

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.target_spin = QDoubleSpinBox()
        self.target_spin.setRange(-1e12, 1e12)
        self.target_spin.setDecimals(3)
        self.target_spin.valueChanged.connect(self._notify)
        form.addRow(tr("Target:"), self.target_spin)
        self.unit_edit = QLineEdit()
        self.unit_edit.textChanged.connect(self._notify)
        form.addRow(tr("Unit:"), self.unit_edit)
        self.tolerance_kind_box = QComboBox()
        self.tolerance_kind_box.addItem(tr("Relative (percent)"), "relative")
        self.tolerance_kind_box.addItem(tr("Absolute"), "absolute")
        self.tolerance_kind_box.currentIndexChanged.connect(self._notify)
        form.addRow(tr("Tolerance kind:"), self.tolerance_kind_box)
        self.tolerance_spin = QDoubleSpinBox()
        self.tolerance_spin.setRange(0.001, 1e12)
        self.tolerance_spin.setDecimals(3)
        self.tolerance_spin.valueChanged.connect(self._notify)
        form.addRow(tr("Tolerance:"), self.tolerance_spin)
        self.scoring_box = QComboBox()
        self.scoring_box.addItem(tr("Tolerance band"), "tolerance_band")
        self.scoring_box.addItem(tr("Linear decay"), "linear_decay")
        self.scoring_box.addItem(tr("Closest wins"), "closest_wins")
        self.scoring_box.currentIndexChanged.connect(self._notify)
        form.addRow(tr("Scoring:"), self.scoring_box)
        self.decay_spin = QDoubleSpinBox()
        self.decay_spin.setRange(0.001, 1e12)
        self.decay_spin.setDecimals(3)
        self.decay_spin.valueChanged.connect(self._notify)
        form.addRow(tr("Decay distance:"), self.decay_spin)
        layout.addLayout(form)

    def _populate(self) -> None:
        data = self.question.get("data", {})
        self.target_spin.setValue(float(data.get("target", 1.0)))
        self.unit_edit.setText(str(data.get("unit", "")))
        kind_index = self.tolerance_kind_box.findData(data.get("tolerance_kind", "relative"))
        self.tolerance_kind_box.setCurrentIndex(max(kind_index, 0))
        self.tolerance_spin.setValue(float(data.get("tolerance", 10.0)))
        scoring = data.get("scoring", "tolerance_band")
        scoring_index = self.scoring_box.findData(scoring)
        self.scoring_box.setCurrentIndex(max(scoring_index, 0))
        self.decay_spin.setValue(float(data.get("decay_distance") or 1.0))
        self._toggle_decay()

    def _toggle_decay(self) -> None:
        self.decay_spin.setEnabled(
            self.scoring_box.currentData() == "linear_decay"
        )

    def apply(self) -> None:
        data = self.question.setdefault("data", {})
        data["target"] = self.target_spin.value()
        data["unit"] = self.unit_edit.text()
        data["tolerance_kind"] = str(self.tolerance_kind_box.currentData())
        data["tolerance"] = self.tolerance_spin.value()
        scoring = str(self.scoring_box.currentData())
        data["scoring"] = scoring
        if scoring == "linear_decay":
            data["decay_distance"] = self.decay_spin.value()
        self._toggle_decay()


class RawJsonEditor(QuestionEditor):
    """Fallback for question types without a dedicated editor (D22)."""

    type_id = "*"

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        self.hint = QLabel(tr("Raw JSON - no dedicated editor for this type."))
        layout.addWidget(self.hint)
        self.json_edit = QPlainTextEdit()
        self.json_edit.textChanged.connect(self._changed)
        layout.addWidget(self.json_edit, 1)
        self._loading = False

    def _populate(self) -> None:
        self._loading = True
        self.json_edit.setPlainText(
            json.dumps(self.question.get("data", {}), indent=2, ensure_ascii=False)
        )
        self._loading = False
        self.hint.setText(tr("Raw JSON - no dedicated editor for this type."))

    def _changed(self) -> None:
        if self._loading:
            return
        try:
            parsed = json.loads(self.json_edit.toPlainText())
        except json.JSONDecodeError:
            self.hint.setText(tr("Invalid JSON - the last valid version is kept."))
            return
        if not isinstance(parsed, dict):
            self.hint.setText(tr("JSON must be an object."))
            return
        self.hint.setText(tr("Raw JSON - no dedicated editor for this type."))
        self.question["data"] = parsed
        self._notify()


# --------------------------------------------------------------------------
# registry (D7/D22: extensible per type)
# --------------------------------------------------------------------------
_EDITORS: dict[str, type[QuestionEditor]] = {}


def register_editor(type_id: str, editor_class: type[QuestionEditor]) -> None:
    """Register the editor widget for a question type id."""
    _EDITORS[type_id] = editor_class


register_editor(SingleChoiceEditor.type_id, SingleChoiceEditor)
register_editor(MultipleChoiceEditor.type_id, MultipleChoiceEditor)
register_editor(FreeTextEditor.type_id, FreeTextEditor)
register_editor(EstimationEditor.type_id, EstimationEditor)


def create_editor(type_id: str, parent: QWidget | None = None) -> QuestionEditor:
    """Editor for ``type_id``; unknown types get the raw-JSON fallback."""
    editor_class = _EDITORS.get(type_id, RawJsonEditor)
    return editor_class(parent)


def known_editor_ids() -> tuple[str, ...]:
    return tuple(_EDITORS)
