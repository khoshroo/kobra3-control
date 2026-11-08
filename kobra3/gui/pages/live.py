"""Live G-code panel on the status page: the (estimated) current line, its neighbours, and what each does.

Logic lives in kobra3/gcode_live.py; this widget loads the file in a background thread, feeds the
printer's layer/pause state into a Follower every poll, and redraws once a second.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import (QAbstractItemView, QFileDialog, QHBoxLayout, QHeaderView, QStyle, QStyledItemDelegate,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from ... import gcode_live as L
from .. import strings as S
from ..theme import ACCENT, latin_font
from ..widgets import RLM, button, card, label

BEFORE, AFTER = 3, 7
ACTIVE = {"printing", "auto_leveling", "preheating", "heating", "busy", "resuming", "busy_feed", "paused", "pausing"}


class OneLine(QStyledItemDelegate):
    """Draw a cell on one line, elided, in a fixed direction. The stock delegate lays unwrapped text out
    left-to-right (Persian comes out backwards), and wrapped text spills a second line."""

    def __init__(self, rtl: bool, parent=None):
        super().__init__(parent)
        self.rtl = rtl

    def paint(self, painter, option, index):
        opt = option.__class__(option)
        self.initStyleOption(opt, index)
        text, opt.text = opt.text, ""
        opt.widget.style().drawControl(QStyle.CE_ItemViewItem, opt, painter, opt.widget)
        rect = opt.rect.adjusted(6, 0, -6, 0)
        painter.save()
        painter.setFont(opt.font)
        painter.setPen(opt.palette.color(QPalette.Text) if not index.data(Qt.ForegroundRole)
                       else index.data(Qt.ForegroundRole).color())
        painter.setLayoutDirection(Qt.RightToLeft if self.rtl else Qt.LeftToRight)
        shown = opt.fontMetrics.elidedText(text, Qt.ElideRight, rect.width())
        flags = (Qt.AlignRight if self.rtl else Qt.AlignLeft) | Qt.AlignVCenter | Qt.TextSingleLine
        painter.drawText(rect, flags, shown)
        painter.restore()


class LivePanel(QWidget):
    def __init__(self):
        super().__init__()
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.future = None
        self.loading_name = ""
        self.prog: L.Program | None = None
        self.prog_name = ""
        self.follower: L.Follower | None = None
        self.total_layers = 0
        self.last_line = -1
        self.last_update: dict = {}   # latest printer state, applied as soon as a file finishes loading

        box = card()
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(box)
        lay = QVBoxLayout(box)
        head = QHBoxLayout()
        head.addWidget(label(S.LIVE_TITLE, "title"))
        self.pos = label("", "muted")
        head.addWidget(self.pos)
        head.addStretch()
        self.btn_pick = button(S.LIVE_PICK)
        self.btn_pick.clicked.connect(self._pick)
        head.addWidget(self.btn_pick)
        lay.addLayout(head)
        self.note = label("", "muted", wrap=True)
        lay.addWidget(self.note)

        self.table = QTableWidget(BEFORE + 1 + AFTER, 3)
        self.table.setHorizontalHeaderLabels(S.LIVE_COLS)
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.NoSelection)
        self.table.setFocusPolicy(Qt.NoFocus)
        self.table.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(1, QHeaderView.Interactive)
        hh.setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.setColumnWidth(1, 300)
        # one line per row (full explanation in the tooltip), drawn by OneLine
        vh = self.table.verticalHeader()
        vh.setSectionResizeMode(QHeaderView.Fixed)
        vh.setDefaultSectionSize(28)
        self.table.setItemDelegateForColumn(1, OneLine(False, self.table))
        self.table.setItemDelegateForColumn(2, OneLine(True, self.table))
        lay.addWidget(self.table)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(1000)
        self.set_info({})

    # ------------------------------------------------------------ printer state
    def set_info(self, info: dict):
        proj = info.get("project") or {}
        state = proj.get("state") or info.get("state")
        name = proj.get("filename", "")
        active = bool(proj) and state in ACTIVE
        self.setVisible(active)
        if not active:
            self.follower = None
            return
        self.total_layers = int(proj.get("total_layers") or 0)
        if name != self.prog_name and name != self.loading_name:
            self._load(name, L.find_job(name, self.total_layers))
        self.last_update = dict(layer=int(proj.get("curr_layer") or 0),
                                paused=state in ("paused", "pausing") or proj.get("pause") == 1,
                                elapsed_min=proj.get("print_time"), remain_min=proj.get("remain_time"))
        if self.follower:
            self.follower.update(**self.last_update)
        self._tick()

    # ------------------------------------------------------------ loading
    def _load(self, name: str, path: Path | None):
        self.prog, self.prog_name, self.follower = None, "", None
        if path is None:
            self.loading_name = ""
            self.prog_name = name  # nothing to load; don't retry every poll
            self._message(S.LIVE_NO_FILE)
            return
        self.loading_name = name
        self._message(S.LIVE_LOADING)
        self.future = self.pool.submit(lambda: L.load(path.read_bytes()))

    def _pick(self):
        path, _ = QFileDialog.getOpenFileName(self, S.LIVE_PICK_TITLE, str(Path.home()),
                                              "G-code (*.gcode *.gcode.3mf *.3mf)")
        if path:
            self._load(self.prog_name or self.loading_name, Path(path))

    def _check_loaded(self):
        if not (self.future and self.future.done()):
            return
        fut, self.future = self.future, None
        try:
            prog = fut.result()
        except Exception:  # unreadable file: say we have nothing, keep the page working
            self.loading_name = ""
            self._message(S.LIVE_NO_FILE)
            return
        if self.total_layers and prog.layers != self.total_layers:
            self._message(S.LIVE_BAD_FILE.format(layers=prog.layers, want=self.total_layers))
            self.prog_name, self.loading_name = self.loading_name, ""
            return
        self.prog, self.prog_name, self.loading_name = prog, self.loading_name, ""
        self.follower = L.Follower(prog)
        if self.last_update:
            self.follower.update(**self.last_update)
        self.last_line = -1

    # ------------------------------------------------------------ drawing
    def _message(self, text: str):
        self.note.setText(text)
        self.pos.setText("")
        self.table.hide()

    def _tick(self):
        self._check_loaded()
        if not (self.isVisible() and self.prog and self.follower and self.follower.layer >= 0):
            return
        i = self.follower.line()
        f = self.follower
        self.pos.setText(S.LIVE_POS.format(line=i + 1, total=len(self.prog.lines),
                                           layer=f.layer, layers=self.prog.layers))
        self.note.setText(S.LIVE_PREP if f.layer == 0 else S.LIVE_ESTIMATE)
        self.table.show()
        if i == self.last_line:
            return
        self.last_line = i
        start = max(0, i - BEFORE)
        texts = self.prog.explain_range(start, start + BEFORE + 1 + AFTER)
        mono = latin_font()
        mono.setFamily("monospace")
        for r in range(self.table.rowCount()):
            j = start + r
            have = r < len(texts)
            cells = (str(j + 1), self.prog.lines[j], texts[r]) if have else ("", "", "")
            for c, text in enumerate(cells):
                it = QTableWidgetItem(RLM + text if c == 2 and text else text)  # RLM: keep the line RTL
                if c == 2 and text:
                    it.setToolTip(text)
                    it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                if c < 2:
                    it.setFont(mono if c == 1 else latin_font())
                    it.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
                if j == i:
                    it.setBackground(QColor(ACCENT))
                    it.setForeground(QColor("#ffffff"))
                elif have and (self.prog.lines[j].startswith(";") or not self.prog.lines[j].strip()):
                    it.setForeground(QColor("#8a9099"))
                self.table.setItem(r, c, it)
