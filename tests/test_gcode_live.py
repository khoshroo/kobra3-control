"""Explaining G-code lines in Persian and following a print by layer + time (kobra3/gcode_live.py)."""
import pytest

from kobra3 import gcode_live as L

SAMPLE = """; HEADER
G9111 bedTemp=60 extruderTemp=220
M117
M83
T0
;LAYER_CHANGE
;Z:0.2
G1 Z.2 F600
G1 X10 Y10 F6000
;TYPE:Outer wall
G1 X20 Y10 E1 F300
G1 X30 Y10 E1
;LAYER_CHANGE
;Z:0.4
G1 Z.4
G1 X10 Y10 E2 F600
G2 X20 Y20 I10 J0 E1
M106 S128
; estimated printing time (normal mode) = 1m 0s
"""


@pytest.fixture
def prog():
    return L.load(SAMPLE)


def ex(line, **state):
    return L.step(L.State(**state), line)[0]


@pytest.mark.parametrize("line,words", [
    ("G1 X10 Y20 E0.5 F3000", ["چاپ خط", "X=10", "Y=20", "فیلامنت 0.5", "سرعت 50"]),
    ("G1 X10 Y20 F12000", ["جابه‌جایی بدون چاپ", "X=10  Y=20", "سرعت 200"]),
    ("G1 Z0.4 F600", ["ارتفاع", "Z=0.4"]),
    ("G1 E-0.8 F2400", ["عقب کشیدن فیلامنت", "0.8"]),
    ("G1 F3000", ["تنظیم سرعت روی 50"]),
    ("G2 X10 Y10 I5 J0 E0.3", ["کمانی ساعت‌گرد", "مرکز", "X=5  Y=0", "شعاع 5"]),
    ("G3 X0 Y10 I0 J5", ["پادساعت‌گرد", "حرکت کمانی"]),
    ("M106 S128", ["فن قطعه", "50٪"]),
    ("M106 S0", ["خاموش کردن فن"]),
    ("M104 S240", ["نازل", "240", "بدون صبر"]),
    ("M190 S60", ["بستر", "60", "صبر تا رسیدن"]),
    ("M140 S0", ["خاموش کردن گرم‌کن بستر"]),
    ("T2", ["فیلامنت 3", "ACE"]),
    ("G92 E0", ["صفر کردن شمارندهٔ فیلامنت"]),
    ("SET_VELOCITY_LIMIT ACCEL=5000 SQUARE_CORNER_VELOCITY=9", ["شتاب 5000", "سرعت گوشه 9"]),
    ("G9111 bedTemp=60 extruderTemp=220", ["بستر تا 60", "نازل تا", "220", "خط تمیزکاری"]),
    (";TYPE:Outer wall", ["دیوارهٔ بیرونی"]),
    (";WIDTH:0.45", ["پهنای خط", "0.45"]),
    ("; some note", ["یادداشت"]),
    ("BED_MESH_CALIBRATE", ["رد می‌کند"]),
    ("M1011 S1", ["روشن کردن چراغ"]),
])
def test_explain(line, words):
    text = ex(line)
    for w in words:
        assert w in text, (line, text)


def test_relative_moves_and_absolute_e():
    st = L.State()
    L.step(st, "G91")
    L.step(st, "G1 X5 Y5")
    L.step(st, "G1 X5")
    assert (st.x, st.y) == (10, 5)
    st = L.State(abs_e=True, e=10)
    text, _ = L.step(st, "G1 X1 E12")
    assert "فیلامنت 2" in text


def test_layers_match_firmware_counting(prog):
    # the firmware adds 1 at every ;LAYER_CHANGE line; layer 0 is the start G-code
    assert prog.layers == 2
    assert prog.lines[prog.layer_start[1]] == ";LAYER_CHANGE"
    assert prog.prep_line == 1  # the G9111 line
    assert prog.line_at(0, 999) == 1
    assert prog.orca_seconds == 60


