"""Application shell: QApplication + main window with a view stack (step 2).

Later steps add pages to the stack (creator, scorer); the presenter gets its
own top-level window (step 5). The window itself contains no quiz logic.
"""

from __future__ import annotations

import sys

from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QMessageBox,
    QStackedWidget,
)

from .. import APP_NAME, __version__
from ..core.library import SettingsStore
from ..i18n import set_language, tr
from .library_page import LibraryPage
from .settings_dialog import SettingsDialog


class MainWindow(QMainWindow):
    """Top level window; currently shows only the library page (step 2)."""

    def __init__(self, store: SettingsStore, parent=None) -> None:
        super().__init__(parent)
        self.store = store
        self.settings = store.load()
        self.setWindowTitle(APP_NAME)
        self.resize(760, 560)

        self.stack = QStackedWidget(self)
        self.setCentralWidget(self.stack)
        self.library_page = LibraryPage(store, self.stack)
        self.stack.addWidget(self.library_page)

        self._build_menus()
        self.retranslate()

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


def run(argv: list[str] | None = None) -> int:
    """Start the desktop application; returns the Qt event loop result."""
    app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName(APP_NAME)
    store = SettingsStore()
    settings = store.load()
    set_language(settings.language)
    window = MainWindow(store)
    window.show()
    return app.exec()
