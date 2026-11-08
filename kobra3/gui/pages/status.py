"""«وضعیت»: current job, temperatures, pause/resume/cancel."""
from __future__ import annotations

from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QProgressBar, QVBoxLayout, QWidget

from .. import strings as S
from ..widgets import ask, button, card, label
from .live import LivePanel

ACTIVE = {"printing", "auto_leveling", "preheating", "heating", "busy", "resuming", "busy_feed"}
PAUSED = {"paused", "pausing"}


class StatusPage(QWidget):
    def __init__(self, worker):
        super().__init__()
        self.worker = worker
        self.filename = ""
        root = QVBoxLayout(self)
        root.setSpacing(14)

        self.state = label(S.state_text(None), "big")
        root.addWidget(self.state)

        temps = QHBoxLayout()
        self.nozzle = label("—", "title")
        self.bed = label("—", "title")
        for title, value in ((S.NOZZLE, self.nozzle), (S.BED, self.bed)):
            c = card()
            lay = QVBoxLayout(c)
            lay.addWidget(label(title, "muted"))
            lay.addWidget(value)
            temps.addWidget(c)
        root.addLayout(temps)

        job = card()
        g = QGridLayout(job)
        self.job_file = label(S.NO_JOB, "title", wrap=True)
        self.job_file.setProperty("latin", True)  # file names keep their Latin digits (0.2_12m33s)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.layer = label("", "muted")
        self.remaining = label("", "muted")
        self.elapsed = label("", "muted")
        g.addWidget(self.job_file, 0, 0, 1, 3)
        g.addWidget(self.progress, 1, 0, 1, 3)
        g.addWidget(self.layer, 2, 0)
        g.addWidget(self.remaining, 2, 1)
        g.addWidget(self.elapsed, 2, 2)
        root.addWidget(job)

        row = QHBoxLayout()
        self.btn_pause = button(S.PAUSE, tooltip=S.UNTESTED_HINT)
        self.btn_resume = button(S.RESUME, "primary", tooltip=S.UNTESTED_HINT)
        self.btn_cancel = button(S.CANCEL, "danger", tooltip=S.UNTESTED_HINT)
        self.btn_pause.clicked.connect(lambda: worker.command.emit("pause", None))
        self.btn_resume.clicked.connect(lambda: worker.command.emit("resume", None))
        self.btn_cancel.clicked.connect(self._cancel)
        for b in (self.btn_pause, self.btn_resume, self.btn_cancel):
            row.addWidget(b)
        row.addStretch()
        root.addLayout(row)
        self.live = LivePanel()
        root.addWidget(self.live, 1)
        root.addStretch()
        self.firmware = label("", "muted")
        root.addWidget(self.firmware)
        self.set_info({})

    def _cancel(self):
        if ask(self, S.CONFIRM_CANCEL.format(name=self.filename or "—")):
            self.worker.command.emit("stop", None)

    def set_info(self, info: dict):
        t = info.get("temp") or {}

        def fmt(cur, target):
            if cur is None:
                return "—"
            return S.TEMP_FMT.format(cur=cur, target=target) if target else S.TEMP_IDLE_FMT.format(cur=cur)

        self.nozzle.setText(fmt(t.get("curr_nozzle_temp"), t.get("target_nozzle_temp")))
        self.bed.setText(fmt(t.get("curr_hotbed_temp"), t.get("target_hotbed_temp")))
        proj = info.get("project") or {}
        state = proj.get("state") or info.get("state")
        self.state.setText(S.state_text(state) if info else S.state_text(None))
        if info.get("version"):
            self.firmware.setText(S.FIRMWARE.format(v=info["version"]))
        if proj:
            self.filename = proj.get("filename", "")
            self.job_file.setText(f"{S.FILE}: {self.filename}")
            self.progress.setValue(int(proj.get("progress") or 0))
            self.progress.show()
            self.layer.setText(S.LAYER_FMT.format(cur=proj.get("curr_layer", 0), total=proj.get("total_layers", 0)))
            self.remaining.setText(S.REMAINING_FMT.format(t=S.duration(proj.get("remain_time"))))
            self.elapsed.setText(S.ELAPSED_FMT.format(t=S.duration(proj.get("print_time"))))
        else:
            self.filename = ""
            self.job_file.setText(S.NO_JOB)
            self.progress.hide()
            for w in (self.layer, self.remaining, self.elapsed):
                w.setText("")
        paused = state in PAUSED or proj.get("pause") == 1
        self.btn_pause.setEnabled(bool(proj) and not paused)
        self.btn_resume.setEnabled(bool(proj) and paused)
        self.btn_cancel.setEnabled(bool(proj))
        self.live.set_info(info)
