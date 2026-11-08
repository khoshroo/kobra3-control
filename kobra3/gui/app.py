"""Application setup: Persian right-to-left layout, Vazirmatn font, dark theme."""
from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QLocale, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from . import strings as S
from .main_window import MainWindow
from .theme import STYLE, load_fonts

ICON = Path(__file__).resolve().parents[2] / "assets" / "kobra3-control.svg"


def run() -> int:
    QApplication.setDesktopFileName("kobra3-control")  # matches the installed .desktop file (Wayland icon)
    app = QApplication(sys.argv)
    app.setApplicationName(S.APP_NAME)
    QLocale.setDefault(QLocale(QLocale.Persian, QLocale.Iran))
    app.setLayoutDirection(Qt.RightToLeft)
    app.setFont(load_fonts())
    app.setStyleSheet(STYLE)
    icon = QIcon(str(ICON)) if ICON.exists() else None
    if icon:
        app.setWindowIcon(icon)
    win = MainWindow(icon)
    win.show()
    return app.exec()
