"""«تنظیمات»: printer address, auto leveling, and the OrcaSlicer bridge service."""
from __future__ import annotations

import json
import subprocess
import time
import urllib.request

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QLineEdit, QVBoxLayout, QWidget

from ... import config
from .. import strings as S
from ..widgets import button, card, info, label

SERVICE = "kobra3-bridge.service"


class SettingsPage(QWidget):
    def __init__(self, worker, get_cfg):
        super().__init__()
        self.worker = worker
        self.get_cfg = get_cfg
        root = QVBoxLayout(self)
        root.setSpacing(12)

        ip_row = QHBoxLayout()
        ip_row.addWidget(label(S.PRINTER_IP))
        self.ip = QLineEdit(get_cfg().get("printer_ip", ""))
        self.ip.setLayoutDirection(Qt.LeftToRight)  # addresses read left to right
        self.ip.setProperty("latin", True)
        self.ip.setPlaceholderText("192.168.1.50")
        ip_row.addWidget(self.ip)
        save = button(S.SAVE, "primary")
        save.clicked.connect(self._save_ip)
        ip_row.addWidget(save)
        root.addLayout(ip_row)
        root.addWidget(label(S.IP_HINT, "muted"))

        self.auto_level = QCheckBox(S.AUTO_LEVEL)
        self.auto_level.setChecked(get_cfg().get("auto_leveling", True))
        self.auto_level.toggled.connect(self._save_level)
        root.addWidget(self.auto_level)

        c = card()
        lay = QVBoxLayout(c)
        lay.addWidget(label(S.BRIDGE, "title"))
        self.bridge_state = label("", "muted")
        lay.addWidget(self.bridge_state)
        lay.addWidget(label(S.BRIDGE_HINT, "muted", wrap=True))
        restart = button(S.BRIDGE_RESTART)
        restart.clicked.connect(self._restart)
        r = QHBoxLayout()
        r.addWidget(restart)
        r.addStretch()
        lay.addLayout(r)
        lay.addWidget(label(S.RECENT_JOBS))
        self.recent = label("", "muted", wrap=True)
        lay.addWidget(self.recent)
        root.addWidget(c)
        root.addStretch()
        self.refresh()

    def _save_ip(self):
        ip = self.ip.text().strip()
        if ip:
            self.worker.command.emit("set_ip", ip)

    def _save_level(self, on: bool):
        cfg = self.get_cfg()
        cfg["auto_leveling"] = on
        config.save(cfg)

    def _restart(self):
        subprocess.run(["systemctl", "--user", "restart", SERVICE], capture_output=True)
        time.sleep(1)
        self.refresh()
        info(self, S.DONE)

    def refresh(self):
        port = self.get_cfg().get("bridge_port", 7126)
        active = subprocess.run(["systemctl", "--user", "is-active", SERVICE],
                                capture_output=True, text=True).stdout.strip() == "active"
        self.bridge_state.setText(S.BRIDGE_ON.format(port=port) if active else S.BRIDGE_OFF)
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/kobra3/status", timeout=2) as r:
                recent = json.load(r).get("recent", [])
        except (OSError, ValueError):
            recent = []
        lines = [f"{time.strftime('%H:%M', time.localtime(j['time']))}  {'✓' if j['ok'] else '✗'}  "
                 f"{j['file']}  {j['detail']}" for j in reversed(recent[-8:])]
        self.recent.setText("\n".join(lines) or S.NO_RECENT)

    def set_ip(self, ip: str):
        self.ip.setText(ip)
