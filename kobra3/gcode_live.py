"""Follow a running print through its G-code and explain each line in Persian.

The stock firmware does not report which line it is on: only the layer (``curr_layer``, +1 at
every ``;LAYER_CHANGE`` line, see extras_virtual_sdcard.go), whole-number progress and minutes.
So the current line is an **estimate**: layer boundaries are exact, and inside a layer we advance
by time, using our own per-line time estimate (length / feed rate) scaled by how long layers
really take on this printer (``Follower``). The GUI says so next to the line number.

Where the file comes from: ``printing.send_and_print`` keeps a copy of every file it sends in
``DATA_DIR/jobs`` (``remember_job``); ``find_job`` also looks at OrcaSlicer's last slices, and the
user can pick a file by hand.

Explanations: ``Program.explain(i)`` -> Persian text for line i, tracking absolute/relative mode and
position from the start of that line's layer. Text style: docs/ui-text.md.
"""
from __future__ import annotations

import bisect
import math
import re
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import gcode_ref
from .config import DATA_DIR
from .gcode import gcode_text

JOBS_DIR = DATA_DIR / "jobs"
KEEP_JOBS = 8
ORCA_TMP = Path(f"/run/user/{__import__('os').getuid()}/.flatpak/com.orcaslicer.OrcaSlicer/tmp")

LAYER_MARK = ";LAYER_CHANGE"

# Orca's ;TYPE: names -> what a person calls them
FEATURES = {
    "Outer wall": "دیوارهٔ بیرونی", "Inner wall": "دیوارهٔ داخلی", "Overhang wall": "دیوارهٔ معلق",
    "Sparse infill": "پرکنندهٔ داخلی", "Internal solid infill": "پرکنندهٔ توپر داخلی",
    "Solid infill": "پرکنندهٔ توپر", "Top surface": "سطح رویی", "Bottom surface": "سطح زیرین",
    "Bridge": "پل", "Internal Bridge": "پل داخلی", "Gap infill": "پر کردن فاصله‌ها", "Brim": "Brim (لبهٔ چسبندگی)",
    "Skirt": "Skirt (خط دور قطعه)", "Support": "ساپورت", "Support interface": "سطح تماس ساپورت",
    "Support transition": "انتقال ساپورت", "Prime tower": "برج تخلیه", "Ironing": "اتو کشی سطح",
    "Custom": "G-code سفارشی", "Floating vertical shell": "دیوارهٔ عمودی شناور", "Wipe tower": "برج تخلیه",
}


def num(v: float, digits: int = 2) -> str:
    """Short number: 12.0 -> 12, 0.4000 -> 0.4, 12.3456 -> 12.35 (digits=3 for filament amounts)."""
    s = f"{v:.{digits}f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def ltr(s: str) -> str:
    """Keep coordinates ("X=12 Y=-3") left-to-right inside Persian text (Unicode isolate)."""
    return f"\u2066{s}\u2069"


def _params(words: list[str]) -> dict[str, float]:
    out = {}
    for w in words:
        if len(w) > 1 and w[0].isalpha():
            try:
                out[w[0].upper()] = float(w[1:])
            except ValueError:
                pass
    return out


def _kv(words: list[str]) -> dict[str, str]:
    return {k.upper(): v for k, _, v in (w.partition("=") for w in words) if v}


@dataclass
class State:
    x: float = 0.0
    y: float = 0.0
    z: float = 0.0
    f: float = 3000.0          # mm/min
    abs_xyz: bool = True
    abs_e: bool = False        # Orca profiles use M83
    e: float = 0.0             # absolute E position (only matters with M82)

    def copy(self) -> "State":
        return State(**self.__dict__)