def test_line_at_moves_with_time(prog):
    a, b = prog.layer_span(1)
    lines = [prog.line_at(1, s) for s in (0, 0.5, 1, 2, 100)]
    assert lines == sorted(lines) and a <= lines[0] and lines[-1] < b


def test_explain_range_uses_layer_state(prog):
    # line "G1 X30 Y10 E1" follows G1 X20 at F300, so it is a printed line at 5 mm/s
    i = prog.lines.index("G1 X30 Y10 E1")
    assert "سرعت 5 " in prog.explain(i) and "طول 10" in prog.explain(i)


def test_follower_layers_pause_and_ratio(prog):
    f = L.Follower(prog)
    f.ratio = 1.0
    f.update(0, now=0)
    assert f.line(now=5) == prog.prep_line
    f.update(1, now=10)
    first = f.line(now=10)
    a, b = prog.layer_span(1)
    assert a <= first < prog.lines.index("G1 X10 Y10 F6000") + 1  # zero-time comment lines are skipped
    assert f.line(now=10 + 3) > first
    # paused: the line stays put while paused, then continues from there
    f.update(1, paused=True, now=11)
    stuck = f.line(now=11)
    assert f.line(now=500) == stuck
    f.update(1, paused=False, now=500)
    assert f.line(now=500) == stuck
    # next layer: ratio learnt from how long layer 1 really took (seconds were 1:1 before)
    # layer 1 took 1 s of printing (10 -> 11) plus the pause, which doesn't count
    est = prog.layer_seconds(1)
    f.update(2, now=500 + 4 * est - 1)
    assert f.ratio == pytest.approx(4.0, rel=0.05)


def test_follower_never_passes_the_layer(prog):
    f = L.Follower(prog)
    f.update(1, now=0)
    a, b = prog.layer_span(1)
    assert f.line(now=10_000) < b


def test_remember_and_find_job(tmp_path, monkeypatch):
    monkeypatch.setattr(L, "JOBS_DIR", tmp_path / "jobs")
    monkeypatch.setattr(L, "ORCA_TMP", tmp_path / "none")
    for n in range(L.KEEP_JOBS + 3):
        L.remember_job(f"part{n}.gcode", b"G1 X1\n")
    assert len(list((tmp_path / "jobs").iterdir())) == L.KEEP_JOBS
    assert L.find_job(f"part{L.KEEP_JOBS + 2}.gcode") is not None
    assert L.find_job("missing.gcode") is None


def test_find_job_in_orca_temp(tmp_path, monkeypatch):
    monkeypatch.setattr(L, "JOBS_DIR", tmp_path / "jobs")
    monkeypatch.setattr(L, "ORCA_TMP", tmp_path / "orca")
    d = tmp_path / "orca" / "model" / "Metadata"
    d.mkdir(parents=True)
    (d / ".1.0.gcode").write_text("; total layer number: 10\nG1 X1\n; estimated printing time (normal mode) = 12m 33s\n")
    assert L.find_job("rose_PETG_0.2_12m33s.gcode", 10) == d / ".1.0.gcode"
    assert L.find_job("rose_PETG_0.2_12m33s.gcode", 11) is None
    assert L.find_job("rose_PETG_0.2_9m1s.gcode", 10) is None


def test_live_panel(qapp, monkeypatch, tmp_path):
    from kobra3.gui.pages.live import LivePanel
    path = tmp_path / "a.gcode"
    path.write_text(SAMPLE)
    monkeypatch.setattr(L, "find_job", lambda name, layers=0: path)
    p = LivePanel()
    info = {"project": {"state": "printing", "filename": "a.gcode", "curr_layer": 1, "total_layers": 2}}
    p.set_info(info)
    p.future.result()
    p._tick()
    assert p.follower.layer == 1 and p.table.item(0, 1) is not None
    p.set_info({})
    assert p.follower is None
