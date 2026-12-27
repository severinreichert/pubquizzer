"""Soft pastel stylesheet for the application shell (step 6, 6.1).

Simple but visually pleasing: a warm cream background, rounded buttons and
white inputs with a mint selection highlight. The presenter window applies
its own theme stylesheet on top of this, so quiz colours always win there.
"""

from __future__ import annotations

APP_QSS = """
QMainWindow, QDialog, QMessageBox {
    background-color: #FBF7EF;
}
QLabel, QCheckBox, QRadioButton {
    background: transparent;
}
QPushButton {
    background-color: #FFFFFF;
    border: 1px solid #D9CFBE;
    border-radius: 6px;
    padding: 5px 14px;
}
QPushButton:hover { background-color: #F3ECDD; }
QPushButton:pressed { background-color: #E8DFCC; }
QPushButton:disabled { color: #ABA498; }
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QPlainTextEdit, QTextEdit {
    background-color: #FFFFFF;
    border: 1px solid #D9CFBE;
    border-radius: 5px;
    padding: 3px 6px;
}
QComboBox QAbstractItemView, QListView {
    selection-background-color: #A8D5BA;
    selection-color: #3B3B3B;
}
QTreeView, QTableView {
    background-color: #FFFFFF;
    alternate-background-color: #F7F2E8;
    border: 1px solid #D9CFBE;
    border-radius: 5px;
}
QHeaderView::section {
    background-color: #F0E9DA;
    border: none;
    padding: 4px 8px;
}
QMenuBar { background-color: #F3ECDD; }
QMenuBar::item:selected { background-color: #E4DCC8; border-radius: 4px; }
QMenu { background-color: #FFFFFF; border: 1px solid #D9CFBE; }
QMenu::item:selected { background-color: #A8D5BA; color: #3B3B3B; }
QStatusBar { background-color: #F3ECDD; }
QGroupBox {
    border: 1px solid #E0D7C5;
    border-radius: 6px;
    margin-top: 10px;
    padding-top: 6px;
}
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; }
"""