def step(st: State, line: str) -> tuple[str, float]:
    """Advance the state by one line; returns (Persian explanation, estimated seconds)."""
    code, _, comment = line.partition(";")
    words = code.split()
    if not words:
        return _comment(comment.strip(), line), 0.0
    cmd = words[0].upper()
    p = _params(words[1:])

    if cmd in ("G0", "G1", "G2", "G3"):
        return _move(st, cmd, p)
    if cmd == "G90":
        st.abs_xyz = True
        return "مختصات مطلق: عددهای بعدی یعنی «برو به این نقطه»", 0
    if cmd == "G91":
        st.abs_xyz = False
        return "مختصات نسبی: عددهای بعدی یعنی «این‌قدر جابه‌جا شو»", 0
    if cmd == "M82":
        st.abs_e = True
        return "فیلامنت به‌صورت مطلق شمرده می‌شود", 0
    if cmd == "M83":
        st.abs_e = False
        return "فیلامنت به‌صورت نسبی شمرده می‌شود (مقدار هر خط جداست)", 0
    if cmd == "G92":
        for ax in "XYZ":
            if ax in p:
                setattr(st, ax.lower(), p[ax])
        if "E" in p:
            st.e = p["E"]
        parts = [f"{ax}={num(p[ax])}" for ax in "XYZE" if ax in p]
        if parts == ["E=0"]:
            return "صفر کردن شمارندهٔ فیلامنت", 0
        return "تعریف دوبارهٔ موقعیت فعلی: " + ltr("  ".join(parts)), 0
    if cmd == "G4":
        ms = p.get("P", 0) + p.get("S", 0) * 1000
        return f"صبر کردن به مدت {num(ms / 1000)} ثانیه", ms / 1000
    if cmd == "G28":
        axes = [a for a in "XYZ" if a in [w.upper()[:1] for w in words[1:]]]
        return ("خانه کردن محورهای " + " و ".join(axes)) if axes else "خانه کردن همهٔ محورها", 0
    if cmd in ("M104", "M109"):
        wait = cmd == "M109"
        t = p.get("S", 0)
        if t == 0 and not wait:
            return "خاموش کردن گرم‌کن نازل", 0
        return f"دمای نازل روی {num(t)} درجه" + (" و صبر تا رسیدن به آن" if wait else " (بدون صبر)"), 0
    if cmd in ("M140", "M190"):
        wait = cmd == "M190"
        t = p.get("S", 0)
        if t == 0 and not wait:
            return "خاموش کردن گرم‌کن بستر", 0
        return f"دمای بستر روی {num(t)} درجه" + (" و صبر تا رسیدن به آن" if wait else " (بدون صبر)"), 0
    if cmd == "M106":
        s = p.get("S", 255)
        pct = round(s / 255 * 100)
        return ("خاموش کردن فن قطعه" if pct == 0 else f"سرعت فن قطعه روی {pct}٪"), 0
    if cmd == "M107":
        return "خاموش کردن فن قطعه", 0
    if cmd == "M204":
        a = p.get("S") or min(v for k, v in p.items() if k in "PT") if any(k in p for k in "SPT") else None
        return (f"شتاب حرکت‌ها روی {num(a)} میلی‌متر بر مجذور ثانیه" if a else "تنظیم شتاب"), 0
    if cmd == "SET_VELOCITY_LIMIT":
        kv = _kv(words[1:])
        parts = []
        if "ACCEL" in kv:
            parts.append(f"شتاب {kv['ACCEL']}")
        if "VELOCITY" in kv:
            parts.append(f"سرعت حداکثر {kv['VELOCITY']} میلی‌متر بر ثانیه")
        if "SQUARE_CORNER_VELOCITY" in kv:
            parts.append(f"سرعت گوشه {kv['SQUARE_CORNER_VELOCITY']}")
        return "محدودیت حرکت: " + ("، ".join(parts) if parts else "تغییر سقف سرعت و شتاب"), 0
    if cmd == "SET_PRESSURE_ADVANCE" or cmd == "M900":
        v = _kv(words[1:]).get("ADVANCE") or (num(p["K"], 4) if "K" in p else "")
        return f"Pressure Advance روی {v}", 0
    if cmd == "M220":
        return f"سرعت کلی چاپ روی {num(p.get('S', 100))}٪", 0
    if cmd == "M221":
        return f"ضریب جریان فیلامنت روی {num(p.get('S', 100))}٪", 0
    if re.fullmatch(r"T\d+", cmd):
        n = int(cmd[1:])
        return (f"تعویض به فیلامنت {n + 1}: برش فیلامنت فعلی، برگرداندنش به ACE، آوردن فیلامنت جدید و "
                "تخلیهٔ رنگ قبلی"), 60.0
    if cmd == "G9111":
        kv = {k.lower(): v for k, v in _kv(words[1:]).items()}
        return (f"آماده‌سازی شروع: گرم کردن بستر تا {kv.get('bedtemp', '?')} و نازل تا "
                f"{kv.get('extrudertemp', '?')} درجه، خانه کردن، تمیز کردن نازل و کشیدن خط تمیزکاری"), 0
    if cmd == "M117":
        return "علامت شروع واقعی چاپ برای پرینتر" + (f" (پیام: {' '.join(words[1:])})" if len(words) > 1 else ""), 0
    if cmd == "M400":
        return "صبر تا تمام شدن حرکت‌های در صف", 0
    if cmd in ("M84", "M18"):
        return "آزاد کردن موتورها", 0
    if cmd == "M600":
        return "توقف برای تعویض دستی فیلامنت؛ چاپ تا زدن «ادامه» صبر می‌کند", 0
    if cmd == "M1011":
        return "روشن کردن چراغ" if p.get("S") else "خاموش کردن چراغ", 0
    if cmd.startswith("EXCLUDE_OBJECT"):
        name = _kv(words[1:]).get("NAME", "")
        if cmd == "EXCLUDE_OBJECT_START":
            return f"شروع چاپ قطعهٔ «{name}»", 0
        if cmd == "EXCLUDE_OBJECT_END":
            return f"پایان قطعهٔ «{name}»", 0
        if cmd == "EXCLUDE_OBJECT_DEFINE":
            return f"معرفی قطعهٔ «{name}» (برای امکان حذفش وسط چاپ)", 0
    ref = _ref(cmd)
    text = ref.title if ref else f"دستور {cmd}"
    if not gcode_ref.runs_from_file(cmd):
        text += " — پرینتر این خط را رد می‌کند"
    return text, 0


