"""Main window: header (printer + connection state + light) and the tab pages."""
from __future__ import annotations

from PySide6.QtCore import QThread, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QHBoxLayout, QInputDialog, QMainWindow, QStatusBar, QTabWidget, QVBoxLayout,
                               QWidget)

from .. import config
from . import strings as S
from .pages.ace import AcePage
from .pages.files import FilesPage
from .pages.gcode import GcodePage
from .pages.profiles import ProfilesPage
from .pages.send import SendPage
from .pages.settings import SettingsPage
from .pages.status import StatusPage
from .theme import BAD, OK, WARN
from .widgets import button, error, info, label, ltr
from .worker import PrinterWorker

DONE_MESSAGES = {"print_stored": S.SENT_OK, "delete_file": S.DONE}


class MainWindow(QMainWindow):
    def __init__(self, icon: QIcon | None = None):
        super().__init__()
        self.setWindowTitle(S.APP_NAME)
        if icon:
            self.setWindowIcon(icon)
        self.resize(960, 780)
        self.cfg = config.load()
        self.slots: list[dict] = []
        self.light_on = False

        # worker thread
        self.thread = QThread(self)
        self.worker = PrinterWorker()
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.start)
        self.thread.finished.connect(self.worker.deleteLater)

        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(16, 14, 16, 8)

        head = QHBoxLayout()
        self.dot = label("●")
        self.title = label(S.SEARCHING, "title")
        self.sub = label("", "muted")
        head.addWidget(self.dot)
        head.addWidget(self.title)
        head.addWidget(self.sub)
        head.addStretch()
        self.btn_light = button(S.LIGHT_ON, tooltip=S.UNTESTED_HINT)
        self.btn_light.clicked.connect(self._toggle_light)
        self.btn_find = button(S.FIND_PRINTER)
        self.btn_find.clicked.connect(lambda: self.worker.command.emit("discover", None))
        head.addWidget(self.btn_light)
        head.addWidget(self.btn_find)
        root.addLayout(head)

        self.tabs = QTabWidget()
        get_cfg = lambda: self.cfg  # noqa: E731
        get_slots = lambda: self.slots  # noqa: E731
        self.p_status = StatusPage(self.worker)
        self.p_ace = AcePage(self.worker)
        self.p_files = FilesPage(self.worker, get_slots, get_cfg)
        self.p_send = SendPage(self.worker, get_slots, get_cfg)
        self.p_profiles = ProfilesPage()
        self.p_settings = SettingsPage(self.worker, get_cfg)
        self.p_gcode = GcodePage()
        for page, title in ((self.p_status, S.TAB_STATUS), (self.p_ace, S.TAB_ACE), (self.p_files, S.TAB_FILES),
                            (self.p_send, S.TAB_SEND), (self.p_profiles, S.TAB_PROFILES),
                            (self.p_gcode, S.TAB_GCODE), (self.p_settings, S.TAB_SETTINGS)):
            self.tabs.addTab(page, title)
        self.tabs.currentChanged.connect(self._tab_changed)
        root.addWidget(self.tabs)
        self.setCentralWidget(central)
        self.setStatusBar(QStatusBar())

        w = self.worker
        w.sig_searching.connect(self._searching)
        w.sig_connected.connect(self._connected)
        w.sig_disconnected.connect(self._disconnected)
        w.sig_printers.connect(self._printers)
        w.sig_info.connect(self.p_status.set_info)
        w.sig_ace.connect(self._ace)
        w.sig_files.connect(self.p_files.set_files)
        w.sig_result.connect(self._result)
        w.sig_progress.connect(self.p_send.on_progress)
        self._set_dot(WARN)
        self.thread.start()

        self.settings_timer = QTimer(self)
        self.settings_timer.timeout.connect(self._refresh_settings)
        self.settings_timer.start(10000)

    # ------------------------------------------------------------ header state
    def _set_dot(self, color: str):
        self.dot.setStyleSheet(f"color: {color}; font-size: 18px;")

    def _searching(self):
        self._set_dot(WARN)
        if not self.worker.printer:
            self.title.setText(S.SEARCHING)

    def _connected(self, p):
        self.cfg = config.load()
        self._set_dot(OK)
        self.title.setText(p.name)
        self.sub.setText(S.CONNECTED_AT.format(ip=ltr(p.ip)))
        self.p_settings.set_ip(p.ip)
        self.statusBar().clearMessage()
        if self.tabs.currentWidget() is self.p_files:
            self.p_files.refresh()

    def _disconnected(self, reason: str):
        self._set_dot(BAD)
        self.title.setText(S.NOT_FOUND if "not found" in reason else S.RECONNECTING)
        self.sub.setText("")
        self.statusBar().showMessage(S.error_text(reason))
        self.p_status.set_info({})

    def _printers(self, found: list):
        if not found:
            self._disconnected("printer not found on the network")
        elif len(found) > 1:
            names = [f"{p.name} — {p.ip}" for p in found]
            choice, ok = QInputDialog.getItem(self, S.APP_NAME, S.CHOOSE_PRINTER, names, 0, False)
            if ok:
                self.worker.command.emit("use_printer", found[names.index(choice)])

    def _ace(self, box: dict):
        self.slots = box.get("slots", [])
        self.p_ace.set_ace(box)

    # ------------------------------------------------------------ actions
    def _toggle_light(self):
        self.light_on = not self.light_on
        self.btn_light.setText(S.LIGHT_OFF if self.light_on else S.LIGHT_ON)
        self.worker.command.emit("light", self.light_on)

    def _tab_changed(self, _i):
        page = self.tabs.currentWidget()
        if page is self.p_files:
            self.p_files.refresh()
        elif page is self.p_profiles:
            self.p_profiles.refresh()
        elif page is self.p_settings:
            self.p_settings.refresh()
        elif page is self.p_send:
            self.p_send.refresh_slots()

    def _refresh_settings(self):
        if self.tabs.currentWidget() is self.p_settings:
            self.p_settings.refresh()

    def _result(self, action: str, ok: bool, msg: str):
        if action == "send_file":
            self.p_send.on_done(ok)
        if not ok:
            return error(self, msg)
        if action in DONE_MESSAGES:
            info(self, DONE_MESSAGES[action])

    def closeEvent(self, e):
        self.worker.command.emit("shutdown", None)
        self.thread.quit()
        self.thread.wait(3000)
        super().closeEvent(e)
