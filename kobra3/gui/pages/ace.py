"""«ACE Pro»: the four slots, the dryer, and sending the loaded filaments to OrcaSlicer."""
from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QGridLayout, QHBoxLayout, QVBoxLayout, QWidget

from ... import config, orca, orca_sync
from .. import strings as S
from ..widgets import Swatch, button, card, info, label, warn

LOADED = orca_sync.LOADED


class AcePage(QWidget):
    def __init__(self, worker):
        super().__init__()
        self.box: dict = {}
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
            preset = QComboBox()
            preset.setToolTip(S.ACE_PRESET_TIP)
            preset.setProperty("latin", True)  # preset names are Latin
            preset.activated.connect(lambda _i, slot=i: self._preset_chosen(slot))
            preset.hide()
            lay.addWidget(material)
            lay.addWidget(state)
            lay.addWidget(preset)
            grid.addWidget(c, i // 2, i % 2)
            self.slots.append((sw, material, state, preset))
        root.addLayout(grid)

        self.dryer = label("", "title")
        self.climate = label("", "muted")
        root.addWidget(self.dryer)
        root.addWidget(self.climate)
        row = QHBoxLayout()
        self.btn_orca = button(S.TO_ORCA, "primary", tooltip=S.TO_ORCA_HINT)
        self.btn_orca.clicked.connect(self._to_orca)
        refresh = button(S.REFRESH)
        refresh.clicked.connect(lambda: worker.command.emit("refresh_ace", None))
        row.addWidget(self.btn_orca)
        row.addWidget(refresh)
        row.addStretch()
        root.addLayout(row)
        root.addWidget(label(S.TO_ORCA_HINT, "muted", wrap=True))
        root.addStretch()

    def set_ace(self, box: dict):
        self.box = box or {}
        if not box:
            self.dryer.setText(S.ACE_NOT_FOUND)
            return
        slots = {s["index"]: s for s in box.get("slots", [])}
        loaded_slot = box.get("loaded_slot", -1)
        choices = config.load().get("ace_presets") or {}
        presets = orca_sync.filament_presets()
        for i, (sw, material, state, combo) in enumerate(self.slots):
            s = slots.get(i, {})
            if s.get("status") == LOADED:
                sw.set_rgb(s.get("color"))
                material.setText(s.get("type") or "?")
                state.setText(S.SLOT_IN_NOZZLE if i == loaded_slot else S.SLOT_LOADED)
                mat = orca_sync.material_of(s.get("type") or "PLA")
                names = presets.get(mat, [])
                current = orca_sync.default_preset(mat, choices.get(str(i)))
                if [combo.itemText(k) for k in range(combo.count())] != names:
                    combo.clear()
                    combo.addItems(names)
                if current and combo.currentText() != current:
                    combo.setCurrentText(current)
                combo.setVisible(bool(names))
            else:
                sw.set_rgb(None)
                material.setText("—")
                state.setText(S.SLOT_EMPTY)
                combo.hide()
        d = box.get("drying_status") or {}
        if d.get("status") == 1:
            self.dryer.setText(S.DRYER_ON.format(temp=d.get("target_temp"), left=S.duration(d.get("remain_time"))))
        else:
            self.dryer.setText(S.DRYER_OFF)
        self.climate.setText(S.ACE_CLIMATE.format(temp=box.get("temp", "—"), hum=box.get("humidity", "—")))

    def _preset_chosen(self, slot: int):
        cfg = config.load()
        cfg.setdefault("ace_presets", {})[str(slot)] = self.slots[slot][3].currentText()
        config.save(cfg)

    def _to_orca(self):
        try:
            fils = orca_sync.plan(self.box.get("slots", []), config.load().get("ace_presets"))
        except orca_sync.MissingPreset as e:
            return warn(self, S.TO_ORCA_NO_PRESET.format(type=str(e).rsplit(' ', 1)[-1]))
        if not fils:
            return warn(self, S.TO_ORCA_EMPTY)
        installs = orca.find_installs()
        if not installs:
            return warn(self, S.TO_ORCA_NO_ORCA)
        try:
            for inst in installs:
                orca_sync.sync(inst, fils)
        except orca_sync.OrcaRunning:
            return warn(self, S.TO_ORCA_RUNNING)
        except orca_sync.MissingPreset as e:
            return warn(self, S.TO_ORCA_MISSING.format(names=str(e).split(": ", 1)[-1]))
        lines = "\n".join(S.TO_ORCA_LINE.format(n=k + 1, slot=f.slot + 1, preset=f.preset) for k, f in enumerate(fils))
        info(self, S.TO_ORCA_DONE.format(lines=lines))
