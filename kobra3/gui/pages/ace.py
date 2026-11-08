"""«ACE Pro»: the four slots and the dryer."""
from __future__ import annotations

from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QVBoxLayout, QWidget

from .. import strings as S
from ..widgets import Swatch, button, card, label

LOADED = 5


class AcePage(QWidget):
    def __init__(self, worker):
        super().__init__()
        root = QVBoxLayout(self)
        root.setSpacing(14)
        grid = QGridLayout()
        self.slots = []
        for i in range(4):
            c = card()
            lay = QVBoxLayout(c)
            head = QHBoxLayout()
            sw = Swatch(34)
            title = label(S.SLOT.format(n=i + 1), "title")
            head.addWidget(sw)
            head.addWidget(title)
            head.addStretch()
            lay.addLayout(head)
            material = label("—", "big")
            state = label("", "muted")
            lay.addWidget(material)
            lay.addWidget(state)
            grid.addWidget(c, i // 2, i % 2)
            self.slots.append((sw, material, state))
        root.addLayout(grid)

        self.dryer = label("", "title")
        self.climate = label("", "muted")
        root.addWidget(self.dryer)
        root.addWidget(self.climate)
        row = QHBoxLayout()
        refresh = button(S.REFRESH)
        refresh.clicked.connect(lambda: worker.command.emit("refresh_ace", None))
        row.addWidget(refresh)
        row.addStretch()
        root.addLayout(row)
        root.addStretch()

    def set_ace(self, box: dict):
        if not box:
            self.dryer.setText(S.ACE_NOT_FOUND)
            return
        slots = {s["index"]: s for s in box.get("slots", [])}
        loaded_slot = box.get("loaded_slot", -1)
        for i, (sw, material, state) in enumerate(self.slots):
            s = slots.get(i, {})
            if s.get("status") == LOADED:
                sw.set_rgb(s.get("color"))
                material.setText(s.get("type") or "?")
                state.setText(S.SLOT_IN_NOZZLE if i == loaded_slot else S.SLOT_LOADED)
            else:
                sw.set_rgb(None)
                material.setText("—")
                state.setText(S.SLOT_EMPTY)
        d = box.get("drying_status") or {}
        if d.get("status") == 1:
            self.dryer.setText(S.DRYER_ON.format(temp=d.get("target_temp"), left=S.duration(d.get("remain_time"))))
        else:
            self.dryer.setText(S.DRYER_OFF)
        self.climate.setText(S.ACE_CLIMATE.format(temp=box.get("temp", "—"), hum=box.get("humidity", "—")))
