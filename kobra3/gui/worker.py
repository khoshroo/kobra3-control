"""Background thread that owns the printer connection.

All network work happens here so the window never freezes. The GUI talks to it only through
signals: it calls ``worker.command.emit(name, arg)`` and listens to the ``sig_*`` signals.

Commands (name -> arg):
  discover        None              scan the network; emits sig_printers(list)
  use_printer     Printer           remember and connect to this printer
  set_ip          str               connect to a typed address
  refresh_ace     None
  list_files      bool (usb)
  delete_file     (name, usb)
  pause/resume/stop  None
  light           bool
  send_file       (filename, bytes, mapping|None)
  print_stored    (filename, size, mapping)
"""
from __future__ import annotations

import traceback

from PySide6.QtCore import QObject, QTimer, Signal, Slot

from .. import config
from ..discovery import Printer, discover, find_printer, probe
from ..lan import KobraLan, LanError
from ..printing import print_stored_file, send_and_print

POLL_MS = 3000
ACE_EVERY = 5       # ACE refresh every N polls
RETRY_MS = 10000


class PrinterWorker(QObject):
    command = Signal(str, object)

    sig_searching = Signal()
    sig_connected = Signal(object)          # Printer
    sig_disconnected = Signal(str)          # reason
    sig_printers = Signal(list)             # discovery results
    sig_info = Signal(dict)
    sig_ace = Signal(dict)
    sig_files = Signal(list, bool)
    sig_result = Signal(str, bool, str)     # action, ok, message (raw, translate in GUI)
    sig_progress = Signal(str)              # step key during send

    def __init__(self):
        super().__init__()
        self.cfg = config.load()
        self.lan: KobraLan | None = None
        self.printer: Printer | None = None
        self._ticks = 0
        self.command.connect(self._on_command)

    # -------------------------------------------------------------- lifecycle
    @Slot()
    def start(self):
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._poll)
        self.retry = QTimer(self)
        self.retry.setSingleShot(True)
        self.retry.timeout.connect(self._connect)
        self._connect()

    def _drop(self, reason: str):
        if self.lan:
            try:
                self.lan.close()
            except Exception:
                pass
        self.lan = None
        self.timer.stop()
        self.sig_disconnected.emit(reason)
        self.retry.start(RETRY_MS)

    def _connect(self, printer: Printer | None = None):
        self.sig_searching.emit()
        try:
            p = printer or find_printer(self.cfg.get("printer_ip"), self.cfg.get("printer_serial"))
            if not p:
                raise LanError("printer not found on the network")
            lan = KobraLan(p.ip)
            lan.connect()
        except Exception as e:  # network errors of any kind -> retry later
            return self._drop(str(e))
        if self.lan:
            self.lan.close()
        self.lan, self.printer = lan, p
        self.cfg = config.remember_printer(self.cfg, p)
        self.sig_connected.emit(p)
        self._ticks = 0
        self._poll()
        self.timer.start(POLL_MS)

    def _poll(self):
        if not self.lan:
            return
        try:
            self.sig_info.emit(self.lan.printer_info())
            if self._ticks % ACE_EVERY == 0:
                self.sig_ace.emit(self.lan.ace())
            self._ticks += 1
        except Exception as e:
            self._drop(str(e))

    # -------------------------------------------------------------- commands
    @Slot(str, object)
    def _on_command(self, name: str, arg):
        try:
            if name == "discover":
                self.sig_searching.emit()
                found = discover()
                self.sig_printers.emit(found)
                if len(found) == 1:
                    self._connect(found[0])
                return
            if name == "shutdown":
                return self.shutdown()
            if name == "use_printer":
                return self._connect(arg)
            if name == "set_ip":
                p = probe(arg)
                if not p:
                    raise LanError("printer not found on the network")
                return self._connect(p)
            if name == "send_file":
                filename, data, mapping = arg
                used = send_and_print(filename, data, mapping, self.cfg, progress=self.sig_progress.emit)
                return self.sig_result.emit(name, True, str(used))
            if name == "print_stored":
                print_stored_file(*arg, cfg=self.cfg)
                return self.sig_result.emit(name, True, "")
            if not self.lan:
                raise LanError("printer not found on the network")
            if name == "refresh_ace":
                self.sig_ace.emit(self.lan.ace())
            elif name == "list_files":
                self.sig_files.emit(self.lan.list_files(usb=bool(arg)), bool(arg))
            elif name == "delete_file":
                fname, usb = arg
                self.lan.delete_files([fname], usb=usb)
                self.sig_files.emit(self.lan.list_files(usb=usb), usb)
                self.sig_result.emit(name, True, fname)
            elif name in ("pause", "resume", "stop"):
                getattr(self.lan, name)()
                self.sig_result.emit(name, True, "")
            elif name == "light":
                self.lan.set_light(bool(arg))
                self.sig_result.emit(name, True, "")
        except Exception as e:
            traceback.print_exc()
            self.sig_result.emit(name, False, str(e))

    @Slot()
    def shutdown(self):
        for t in (getattr(self, "timer", None), getattr(self, "retry", None)):
            if t:
                t.stop()
        if self.lan:
            self.lan.close()
            self.lan = None