def _ref(cmd: str):
    for g in gcode_ref.GCODES:
        if cmd in g.words:
            return g
    return None


def _comment(c: str, line: str) -> str:
    if not line.strip():
        return "خط خالی"
    if c.startswith("LAYER_CHANGE"):
        return "شروع لایهٔ جدید"
    m = re.match(r"(Z|HEIGHT|WIDTH):\s*([\d.]+)", c)
    if m:
        what = {"Z": "ارتفاع این لایه", "HEIGHT": "ضخامت لایه", "WIDTH": "پهنای خط"}[m.group(1)]
        return f"{what}: {num(float(m.group(2)))} میلی‌متر (یادداشت)"
    if c.startswith("TYPE:"):
        t = c[5:].strip()
        return f"شروع بخش: {FEATURES.get(t, t)}"
    if c == "WIPE_START":
        return "شروع پاک کردن نازل روی مسیر چاپ‌شده (Wipe)"
    if c == "WIPE_END":
        return "پایان پاک کردن نازل"
    if c.startswith("FLUSH_START") or c.startswith("FLUSH_END"):
        return "مرز بخش تعویض فیلامنت (یادداشت برای اسلایسر)"
    return "یادداشت؛ اجرا نمی‌شود"


def _move(st: State, cmd: str, p: dict) -> tuple[str, float]:
    if "F" in p:
        st.f = p["F"]
    sx, sy, sz = st.x, st.y, st.z
    for ax in "XYZ":
        if ax in p:
            v = p[ax] if st.abs_xyz else getattr(st, ax.lower()) + p[ax]
            setattr(st, ax.lower(), v)
    de = 0.0
    if "E" in p:
        de = p["E"] - st.e if st.abs_e else p["E"]
        st.e = p["E"] if st.abs_e else st.e + p["E"]
    dist = math.dist((sx, sy, sz), (st.x, st.y, st.z))
    speed = f"، سرعت {num(st.f / 60)} میلی‌متر بر ثانیه"
    # labelled values, no parentheses: a bracket next to a number gets reordered in RTL text
    if cmd in ("G2", "G3") and ("I" in p or "J" in p):
        cx, cy = sx + p.get("I", 0), sy + p.get("J", 0)
        r = math.hypot(sx - cx, sy - cy)
        a0, a1 = math.atan2(sy - cy, sx - cx), math.atan2(st.y - cy, st.x - cx)
        sweep = (a0 - a1) if cmd == "G2" else (a1 - a0)
        sweep = sweep % (2 * math.pi) or 2 * math.pi
        dist = max(r * sweep, dist)
        what = "ساعت‌گرد" if cmd == "G2" else "پادساعت‌گرد"
        text = (f"{'چاپ' if de > 0 else 'حرکت'} کمانی {what} تا {ltr(f'X={num(st.x)}  Y={num(st.y)}')}، "
                f"مرکز {ltr(f'X={num(cx)}  Y={num(cy)}')}، شعاع {num(r)} میلی‌متر")
        if de > 0:
            text += f"، فیلامنت {num(de, 3)} میلی‌متر"
        return text + speed, dist / max(st.f / 60, 1)
    moved = [ax for ax in "XYZ" if ax in p]
    if not moved and "E" in p:
        text = f"عقب کشیدن فیلامنت به اندازهٔ {num(-de, 3)} میلی‌متر" if de < 0 else \
            f"برگرداندن فیلامنت به اندازهٔ {num(de, 3)} میلی‌متر"
        return text, abs(de) / max(st.f / 60, 1)
    if not moved:
        return f"تنظیم سرعت روی {num(st.f / 60)} میلی‌متر بر ثانیه", 0
    if moved == ["Z"]:
        text = f"رفتن به ارتفاع {ltr(f'Z={num(st.z)}')}"
    elif de > 0:
        text = f"چاپ خط تا {ltr(f'X={num(st.x)}  Y={num(st.y)}')}، طول {num(dist)} میلی‌متر، فیلامنت {num(de, 3)} میلی‌متر"
    else:
        text = "جابه‌جایی بدون چاپ به " + ltr("  ".join(f"{ax}={num(getattr(st, ax.lower()))}" for ax in moved))
        if de < 0:
            text += f"، همراه با عقب کشیدن فیلامنت به اندازهٔ {num(-de, 3)} میلی‌متر"
    return text + speed, dist / max(st.f / 60, 1)


