"""Team-names dialog for starting a running quiz (step 4, Q5)."""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QPlainTextEdit,
    QVBoxLayout,
    QWidget,
)

from ..i18n import tr


class TeamNamesDialog(QDialog):
    """Collects one team name per line; call :meth:`team_names` after ``exec()``."""

    def __init__(
        self,
        quiz_title: str,
        parent: QWidget | None = None,
        initial: Sequence[str] = (),
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Start quiz…"))
        layout = QVBoxLayout(self)
        layout.addWidget(
            QLabel(tr("Teams of “{title}”, one name per line:").format(title=quiz_title))
        )
        self.names_edit = QPlainTextEdit("\n".join(initial))
        self.names_edit.setPlaceholderText(tr("One team name per line"))
        self.names_edit.setFixedHeight(160)
        layout.addWidget(self.names_edit)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def team_names(self) -> list[str]:
        """Entered names; empty lines dropped, surrounding whitespace stripped."""
        return [
            line.strip()
            for line in self.names_edit.toPlainText().splitlines()
            if line.strip()
        ]
