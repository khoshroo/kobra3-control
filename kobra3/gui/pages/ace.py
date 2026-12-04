"""«ACE Pro»: the four slots, the dryer, and sending the loaded filaments to OrcaSlicer."""
from __future__ import annotations

from PySide6.QtCore import QLocale
from PySide6.QtWidgets import QComboBox, QDoubleSpinBox, QGridLayout, QHBoxLayout, QVBoxLayout, QWidget

from ... import config, orca, orca_sync, pressure
from .. import strings as S
from ..widgets import Swatch, button, card, info, label, warn

LOADED = orca_sync.LOADED


class AcePage(QWidget):
    def __init__(self, worker):
        super().__init__()
        self.box: dict = {}
        self.pa: list = []  # per slot: (row widget, spin box, hint label)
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
            lay.addWidget(self._pa_row(i))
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

    def _pa_row(self, slot: int) -> QWidget:
        """Pressure advance input under the preset: value, reset button, where the default comes from."""
        w = QWidget()
        col = QVBoxLayout(w)
        col.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        spin = QDoubleSpinBox()
        spin.setRange(pressure.MIN, pressure.MAX)
        spin.setDecimals(3)
        spin.setSingleStep(0.002)
        spin.setLocale(QLocale.c())  # "0.040", as Orca and the firmware write it
        spin.setProperty("latin", True)
        spin.setKeyboardTracking(False)  # one change per Enter / arrow, not per typed digit
        spin.setMinimumWidth(100)
        spin.setButtonSymbols(QDoubleSpinBox.NoButtons)  # the style draws them as slivers; arrow keys / wheel work
        spin.setToolTip(S.PA_TIP)
        spin.valueChanged.connect(lambda v, s=slot: self._pa_changed(s, v))
        reset = button(S.PA_RESET)
        reset.clicked.connect(lambda _c=False, s=slot: self._pa_changed(s, None))
        row.addWidget(label(S.PA_LABEL))
        row.addWidget(spin)
        row.addWidget(reset)
        row.addStretch()
        hint = label("", "muted", wrap=True)
        col.addLayout(row)
        col.addWidget(hint)
        w.hide()
        self.pa.append((w, spin, hint))
        return w

    def _slot_preset(self, slot: int) -> str | None:
        return self.slots[slot][3].currentText() or None

    def _show_pa(self, slot: int, cfg: dict):
        w, spin, hint = self.pa[slot]
        preset = self._slot_preset(slot)
        default = pressure.default_value(preset)
        mine = pressure.user_value(cfg, slot, preset)
        if not spin.hasFocus():
            spin.blockSignals(True)
            spin.setValue(default if mine is None else mine)
            spin.blockSignals(False)
        v = f"{default:g}"
        if mine is not None:
            hint.setText(S.PA_HINT_USER.format(v=v))
        elif pressure.preset_value(preset) is not None:
            hint.setText(S.PA_HINT_CAL.format(v=v))
        else:
            hint.setText(S.PA_HINT_STOCK.format(v=v))
        w.show()

    def _pa_changed(self, slot: int, value: float | None):
        cfg = config.load()
        pressure.set_user_value(cfg, slot, self._slot_preset(slot), value)
        config.save(cfg)
        if value is None:
            self.pa[slot][1].clearFocus()
        self._show_pa(slot, cfg)

    def set_ace(self, box: dict):
        self.box = box or {}
        if not box:
            self.dryer.setText(S.ACE_NOT_FOUND)
            return
        slots = {s["index"]: s for s in box.get("slots", [])}
        loaded_slot = box.get("loaded_slot", -1)
        cfg = config.load()
        choices = cfg.get("ace_presets") or {}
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
                self._show_pa(i, cfg)
            else:
                sw.set_rgb(None)
                material.setText("—")
                state.setText(S.SLOT_EMPTY)
                combo.hide()
                self.pa[i][0].hide()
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
        self._show_pa(slot, cfg)  # a typed value belongs to the old preset; show the new one's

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