# ---------------------------------------------------------------------------- the program
@dataclass
class Program:
    lines: list[str]
    layer_start: list[int]           # layer_start[k] = index of the first line of firmware layer k
    t: list[float]                   # estimated seconds from the start of the file to the start of line i
    states: list[State]              # machine state at each layer start (for explain())
    orca_seconds: float = 0.0        # OrcaSlicer's own estimate for the whole print
    prep_line: int = 0               # the G9111 line (where layer 0 spends its time)

    @property
    def layers(self) -> int:
        return len(self.layer_start) - 1

    def layer_of(self, i: int) -> int:
        return bisect.bisect_right(self.layer_start, i) - 1

    def layer_span(self, k: int) -> tuple[int, int]:
        k = max(0, min(k, self.layers))
        end = self.layer_start[k + 1] if k + 1 < len(self.layer_start) else len(self.lines)
        return self.layer_start[k], end

    def layer_seconds(self, k: int) -> float:
        a, b = self.layer_span(k)
        return self.t[b - 1] - self.t[a] if b > a else 0.0

    def line_at(self, k: int, seconds_into_layer: float) -> int:
        """Line index reached ``seconds_into_layer`` (estimate units) after layer k started."""
        if k <= 0:
            return self.prep_line
        a, b = self.layer_span(k)
        i = bisect.bisect_right(self.t, self.t[a] + max(0.0, seconds_into_layer), a, b) - 1
        return max(a, min(i, b - 1))

    def explain(self, i: int) -> str:
        return self.explain_range(i, i + 1)[0]

    def explain_range(self, start: int, end: int) -> list[str]:
        start, end = max(0, start), min(end, len(self.lines))
        k = self.layer_of(start)
        st = self.states[k].copy()
        out = []
        for j in range(self.layer_start[k], end):
            text, _ = step(st, self.lines[j])
            if j >= start:
                out.append(text)
        return out


def _orca_seconds(text: str) -> float:
    m = re.search(r"^; estimated printing time \(normal mode\) = (.+)$", text, re.M)
    if not m:
        return 0.0
    units = {"d": 86400, "h": 3600, "m": 60, "s": 1}
    return float(sum(int(n) * units[u] for n, u in re.findall(r"(\d+)([dhms])", m.group(1))))


def load(data: bytes | str) -> Program:
    text = data if isinstance(data, str) else gcode_text(data)
    lines = text.splitlines()
    st = State()
    layer_start, states, t = [0], [st.copy()], []
    clock, prep = 0.0, 0
    for i, line in enumerate(lines):
        if line.startswith(LAYER_MARK):
            layer_start.append(i)
            states.append(st.copy())
        if not prep and line.startswith("G9111"):
            prep = i
        t.append(clock)
        _, dt = step(st, line)
        clock += dt
    return Program(lines, layer_start, t, states, _orca_seconds(text), prep)


