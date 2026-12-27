"""Application shell: QApplication + main window with a view stack (steps 2-3).

The scorer joins the stack in step 4; the presenter gets its own top-level
window in step 5. The window itself contains no quiz logic.
"""

from __future__ import annotations

import contextlib
import sys
from pathlib import Path

from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QMessageBox,
    QStackedWidget,
)

from .. import APP_NAME, __version__
from ..core.errors import PubquizzerError
from ..core.library import SettingsStore
from ..i18n import set_language, tr
from .creator_page import CreatorPage
from .library_page import LibraryPage
from .presenter_window import PresenterWindow
from .scorer_page import ScorerPage
from .settings_dialog import SettingsDialog
from .styles import APP_QSS


class MainWindow(QMainWindow):
    """Top level window with the library page and the creator page (steps 2-3)."""

    def __init__(self, store: SettingsStore, parent=None) -> None:
        super().__init__(parent)
        self.store = store
        self.settings = store.load()
        self.setWindowTitle(APP_NAME)
        self.resize(900, 600)

        self.stack = QStackedWidget(self)
        self.setCentralWidget(self.stack)
        self.library_page = LibraryPage(
            store, self.stack, on_edit=self.open_creator, on_start_run=self.open_scorer
        )
        self.stack.addWidget(self.library_page)
        self.creator_page = CreatorPage(self.stack)
        self.creator_page.back_requested.connect(self._show_library)
        self.creator_page.state_changed.connect(self._update_title)
        self.stack.addWidget(self.creator_page)
        self.creator_page.autosave_enabled = self.settings.autosave
        self.scorer_page = ScorerPage(self.stack)
        self.scorer_page.back_requested.connect(self._show_library)
        self.scorer_page.state_changed.connect(self._update_title)
        self.scorer_page.present_requested.connect(self.open_presenter)
        self.stack.addWidget(self.scorer_page)
        self.presenter: PresenterWindow | None = None

        self._build_menus()
        self.retranslate()

    # -- view switching ----------------------------------------------------
    def open_creator(self, path: str | Path) -> None:
        """Open a quiz template file in the creator page (D18)."""
        if not self.creator_page.confirm_leave():
            return
        try:
            self.creator_page.open_quiz(path)
        except (OSError, PubquizzerError) as exc:
            QMessageBox.warning(self, tr("Creator"), str(exc))
            return
        self.creator_page.autosave_enabled = self.settings.autosave
        self.stack.setCurrentWidget(self.creator_page)
        self._update_title()

    def open_scorer(self, path: str | Path) -> None:
        """Open a run file in the scorer page (step 4, Q4/Q5)."""
        if not self.creator_page.confirm_leave():
            return
        try:
            self.scorer_page.open_run(path)
        except (OSError, PubquizzerError) as exc:
            QMessageBox.warning(self, tr("Scorer"), str(exc))
            return
        self.stack.setCurrentWidget(self.scorer_page)
        self._update_title()

    def open_presenter(self, quiz) -> None:
        """Show the separate top-level presenter window (step 5, 3.4).

        With a second monitor attached the window moves there (dual-monitor
        capable, D9); F11/F toggles fullscreen inside the window.
        """
        if self.presenter is not None:
            self.presenter.close()
        self.presenter = PresenterWindow(
            quiz,
            style=self.settings.presenter_style,
            font_pt=self.settings.presenter_font_pt,
            parent=self,
        )
        # remember style/font changes in the settings (step 6)
        self.presenter.options_changed.connect(self._presenter_options_changed)
        self.presenter.show()
        self.presenter.go_to_second_screen()

    def _presenter_options_changed(self, style: str, font_pt: int) -> None:
        self.settings.presenter_style = style
        self.settings.presenter_font_pt = font_pt
        # keep the in-memory choice even if writing the settings fails
        with contextlib.suppress(OSError):
            self.store.save(self.settings)

    def _show_library(self) -> None:
        if not self.creator_page.confirm_leave():
            return
        self.scorer_page.confirm_leave()  # flush the always-on autosave (Q7)
        self.creator_page.draft = None
        self.creator_page.path = None
        self.creator_page.dirty = False
        self.stack.setCurrentWidget(self.library_page)
        self.library_page.refresh()
        self._update_title()

    def _update_title(self) -> None:
        if self.stack.currentWidget() is self.creator_page:
            name = self.creator_page.path.name if self.creator_page.path else tr("Creator")
            mark = " *" if self.creator_page.dirty else ""
            self.setWindowTitle(f"{name}{mark} - {APP_NAME}")
        elif self.stack.currentWidget() is self.scorer_page:
            name = self.scorer_page.path.name if self.scorer_page.path else tr("Scorer")
            self.setWindowTitle(f"{name} - {APP_NAME}")
        else:
            self.setWindowTitle(APP_NAME)

    def closeEvent(self, event) -> None:  # noqa: N802 (Qt naming)
        """Prompt for unsaved changes before closing (sheet 3.2)."""
        if not self.creator_page.confirm_leave():
            event.ignore()
            return
        self.scorer_page.confirm_leave()  # flush the run autosave before closing
        event.accept()

    def _build_menus(self) -> None:
        menu_bar = self.menuBar()
        self.file_menu = menu_bar.addMenu("")
        self.settings_action = self.file_menu.addAction("")
        self.settings_action.triggered.connect(self._open_settings)
        self.quit_action = self.file_menu.addAction("")
        self.quit_action.triggered.connect(self.close)
        self.help_menu = menu_bar.addMenu("")
        self.about_action = self.help_menu.addAction("")
        self.about_action.triggered.connect(self._about)

    def _open_settings(self) -> None:
        dialog = SettingsDialog(self.settings, self)
        if dialog.exec() != SettingsDialog.DialogCode.Accepted:
            return
        self.settings = dialog.values()
        self.store.save(self.settings)
        set_language(self.settings.language)
        self.library_page.settings = self.settings
        self.creator_page.autosave_enabled = self.settings.autosave
        self.retranslate()

    def _about(self) -> None:
        QMessageBox.about(
            self,
            tr("About Pubquizzer"),
            f"{APP_NAME} {__version__}\nMIT Licence - https://github.com/severinreichert/pubquizzer",
        )

    def retranslate(self) -> None:
        self.setWindowTitle(APP_NAME)
        self.file_menu.menuAction().setText(tr("File"))
        self.settings_action.setText(tr("Settings\u2026"))
        self.quit_action.setText(tr("Quit"))
        self.help_menu.menuAction().setText(tr("Help"))
        self.about_action.setText(tr("About Pubquizzer"))
        self.library_page.retranslate()
        self.creator_page.retranslate()
        self.scorer_page.retranslate()
        if self.presenter is not None:
            self.presenter.retranslate()
        self._update_title()


def run(argv: list[str] | None = None) -> int:
    """Start the desktop application; returns the Qt event loop result."""
    app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName(APP_NAME)
    app.setStyleSheet(APP_QSS)  # soft pastel shell styling (step 6, 6.1)
    store = SettingsStore()
    settings = store.load()
    set_language(settings.language)
    window = MainWindow(store)
    window.show()
    return app.exec()
