"""«پروفایل‌های Orca»: install the app's presets into OrcaSlicer and pull edits back."""
from __future__ import annotations

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from ... import config, orca
from .. import strings as S
from ..widgets import button, card, error, info, label, ltr


class ProfilesPage(QWidget):
    def __init__(self):
        super().__init__()
        root = QVBoxLayout(self)
        root.setSpacing(12)
        root.addWidget(label(S.PROFILES_INTRO, wrap=True))
        self.project = label("", "muted")
        root.addWidget(self.project)
        self.orca_box = card()
        self.orca_lay = QVBoxLayout(self.orca_box)
        root.addWidget(self.orca_box)

        row = QHBoxLayout()
        b_install = button(S.INSTALL_PROFILES, "primary")
        b_install.clicked.connect(self._install)
        b_export = button(S.EXPORT_PROFILES, tooltip=S.EXPORT_HINT)
        b_export.clicked.connect(self._export)
        row.addWidget(b_install)
        row.addWidget(b_export)
        row.addStretch()
        root.addLayout(row)
        root.addWidget(label(S.EXPORT_HINT, "muted", wrap=True))

        row2 = QHBoxLayout()
        b_open = button(S.OPEN_PROFILES)
        b_open.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(orca.PROFILES_DIR))))
        b_bk = button(S.OPEN_BACKUPS)
        b_bk.clicked.connect(self._open_backups)
        row2.addWidget(b_open)
        row2.addWidget(b_bk)
        row2.addStretch()
        root.addLayout(row2)
        root.addStretch()
        self.refresh()

    def refresh(self):
        counts = {k: len(v) for k, v in orca.project_presets().items()}
        self.project.setText(S.PROJECT_COUNTS.format(**counts))
        while self.orca_lay.count():
            w = self.orca_lay.takeAt(0).widget()
            if w:
                w.setParent(None)
        installs = orca.find_installs()
        if not installs:
            self.orca_lay.addWidget(label(S.ORCA_NONE, wrap=True))
        for inst in installs:
            self.orca_lay.addWidget(label(S.ORCA_FOUND.format(label=inst.label), "title"))
            self.orca_lay.addWidget(label(S.ORCA_COUNTS.format(**inst.count()), "muted"))
            self.orca_lay.addWidget(label(ltr(str(inst.root)), "muted"))
            old = orca.stale(inst, config.load()["bridge_port"])
            self.orca_lay.addWidget(label(S.ORCA_STALE.format(n=len(old)) if old else S.ORCA_CURRENT, wrap=True))

    def _install(self):
        installs = orca.find_installs()
        if not installs:
            return error(self, S.ORCA_NONE)
        msgs = []
        for inst in installs:
            try:
                n, bk = orca.install(inst, config.load()["bridge_port"])
            except OSError as e:
                return error(self, str(e))
            msgs.append(S.INSTALLED_OK.format(n=n, bk=bk.name))
        if orca.orca_running():
            msgs.append(S.ORCA_RUNNING)
        self.refresh()
        info(self, "\n".join(msgs))

    def _export(self):
        installs = orca.find_installs()
        if not installs:
            return error(self, S.ORCA_NONE)
        total = sum(len(orca.export(inst)) for inst in installs)
        self.refresh()
        info(self, S.EXPORTED_OK.format(n=total))

    def _open_backups(self):
        d = config.DATA_DIR / "backups"
        d.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(d)))
