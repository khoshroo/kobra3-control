"""The G-code reference matches the firmware's command list and docs/gcode.md is current."""
import re
import subprocess
import sys
from pathlib import Path

import pytest

from kobra3 import gcode_ref as R

ROOT = Path(__file__).resolve().parents[1]
PERSIAN = re.compile("[؀-ۿ]")


def test_every_entry_is_a_firmware_command():
    for g in R.GCODES:
        if g.level == "unsupported" or g.code == "T<n>":
            continue
        for w in g.words:
            assert w in R.FIRMWARE_COMMANDS, f"{g.code}: {w} is not registered by the firmware"


def test_every_firmware_command_is_covered():
    covered = {w for g in R.GCODES for w in g.words} | {"T0"}
    assert R.FIRMWARE_COMMANDS <= covered, sorted(R.FIRMWARE_COMMANDS - covered)


def test_unsupported_are_not_registered():
    for g in R.GCODES:
        if g.level == "unsupported" and g.code != "G20":  # G20 is registered only to raise an error
            assert not set(g.words) & R.FIRMWARE_COMMANDS, g.code


def test_no_duplicates_and_valid_keys():
    words = [w for g in R.GCODES for w in g.words]
    assert len(words) == len(set(words))
    for g in R.GCODES:
        assert g.cat in R.CATEGORIES and g.level in R.LEVELS
        assert g.title and g.desc and PERSIAN.search(g.desc), g.code


@pytest.mark.parametrize("word,runs", [
    ("G1", True), ("M600", True), ("T1", True), ("TURN_OFF_HEATERS", True), ("SET_VELOCITY_LIMIT", True),
    ("EXCLUDE_OBJECT_START", True), ("BED_MESH_CALIBRATE", False), ("PAUSE", False), ("SET_FAN_SPEED", False),
])
def test_runs_from_file(word, runs):
    assert R.runs_from_file(word) is runs


def test_used_commands_are_in_our_profile():
    """Everything marked "used" really appears in what Orca writes for the Kobra 3 (sliced file command words)."""
    sliced = {"G1", "G2", "G3", "G17", "G21", "G90", "G92", "G9111", "M83", "M84", "M104", "M106", "M107", "M117",
              "M140", "M400", "M900", "SET_VELOCITY_LIMIT", "T<n>", "M600", "M18"}
    for g in R.GCODES:
        if g.used:
            assert set(g.words) & sliced, g.code


def test_no_persian_in_inline_code():
    """Monospace fonts don't join Persian letters; keep backtick code Latin."""
    texts = [t for g in R.GCODES for t in (g.desc, g.note, *(p for _, p in g.params))]
    texts += [x for _, blocks in R.TUTORIAL for k, b in blocks if k != "code" for x in (b if isinstance(b, list) else [b])]
    for t in texts:
        for code in re.findall(r"`([^`]+)`", t):
            assert not PERSIAN.search(code), code


def test_to_html_escapes_and_keeps_latin_digits():
    h = R.to_html("دستور `G1 X<5>` و **مهم** با M600")
    assert "&lt;5&gt;" in h and "<b>مهم</b>" in h and f'font-family:{R.LATIN_FONT}">M600' in h


def test_doc_is_current():
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "gen_gcode_doc.py"), "--check"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout


def test_gui_page_renders(qapp):
    from kobra3.gui.pages.gcode import GcodePage, detail_html, tutorial_html
    page = GcodePage()
    assert page.table.rowCount() == len(R.GCODES)
    page.search.setText("M600")
    assert page.table.rowCount() >= 1 and page._current().code == "M600"
    assert "M600" in page.detail.toPlainText()
    for g in R.GCODES:
        assert detail_html(g)
    assert "G9111" in tutorial_html()
