"""Settings dialog: library folder (D2) and interface language (D12)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..core.library import DEFAULT_LANGUAGE, Settings
from ..i18n import SUPPORTED_LANGUAGES, tr


class SettingsDialog(QDialog):
    """Edit the persisted settings; call :meth:`values` after ``exec()``."""

    def __init__(self, settings: Settings, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Settings"))
        self._settings = settings
        layout = QVBoxLayout(self)

        folder_row = QHBoxLayout()
        folder_row.addWidget(QLabel(tr("Library folder:")))
        self.folder_edit = QLineEdit(str(settings.library_folder or ""))
        folder_row.addWidget(self.folder_edit, 1)
        self.browse_button = QPushButton(tr("Browse…"))
        self.browse_button.clicked.connect(self._browse)
        folder_row.addWidget(self.browse_button)
        layout.addLayout(folder_row)

        language_row = QHBoxLayout()
        language_row.addWidget(QLabel(tr("Language:")))
        self.language_box = QComboBox()
        for code in SUPPORTED_LANGUAGES:
            label = tr("English") if code == "en" else tr("German")
            self.language_box.addItem(label, code)
        current = (
            settings.language if settings.language in SUPPORTED_LANGUAGES else DEFAULT_LANGUAGE
        )
        self.language_box.setCurrentIndex(self.language_box.findData(current))
        language_row.addWidget(self.language_box)
        language_row.addStretch(1)
        layout.addLayout(language_row)

        self.autosave_check = QCheckBox(
            tr("Autosave in the creator (only while the quiz is valid)")
        )
        self.autosave_check.setChecked(bool(settings.autosave))
        layout.addWidget(self.autosave_check)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _browse(self) -> None:
        start = self.folder_edit.text() or str(Path.home())
        folder = QFileDialog.getExistingDirectory(self, tr("Library folder…"), start)
        if folder:
            self.folder_edit.setText(folder)

    def values(self) -> Settings:
        folder = self.folder_edit.text().strip()
        return Settings(
            library_folder=Path(folder) if folder else None,
            language=str(self.language_box.currentData()),
            autosave=bool(self.autosave_check.isChecked()),
        )

