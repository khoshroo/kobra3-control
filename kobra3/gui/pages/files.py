"""«فایل‌ها»: files on the printer or its USB stick; print or delete them."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QHBoxLayout, QHeaderView, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from .. import strings as S
from ..theme import latin_font
from ..widgets import ask, button, error, label, ltr
from .mapping import MappingDialog


class FilesPage(QWidget):
    def __init__(self, worker, get_slots, get_cfg):
        super().__init__()
        self.worker = worker
        self.get_slots = get_slots
        self.get_cfg = get_cfg
        self.records: list[dict] = []
        root = QVBoxLayout(self)

        top = QHBoxLayout()
        self.source = QComboBox()
        self.source.addItem(S.SOURCE_LOCAL, False)
        self.source.addItem(S.SOURCE_USB, True)
        self.source.currentIndexChanged.connect(self.refresh)
        top.addWidget(self.source)
        refresh = button(S.REFRESH)
        refresh.clicked.connect(self.refresh)
        top.addWidget(refresh)
        top.addStretch()
        root.addLayout(top)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels([S.COL_NAME, S.COL_SIZE, S.COL_DATE])
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.Stretch)
        hh.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.verticalHeader().hide()
        root.addWidget(self.table)
        self.empty = label(S.NO_FILES, "muted")
        root.addWidget(self.empty)

        row = QHBoxLayout()
        b_print = button(S.PRINT_THIS, "primary")
        b_print.clicked.connect(self._print)
        b_del = button(S.DELETE, "danger")
        b_del.clicked.connect(self._delete)
        row.addWidget(b_print)
        row.addWidget(b_del)
        row.addStretch()
        root.addLayout(row)

    @property
    def usb(self) -> bool:
        return bool(self.source.currentData())

    def refresh(self):
        self.worker.command.emit("list_files", self.usb)

    def set_files(self, records: list[dict], usb: bool):
        if usb != self.usb:
            return
        self.records = sorted((r for r in records if not r.get("is_dir")),
                              key=lambda r: r.get("timestamp", 0), reverse=True)
        self.table.setRowCount(len(self.records))
        for i, r in enumerate(self.records):
            when = S.date_time(r.get("timestamp", 0) / 1000)
            for col, text in enumerate((ltr(r["filename"]), S.size(r.get("size", 0)), when)):
                item = QTableWidgetItem(text)
                if col == 0:  # file names stay exactly as on the printer
                    item.setFont(latin_font())
                    item.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
                self.table.setItem(i, col, item)
        self.empty.setVisible(not self.records)

    def _selected(self) -> dict | None:
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            error(self, S.SELECT_FILE_FIRST)
            return None
        return self.records[rows[0].row()]

    def _print(self):
        r = self._selected()
        if not r:
            return
        cfg = self.get_cfg()
        dlg = MappingDialog(self, r["filename"], self.get_slots(), cfg.get("auto_leveling", True))
        if dlg.exec():
            cfg["auto_leveling"] = dlg.auto_level.isChecked()
            self.worker.command.emit("print_stored", (r["filename"], r.get("size", 0), dlg.mapping()))

    def _delete(self):
        r = self._selected()
        if r and ask(self, S.CONFIRM_DELETE.format(name=r["filename"])):
            self.worker.command.emit("delete_file", (r["filename"], self.usb))
