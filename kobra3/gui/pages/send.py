"""«ارسال فایل»: pick a sliced file on this computer, check the slot mapping, send and print."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QCheckBox, QFileDialog, QHBoxLayout, QVBoxLayout, QWidget

from .. import strings as S
from ...gcode import ace_mapping, used_filaments
from ..widgets import button, card, error, label, ltr
from .mapping import MappingRow


class SendPage(QWidget):
    def __init__(self, worker, get_slots, get_cfg):
        super().__init__()
        self.worker = worker
        self.get_slots = get_slots
        self.get_cfg = get_cfg
        self.path: Path | None = None
        self.data = b""
        self.filaments = []
        self.rows: list[MappingRow] = []
        root = QVBoxLayout(self)
        root.setSpacing(12)

        top = QHBoxLayout()
        choose = button(S.CHOOSE_FILE)
        choose.clicked.connect(self._choose)
        top.addWidget(choose)
        self.name = label(S.NO_FILE_CHOSEN, "title", wrap=True)
        self.name.setProperty("latin", True)
        top.addWidget(self.name, 1)
        root.addLayout(top)

        self.box = card()
        self.box_lay = QVBoxLayout(self.box)
        self.box_lay.addWidget(label(S.FILAMENTS_IN_FILE, "muted"))
        self.rows_lay = QVBoxLayout()
        self.box_lay.addLayout(self.rows_lay)
        self.box.hide()
        root.addWidget(self.box)

        self.auto_level = QCheckBox(S.AUTO_LEVEL)
        self.auto_level.setChecked(get_cfg().get("auto_leveling", True))
        root.addWidget(self.auto_level)
        root.addWidget(label(S.SEND_HINT, "muted", wrap=True))
        row = QHBoxLayout()
        self.send = button(S.SEND_AND_PRINT, "primary")
        self.send.setEnabled(False)
        self.send.clicked.connect(self._send)
        row.addWidget(self.send)
        self.step = label("", "muted")
        row.addWidget(self.step)
        row.addStretch()
        root.addLayout(row)
        root.addStretch()

    def _choose(self):
        fn, _ = QFileDialog.getOpenFileName(self, S.CHOOSE_FILE, str(Path.home()), S.FILE_FILTER)
        if not fn:
            return
        try:
            self.path = Path(fn)
            self.data = self.path.read_bytes()
            self.filaments = used_filaments(self.data)
        except (OSError, ValueError) as e:
            return error(self, str(e))
        self.name.setText(ltr(self.path.name))
        self._rebuild()
        self.send.setEnabled(True)

    def _rebuild(self):
        for r in self.rows:
            r.setParent(None)
        slots = self.get_slots()
        auto = {m["paint_index"]: m["ams_index"] for m in ace_mapping(self.filaments, slots)}
        self.rows = []
        for idx, rgb, mtype in self.filaments:
            r = MappingRow(f"{S.MAP_ROW.format(n=idx + 1)} — {mtype}", rgb, slots, auto.get(idx, idx))
            self.rows_lay.addWidget(r)
            self.rows.append(r)
        self.box.show()

    def refresh_slots(self):
        if self.filaments:
            self._rebuild()

    def _send(self):
        if not self.path:
            return
        slots = {s["index"]: s for s in self.get_slots()}
        mapping = []
        for (idx, rgb, mtype), r in zip(self.filaments, self.rows):
            s = slots.get(r.slot, {})
            mapping.append({"paint_index": idx, "ams_index": r.slot, "paint_color": list(rgb) + [255],
                            "ams_color": list(s.get("color", rgb)), "material_type": mtype})
        cfg = self.get_cfg()
        cfg["auto_leveling"] = self.auto_level.isChecked()
        self.send.setEnabled(False)
        self.step.setText(S.SENDING)
        self.worker.command.emit("send_file", (self.path.name, self.data, mapping))

    def on_progress(self, step: str):
        self.step.setText(S.SEND_STEPS.get(step, step))

    def on_done(self, ok: bool):
        self.send.setEnabled(self.path is not None)
        self.step.setText(S.SENT_OK if ok else "")
