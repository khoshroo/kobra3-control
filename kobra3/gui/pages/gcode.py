"""«راهنمای G-code»: searchable table of Kobra 3 G-code commands + a step-by-step tutorial.

Content (Persian text, which commands exist, what runs from a file) is in kobra3/gcode_ref.py;
this page only displays it. Works offline, never talks to the printer.
"""
from __future__ import annotations

import re

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QGuiApplication
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QHBoxLayout, QHeaderView, QLineEdit, QSplitter,
                               QTableWidget, QTableWidgetItem, QTabWidget, QTextBrowser, QVBoxLayout, QWidget)

from ... import gcode_ref as R
from .. import strings as S
from ..theme import ACCENT, BAD, OK, WARN, latin_font
from ..widgets import RLM, button, label

CODE_FONT = "'DejaVu Sans Mono', 'Liberation Mono', monospace"
CSS = f"""
body {{ color: #e6e6e6; }}
h2 {{ color: #ffffff; margin: 6px 0 4px 0; }}
h3 {{ color: #cfd3da; margin: 14px 0 4px 0; }}
p, li {{ line-height: 150%; }}
code {{ font-family: {CODE_FONT}; color: #f0c674; }}
pre {{ font-family: {CODE_FONT}; background: #1b1d21; color: #e6e6e6; padding: 10px; }}
.muted {{ color: #9aa0a8; }}
.tip {{ background: #2b3340; padding: 8px; }}
"""
PERSIAN_RUN = re.compile("[\u0600-\u06ff][\u0600-\u06ff\u200c\u00a0.،]*[\u0600-\u06ff]|[\u0600-\u06ff]")
LEVEL_COLORS = {"basic": OK, "advanced": ACCENT, "internal": WARN, "unsupported": BAD}


def _rtl(html_text: str) -> str:
    """Start every paragraph, heading, list item and cell with an RLM, so lines that begin with a Latin
    word (G-code, G1) stay right-to-left."""
    return re.sub(r"(<(?:p|li|h2|h3)(?: [^>]*)?>|<td>)(?!\u200f)", lambda m: m.group(1) + RLM, html_text)


def _browser() -> QTextBrowser:
    b = QTextBrowser()
    b.setOpenExternalLinks(True)
    b.setLayoutDirection(Qt.RightToLeft)
    b.document().setDefaultStyleSheet(CSS)
    return b


def _pre(code: str) -> str:
    """G-code block: left-to-right, one line per G-code line."""
    def line(x: str) -> str:
        code, sep, comment = x.partition(";")
        if PERSIAN_RUN.search(comment):  # RLI…PDI: a Persian comment reads right-to-left as one unit
            x = code + sep + " \u2067" + comment.strip() + "\u2069"
        x = R.html.escape(x).replace(" ", "\u00a0")
        # Persian (comments, placeholders) in the UI font: monospace fonts don't join Persian letters
        return PERSIAN_RUN.sub(lambda m: f'<span style="font-family:{R.LATIN_FONT}">{m.group(0)}</span>', x)
    lines = "<br>".join("\u200e" + line(x) for x in code.splitlines())  # LRM: each line left-to-right
    return f'<table width="100%" cellpadding="10" bgcolor="#1b1d21"><tr><td align="left">' \
           f'<span style="font-family:{CODE_FONT}">{lines}</span></td></tr></table>'


def detail_html(g: R.GCode) -> str:
    color = LEVEL_COLORS[g.level]
    out = [f'<h2 align="right"><span style="font-family:{CODE_FONT}">\u2066{R.html.escape(g.code)}\u2069</span></h2>',
           f'<p><b>{R.html.escape(g.title)}</b> &nbsp;·&nbsp; {R.CATEGORIES[g.cat]} &nbsp;·&nbsp; '
           f'<span style="color:{color}">{R.LEVELS[g.level]}</span></p>',
           f"<p>{R.to_html(g.desc)}</p>"]
    if g.syntax:
        out += [f"<h3>{S.GC_SYNTAX}</h3>", _pre(g.syntax)]
    if g.params:
        items = "".join(f'<li><code>⁦{R.html.escape(n)}⁩</code>: {R.to_html(t)}</li>'
                        for n, t in g.params)
        out += [f"<h3>{S.GC_PARAMS}</h3><ul>{items}</ul>"]
    if g.example:
        out += [f"<h3>{S.GC_EXAMPLE}</h3>", _pre(g.example)]
    if g.note:
        out += [f"<h3>{S.GC_NOTE}</h3><p>{R.to_html(g.note)}</p>"]
    if g.level != "unsupported":
        ok = g.in_file
        if ok is None:
            text, color = S.GC_SOME_IN_FILE.format(words="، ".join(f"`{w}`" for w in g.file_words)), WARN
        else:
            text, color = (S.GC_IN_FILE, OK) if ok else (S.GC_NOT_IN_FILE, WARN)
        out.append(f'<p style="color:{color}">{R.to_html(text)}</p>')
    if g.used:
        out.append(f'<p class="muted">{S.GC_USED}</p>')
    return _rtl("".join(out))


