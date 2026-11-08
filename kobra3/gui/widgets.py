"""Small reusable widgets and helpers."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QFrame, QLabel, QMessageBox, QPushButton, QWidget

from . import strings as S


RLM = "\u200f"  # right-to-left mark


def ltr(text: str) -> str:
    """Wrap Latin text (file names, paths, addresses) so it isn't reordered inside Persian text."""
    return f"\u2066{text}\u2069"


class RtlLabel(QLabel):
    """QLabel that keeps a right-to-left paragraph even if the text starts with Latin words."""

    def setText(self, text: str):
        super().setText(RLM + text if text and not text.startswith(RLM) else text)


def label(text: str = "", role: str | None = None, wrap: bool = False) -> QLabel:
    lb = RtlLabel(text)
    lb.setText(text)
    if role:
        lb.setProperty("role", role)
    lb.setWordWrap(wrap)
    return lb


def button(text: str, role: str | None = None, tooltip: str | None = None) -> QPushButton:
    b = QPushButton(text)
    if role:
        b.setProperty("role", role)
    if tooltip:
        b.setToolTip(tooltip)
    b.setCursor(Qt.PointingHandCursor)
    return b


def card() -> QFrame:
    f = QFrame()
    f.setProperty("role", "card")
    return f


class Swatch(QLabel):
    """A rounded colour chip."""

    def __init__(self, size: int = 28):
        super().__init__()
        self.setFixedSize(size, size)
        self.set_rgb(None)

    def set_rgb(self, rgb):
        if rgb is None:
            css = "background: transparent; border: 2px dashed #555;"
        else:
            c = QColor(*rgb[:3])
            css = f"background: {c.name()}; border: 1px solid #00000066;"
        self.setStyleSheet(css + f"border-radius: {self.width() // 2}px;")


def ask(parent: QWidget, text: str) -> bool:
    box = QMessageBox(QMessageBox.Question, S.APP_NAME, text, parent=parent)
    yes = box.addButton(S.YES, QMessageBox.YesRole)
    box.addButton(S.NO, QMessageBox.NoRole)
    box.exec()
    return box.clickedButton() is yes


def error(parent: QWidget, raw: str) -> None:
    QMessageBox.warning(parent, S.ERROR, S.error_text(raw))


def warn(parent: QWidget, text: str) -> None:
    """A warning that is already written in Persian (error() is for raw English errors)."""
    QMessageBox.warning(parent, S.ERROR, text)


def info(parent: QWidget, text: str) -> None:
    QMessageBox.information(parent, S.DONE, text)
