"""Dialog and row widget for choosing which ACE slot feeds each colour of a file."""
from __future__ import annotations

from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QHBoxLayout, QSpinBox,
                               QVBoxLayout, QWidget)

from .. import strings as S
from ...gcode import manual_mapping
from ..widgets import Swatch, label, ltr


def slot_combo(slots: list[dict], selected: int) -> QComboBox:
    cb = QComboBox()
    for i in range(4):
        s = next((x for x in slots if x.get("index") == i), {})
        text = S.SLOT.format(n=i + 1) + (f" — {s.get('type')}" if s.get("status") == 5 else f" — {S.SLOT_EMPTY}")
        cb.addItem(text, i)
    cb.setCurrentIndex(max(0, min(3, selected)))
    return cb


class MappingRow(QWidget):
    def __init__(self, title: str, rgb, slots: list[dict], selected: int):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.swatch = Swatch(24)
        self.swatch.set_rgb(rgb)
        lay.addWidget(self.swatch)
        lay.addWidget(label(title))
        lay.addStretch()
        self.combo = slot_combo(slots, selected)
        lay.addWidget(self.combo)

    @property
    def slot(self) -> int:
        return self.combo.currentData()


class MappingDialog(QDialog):
    """For files already on the printer, where we don't know the colours: the user picks them."""

    def __init__(self, parent, filename: str, slots: list[dict], auto_level: bool):
        super().__init__(parent)
        self.setWindowTitle(S.MAP_TITLE)
        self.slots = slots
        root = QVBoxLayout(self)
        root.addWidget(label(ltr(filename), "title", wrap=True))
        root.addWidget(label(S.MAP_HINT, "muted", wrap=True))
        count_row = QHBoxLayout()
        count_row.addWidget(label(S.MAP_COLORS))
        self.count = QSpinBox()
        self.count.setRange(1, 4)
        count_row.addWidget(self.count)
        count_row.addStretch()
        root.addLayout(count_row)
        self.rows_box = QVBoxLayout()
        root.addLayout(self.rows_box)
        self.auto_level = QCheckBox(S.AUTO_LEVEL)
        self.auto_level.setChecked(auto_level)
        root.addWidget(self.auto_level)
        bb = QDialogButtonBox()
        bb.addButton(S.START_PRINT, QDialogButtonBox.AcceptRole)
        bb.addButton(S.CANCEL_BTN, QDialogButtonBox.RejectRole)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        root.addWidget(bb)
        self.rows: list[MappingRow] = []
        self.count.valueChanged.connect(self._rebuild)
        self._rebuild(1)

    def _rebuild(self, n: int):
        for r in self.rows:
            r.setParent(None)
        self.rows = []
        for i in range(n):
            s = next((x for x in self.slots if x.get("index") == i), {})
            r = MappingRow(S.MAP_ROW.format(n=i + 1), s.get("color"), self.slots, i)
            self.rows_box.addWidget(r)
            self.rows.append(r)

    def mapping(self) -> list[dict]:
        return manual_mapping([(i, r.slot) for i, r in enumerate(self.rows)], self.slots)