# ---------------------------------------------------------------------------- following the printer
@dataclass
class Follower:
    """Estimate the current line from the printer's layer number and the clock.

    ``ratio`` converts our time estimate to real seconds; it starts from Orca's estimate and is
    corrected with every layer we see from start to end.
    """
    prog: Program
    ratio: float = 1.0
    layer: int = -1
    started: float | None = None     # wall clock when the current layer started (None = unknown)
    paused_at: float | None = None
    _ratios: list[float] = field(default_factory=list)

    def __post_init__(self):
        ours = self.prog.t[-1] if self.prog.t else 0
        if self.prog.orca_seconds and ours:
            self.ratio = max(0.5, min(3.0, self.prog.orca_seconds / ours))

    def update(self, layer: int, paused: bool = False, now: float | None = None,
               elapsed_min: float | None = None, remain_min: float | None = None) -> None:
        now = time.monotonic() if now is None else now
        if paused and self.paused_at is None:
            self.paused_at = now
        elif not paused and self.paused_at is not None:
            if self.started is not None:
                self.started += now - self.paused_at
            self.paused_at = None
        if layer == self.layer:
            return
        if self.started is not None and layer == self.layer + 1 and self.layer >= 1:
            est = self.prog.layer_seconds(self.layer)
            real = (self.paused_at or now) - self.started
            if est > 1 and real > 0:
                self._ratios = (self._ratios + [real / est])[-5:]
                self.ratio = max(0.3, min(5.0, sorted(self._ratios)[len(self._ratios) // 2]))
        first_sight = self.layer == -1
        self.layer = layer
        self.started = now
        if first_sight and layer >= 1 and elapsed_min is not None and remain_min:
            # opened mid-layer: guess how far into the layer from the printer's elapsed/remaining time
            frac = elapsed_min / max(elapsed_min + remain_min, 1e-6)
            a, _ = self.prog.layer_span(layer)
            into = frac * self.prog.t[-1] - self.prog.t[a]
            into = max(0.0, min(into, self.prog.layer_seconds(layer) * 0.9))
            self.started = now - into * self.ratio

    def line(self, now: float | None = None) -> int:
        now = time.monotonic() if now is None else now
        if self.layer < 0:
            return 0
        if self.started is None:
            return self.prog.layer_span(self.layer)[0]
        into = ((self.paused_at or now) - self.started) / self.ratio
        # never run past the layer: the printer tells us when the next one starts
        into = min(into, self.prog.layer_seconds(self.layer) * 0.98)
        return self.prog.line_at(self.layer, into)


# ---------------------------------------------------------------------------- finding the file
def _safe(name: str) -> str:
    return re.sub(r"[/\x00]", "_", name)


def remember_job(filename: str, data: bytes) -> Path | None:
    """Keep a copy of a file we sent, so the status page can follow it. Never raises."""
    try:
        JOBS_DIR.mkdir(parents=True, exist_ok=True)
        path = JOBS_DIR / _safe(filename)
        path.write_bytes(data)
        old = sorted(JOBS_DIR.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True)[KEEP_JOBS:]
        for p in old:
            p.unlink(missing_ok=True)
        return path
    except OSError:
        return None


def find_job(filename: str, total_layers: int = 0) -> Path | None:
    """A local copy of the file the printer is printing: our job cache, else an OrcaSlicer temp slice
    with the same layer count and the estimated time written in the file name (Orca's "…_12m33s")."""
    if not filename:
        return None
    p = JOBS_DIR / _safe(filename)
    if p.exists():
        return p
    m = re.search(r"_((?:\d+d)?(?:\d+h)?(?:\d+m)?\d+s)\.gcode", filename)
    if not m or not ORCA_TMP.exists():
        return None
    want = m.group(1)
    for cand in sorted(ORCA_TMP.rglob("*.gcode"), key=lambda q: q.stat().st_mtime, reverse=True)[:20]:
        try:
            with cand.open("r", errors="replace") as fh:
                head = fh.read(4096)
            with cand.open("rb") as fh:
                fh.seek(max(0, cand.stat().st_size - 20000))
                tail = fh.read().decode("utf-8", "replace")
        except OSError:
            continue
        layers = re.search(r"; total layer number: (\d+)", head)
        est = re.search(r"; estimated printing time \(normal mode\) = (.+)", tail)
        if est and est.group(1).replace(" ", "") == want and (not total_layers or (layers and int(layers.group(1)) == total_layers)):
            return cand
    return None
