"""Pressure advance per ACE slot, written into the G-code when a file is sent.

The firmware runs ``SET_PRESSURE_ADVANCE`` from a print file (it is on the file whitelist, see
gcode_ref), so ``apply()`` inserts one with the slot's value right after every tool change ``T<n>``,
using the ACE mapping of that print. Files without tool changes get it after the start G-code.

Value of a slot: what the user typed in the ACE tab (config ``ace_pa``, kept only while the slot's
preset stays the same), else the preset's own ``pressure_advance`` (calibrated values live in the
profiles, see tools/gen_presets.py), else the printer's stock value from the start G-code.
Orca's own pressure advance stays off in the presets; if a file sets it later (Orca with PA enabled,
or a PA calibration pattern), the file's value wins from that line on.
"""
from __future__ import annotations

import json
import re

from . import config, orca, orca_sync

STOCK = 0.051  # "M900 K0.051" in the Kobra 3 start G-code
MIN, MAX = 0.0, 0.2  # the firmware's M900 range
TAG = "; kobra3-control: pressure advance of ACE slot {slot}"


def preset_value(preset: str | None) -> float | None:
    """The preset's own (calibrated) pressure_advance, if the project's profile sets one."""
    if not preset:
        return None
    path = orca.PROFILES_DIR / "filament" / f"{preset}.json"
    try:
        v = json.loads(path.read_text()).get("pressure_advance")
    except (OSError, ValueError):
        return None
    return float(v[0]) if v else None


def default_value(preset: str | None) -> float:
    v = preset_value(preset)
    return STOCK if v is None else v


def slot_preset(slot: dict, cfg: dict) -> str | None:
    """The Orca preset used for an ACE slot (the user's choice in the ACE tab, else the material's default)."""
    mat = orca_sync.material_of(slot.get("type") or "PLA")
    return orca_sync.default_preset(mat, (cfg.get("ace_presets") or {}).get(str(slot.get("index"))))


def user_value(cfg: dict, index: int, preset: str | None) -> float | None:
    """What the user typed for this slot, as long as the slot still has the same preset."""
    v = (cfg.get("ace_pa") or {}).get(str(index))
    if isinstance(v, dict) and v.get("preset") == preset:
        return float(v["value"])
    return None


def slot_value(cfg: dict, slot: dict) -> float:
    preset = slot_preset(slot, cfg)
    v = user_value(cfg, slot.get("index"), preset)
    return default_value(preset) if v is None else v


def set_user_value(cfg: dict, index: int, preset: str | None, value: float | None) -> None:
    """Store (or with None / the default value, forget) the user's value for a slot. Does not save."""
    pa = cfg.setdefault("ace_pa", {})
    if value is None or abs(value - default_value(preset)) < 1e-9:
        pa.pop(str(index), None)
    else:
        pa[str(index)] = {"preset": preset, "value": round(min(max(value, MIN), MAX), 4)}


def values_for(mapping: list[dict], slots: list[dict], cfg: dict | None = None) -> dict[int, tuple[int, float]]:
    """{tool index: (ACE slot, pressure advance)} for a print's mapping."""
    cfg = cfg or config.load()
    by_index = {s.get("index"): s for s in slots}
    out = {}
    for m in mapping:
        slot = by_index.get(m["ams_index"], {"index": m["ams_index"], "type": m.get("material_type")})
        out[m["paint_index"]] = (m["ams_index"], slot_value(cfg, slot))
    return out


def _line(slot: int, value: float) -> str:
    return f"SET_PRESSURE_ADVANCE ADVANCE={value:g} {TAG.format(slot=slot + 1)}"


def apply(data: bytes, values: dict[int, tuple[int, float]]) -> bytes:
    """Insert the slot's SET_PRESSURE_ADVANCE after every T<n> line of a plain G-code file.

    Without tool changes, filament 0's value goes after the first M900 (the start G-code) or else
    before the first layer. Zipped .gcode.3mf files are returned unchanged.
    """
    if not values or data[:2] == b"PK":
        return data
    lines = data.decode("utf-8", "replace").split("\n")
    out, changed = [], False
    for line in lines:
        out.append(line)
        m = re.match(r"T(\d+)\b", line)
        if m and int(m.group(1)) in values:
            out.append(_line(*values[int(m.group(1))]))
            changed = True
    if not changed and 0 in values:
        at = next((i + 1 for i, l in enumerate(out) if l.startswith("M900")), None)
        if at is None:
            at = next((i for i, l in enumerate(out) if l.startswith(";LAYER_CHANGE")), 0)
        out.insert(at, _line(*values[0]))
    return "\n".join(out).encode()