def tutorial_html() -> str:
    out = []
    for i, (title, blocks) in enumerate(R.TUTORIAL, 1):
        out.append(f"<h2>{i}. {R.html.escape(title)}</h2>")
        for kind, body in blocks:
            if kind == "p":
                out.append(f"<p>{R.to_html(body)}</p>")
            elif kind == "tip":
                out.append(f'<table width="100%" cellpadding="8" bgcolor="#2b3340"><tr><td>💡 {R.to_html(body)}'
                           f"</td></tr></table>")
            elif kind == "code":
                out.append(_pre(body))
            elif kind == "list":
                out.append("<ul>" + "".join(f"<li>{R.to_html(x)}</li>" for x in body) + "</ul>")
    out.append(f'<p class="muted">{S.GC_SOURCE.format(commit=R.SOURCE_COMMIT)} '
               f'<a href="{R.SOURCE_URL}">github.com/ANYCUBIC-3D/Kobra3</a></p>')
    return _rtl("".join(out))


class GcodePage(QWidget):
    def __init__(self):
        super().__init__()
        root = QVBoxLayout(self)
        tabs = QTabWidget()
        tabs.addTab(self._table_tab(), S.GC_TABLE)
        tut = _browser()
        tut.setHtml(tutorial_html())
        tabs.addTab(tut, S.GC_TUTORIAL)
        root.addWidget(tabs)
        self._fill()

    def _table_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        row = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText(S.GC_SEARCH)
        self.search.setClearButtonEnabled(True)
        self.search.setProperty("latin", True)  # "M106" must keep Latin digits
        self.search.textChanged.connect(self._fill)
        self.cat = QComboBox()
        self.cat.addItem(S.GC_ALL_CATS, None)
        for k, v in R.CATEGORIES.items():
            self.cat.addItem(v, k)
        self.cat.currentIndexChanged.connect(self._fill)
        self.level = QComboBox()
        self.level.addItem(S.GC_ALL_LEVELS, None)
        for k, v in R.LEVELS.items():
            self.level.addItem(v, k)
        self.level.currentIndexChanged.connect(self._fill)
        self.count = label("", "muted")
        row.addWidget(self.search, 3)
        row.addWidget(self.cat, 1)
        row.addWidget(self.level, 1)
        row.addWidget(self.count)
        lay.addLayout(row)

        split = QSplitter(Qt.Vertical)
        self.table = QTableWidget(0, len(S.GC_COLS))
        self.table.setHorizontalHeaderLabels(S.GC_COLS)
        self.table.verticalHeader().hide()
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.Interactive)
        hh.setSectionResizeMode(1, QHeaderView.Stretch)
        hh.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.table.setColumnWidth(0, 250)
        self.table.currentCellChanged.connect(lambda *_: self._show())
        split.addWidget(self.table)

        bottom = QWidget()
        bl = QVBoxLayout(bottom)
        bl.setContentsMargins(0, 0, 0, 0)
        self.detail = _browser()
        bl.addWidget(self.detail)
        brow = QHBoxLayout()
        self.btn_copy = button(S.GC_COPY)
        self.btn_copy.clicked.connect(self._copy)
        self.copied = label("", "muted")
        brow.addWidget(self.btn_copy)
        brow.addWidget(self.copied)
        brow.addStretch()
        bl.addLayout(brow)
        split.addWidget(bottom)
        split.setSizes([300, 320])
        lay.addWidget(split)
        return w

    def _fill(self):
        self.items = R.search(self.search.text(), self.cat.currentData(), self.level.currentData())
        self.table.setRowCount(len(self.items))
        for r, g in enumerate(self.items):
            code = QTableWidgetItem(g.code)
            code.setFont(latin_font())
            code.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            code.setForeground(QColor("#ffffff" if g.level != "unsupported" else "#777777"))
            self.table.setItem(r, 0, code)
            self.table.setItem(r, 1, QTableWidgetItem(g.title))
            self.table.setItem(r, 2, QTableWidgetItem(R.CATEGORIES[g.cat]))
            if g.level == "unsupported":
                f = QTableWidgetItem("—")
            else:
                f = QTableWidgetItem({True: S.GC_YES, False: S.GC_NO, None: S.GC_SOME}[g.in_file])
                f.setForeground(QColor(OK if g.in_file else WARN))
            self.table.setItem(r, 3, f)
        self.count.setText(S.GC_COUNT.format(n=len(self.items)))
        if self.items:
            self.table.setCurrentCell(0, 0)
        self._show()

    def _current(self) -> R.GCode | None:
        r = self.table.currentRow()
        return self.items[r] if 0 <= r < len(self.items) else None

    def _show(self):
        g = self._current()
        self.copied.setText("")
        self.btn_copy.setEnabled(bool(g and g.example))
        self.detail.setHtml(detail_html(g) if g else f'<p class="muted">{S.GC_PICK}</p>')

    def _copy(self):
        g = self._current()
        if g and g.example:
            QGuiApplication.clipboard().setText(g.example)
            self.copied.setText(S.GC_COPIED)
