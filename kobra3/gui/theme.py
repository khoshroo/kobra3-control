"""Fonts (bundled Vazirmatn with Persian digits) and the app stylesheet."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QFont, QFontDatabase

FONTS_DIR = Path(__file__).resolve().parents[2] / "assets" / "fonts"
FONT_FAMILY = "Vazirmatn FD"   # Persian digits for UI text
LATIN_FAMILY = "Vazirmatn"     # Latin digits: file names, IP addresses

ACCENT = "#2f7dd1"
OK = "#2e9d57"
WARN = "#d99a1e"
BAD = "#d64545"

STYLE = f"""
* {{ font-family: "{FONT_FAMILY}"; font-size: 14px; }}
QMainWindow, QDialog {{ background: #1f2125; }}
QWidget {{ color: #e6e6e6; }}
QTabWidget::pane {{ border: 1px solid #33363c; border-radius: 8px; top: -1px; background: #25282d; }}
QTabBar::tab {{ background: #2a2d33; padding: 8px 18px; margin-left: 2px;
               border-top-left-radius: 8px; border-top-right-radius: 8px; color: #b8bcc4; }}
QTabBar::tab:selected {{ background: #25282d; color: #ffffff; font-weight: 600; }}
QPushButton {{ background: #353941; border: 1px solid #454a53; border-radius: 6px; padding: 7px 14px; }}
QPushButton:hover {{ background: #3f444d; }}
QPushButton:disabled {{ color: #777; background: #2c2f35; }}
QPushButton[role="primary"] {{ background: {ACCENT}; border-color: {ACCENT}; color: white; font-weight: 600; }}
QPushButton[role="danger"] {{ background: #5a2a2a; border-color: {BAD}; color: #ffd9d9; }}
QPushButton[role="primary"]:disabled, QPushButton[role="danger"]:disabled {{
    background: #2c2f35; border-color: #3a3e45; color: #777; }}
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {{ background: #2c2f35; border: 1px solid #454a53; border-radius: 6px; padding: 5px 8px; }}
QProgressBar {{ background: #2c2f35; border: none; border-radius: 6px; height: 14px; text-align: center; }}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 6px; }}
QTableWidget {{ background: #25282d; gridline-color: #33363c; border: none; }}
QTextBrowser {{ background: #25282d; color: #e6e6e6; border: 1px solid #33363c; border-radius: 6px; padding: 6px; }}
QTableWidget::item:selected {{ background: #34495e; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 0; }}
QScrollBar::handle {{ background: #4a4f58; border-radius: 5px; min-height: 24px; min-width: 24px; }}
QScrollBar::handle:hover {{ background: #5a606b; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QHeaderView::section {{ background: #2a2d33; border: none; padding: 6px; color: #b8bcc4; }}
QLabel[role="muted"] {{ color: #9aa0a8; }}
QLabel[role="title"] {{ font-size: 18px; font-weight: 700; }}
QLabel[role="big"] {{ font-size: 26px; font-weight: 700; }}
*[latin="true"] {{ font-family: "{LATIN_FAMILY}"; }}
QFrame[role="card"] {{ background: #2a2d33; border: 1px solid #353941; border-radius: 10px; }}
"""


def latin_font() -> QFont:
    """For text that must stay exactly as typed (file names, addresses)."""
    return QFont(LATIN_FAMILY, 11)


def load_fonts() -> QFont:
    for ttf in sorted(FONTS_DIR.glob("*.ttf")):
        QFontDatabase.addApplicationFont(str(ttf))
    return QFont(FONT_FAMILY, 11)
