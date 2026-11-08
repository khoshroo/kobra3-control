"""Put the filaments loaded in the ACE Pro into OrcaSlicer's filament list.

Orca keeps "what was selected last time" per printer in ``OrcaSlicer.conf`` (plain JSON on Linux,
no checksum), in the ``orca_presets`` entry whose ``machine`` is the printer preset. Format, as
written and read by Orca 2.5 (PresetBundle::export_selections / load_selections):

    "filament": "<preset of filament 1>", "filament_01": "<filament 2>", "filament_02": ...
    "filament_colors": "#RRGGBB,#RRGGBB,..."      (comma separated, one per filament)
    "filament_multi_colors": same, "filament_color_types": "1,1,..."
    "flush_volumes_matrix": "f|f|..."              (n*n mm³, row = from, column = to)

Orca rewrites the file on exit, so this only works while Orca is closed (``sync`` refuses otherwise).
The file is backed up first. Loaded slots become Orca filaments 1..n in slot order, so when the file
is printed every T<n> goes back to the slot it came from (gcode.ace_mapping picks those exact slots).
"""
from __future__ import annotations

import colorsys
import json
import math
import re
import shutil
import time
from dataclasses import dataclass

from . import orca
from .config import DATA_DIR

MACHINE_PRESET = "Anycubic Kobra 3 Combo ACE Pro 0.4 nozzle"
DEFAULT_PROCESS = "0.20mm Balanced @K3 Combo HS"
LOADED = 5
# Material families, most specific first ("PLA-CF" is PLA, "PETG" must not be read as "PET")
MATERIALS = ("PETG", "ABS", "ASA", "TPU", "PLA", "PA", "PC")
# When the user hasn't chosen a preset for a slot: the brand-neutral profile of that material
DEFAULT_PRESETS = {
    "PLA": "Generic Iran PLA @K3 Combo HS",
    "PETG": "Generic Iran PETG @K3 Combo HS",
    "ABS": "Generic Iran ABS @K3 Combo HS",
}


class OrcaRunning(Exception):
    pass


class MissingPreset(Exception):
    pass


def material_of(name: str) -> str:
    """Material family from an ACE slot type or a preset name: "PLA High Speed" -> "PLA"."""
    up = name.upper()
    for m in MATERIALS:
        if re.search(rf"(?<![A-Z]){m}(?![A-Z])", up) or up.startswith(m):
            return m
    return up.strip() or "PLA"


def filament_presets() -> dict[str, list[str]]:
    """The project's filament presets grouped by material: {"PLA": [names...], ...}."""
    out: dict[str, list[str]] = {}
    for js in orca.project_presets()["filament"]:
        data = json.loads(js.read_text())
        types = data.get("filament_type") or [material_of(data["name"])]
        out.setdefault(material_of(types[0]), []).append(data["name"])
    for names in out.values():
        names.sort(key=lambda n: (not n.startswith("Generic"), n))
    return out


def default_preset(material: str, chosen: str | None = None) -> str | None:
    """The user's choice if it still exists and fits the material, else the material's default."""
    names = filament_presets().get(material, [])
    if chosen in names:
        return chosen
    if DEFAULT_PRESETS.get(material) in names:
        return DEFAULT_PRESETS[material]
    return names[0] if names else None


# ---------------------------------------------------------------------------- flush volumes
def _luminance(r: float, g: float, b: float) -> float:
    return r * 0.3 + g * 0.59 + b * 0.11


def flush_volume(src: list[int], dst: list[int]) -> int:
    """mm³ to purge going from colour src to dst: Orca's colour formula (FlushVolCalc.cpp,
    calc_flush_vol_rgb), the same one its "Auto-calculate" button uses without a dataset."""
    sr, sg, sb = (c / 255 for c in src[:3])
    dr, dg, db = (c / 255 for c in dst[:3])
    h1, s1, v1 = colorsys.rgb_to_hsv(sr, sg, sb)
    h2, s2, v2 = colorsys.rgb_to_hsv(dr, dg, db)
    h1, h2 = math.radians(h1 * 360), math.radians(h2 * 360)
    dx = math.cos(h1) * s1 * v1 - math.cos(h2) * s2 * v2
    dy = math.sin(h1) * s1 * v1 - math.sin(h2) * s2 * v2
    hs_dist = min(1.2, math.hypot(dx, dy))
    from_l, to_l = _luminance(sr, sg, sb), _luminance(dr, dg, db)
    if to_l >= from_l:
        lumi = (to_l - from_l) ** 0.7 * 560
    else:
        lumi = (from_l - to_l) * 80
        hs_dist = min(0.67 * v2 + 0.33 * v1, hs_dist)
    hs = 230 * hs_dist
    vol = math.sqrt(hs * hs + lumi * lumi - 2 * hs * lumi * math.cos(math.radians(120)))
    return int(max(vol, 60))


# ---------------------------------------------------------------------------- the sync
@dataclass
class SlotFilament:
    slot: int          # 0-based ACE slot
    preset: str        # Orca filament preset name
    rgb: list[int]


def plan(slots: list[dict], choices: dict | None = None) -> list[SlotFilament]:
    """Loaded ACE slots -> Orca filaments, in slot order. ``choices`` = {"<slot>": preset name}."""
    choices = choices or {}
    out = []
    for s in sorted(slots, key=lambda s: s.get("index", 0)):
        if s.get("status") != LOADED:
            continue
        preset = default_preset(material_of(s.get("type") or "PLA"), choices.get(str(s["index"])))
        if not preset:
            raise MissingPreset(f"no filament preset for {s.get('type')}")
        out.append(SlotFilament(s["index"], preset, list(s.get("color") or [255, 255, 255])[:3]))
    return out


def _hex(rgb: list[int]) -> str:
    return "#{:02X}{:02X}{:02X}".format(*rgb[:3])


def apply(conf: dict, fils: list[SlotFilament]) -> dict:
    """Set the Combo printer's remembered filament list in a parsed OrcaSlicer.conf (in place)."""
    entries = conf.setdefault("orca_presets", [])
    entry = next((e for e in entries if e.get("machine") == MACHINE_PRESET), None)
    if entry is None:
        entry = {"machine": MACHINE_PRESET, "process": DEFAULT_PROCESS, "curr_bed_type": "3"}
        entries.append(entry)
    for k in list(entry):  # old filament list and per-filament arrays of another length
        if re.fullmatch(r"filament_\d\d", k) or k.startswith("filament_mixed") or k == "filament_is_mixed":
            del entry[k]
    colours = [_hex(f.rgb) for f in fils]
    entry["filament"] = fils[0].preset
    for i, f in enumerate(fils[1:], 1):
        entry[f"filament_{i:02d}"] = f.preset
    entry["filament_colors"] = ",".join(colours)
    entry["filament_multi_colors"] = ",".join(colours)
    entry["filament_color_types"] = ",".join("1" for _ in fils)
    # zero only on the diagonal: two slots of the same colour are still different filaments
    entry["flush_volumes_matrix"] = "|".join(f"{0 if a is b else flush_volume(a.rgb, b.rgb):.6f}"
                                             for a in fils for b in fils)
    conf.setdefault("presets", {})["machine"] = MACHINE_PRESET
    return conf


def sync(inst: orca.OrcaInstall, fils: list[SlotFilament]):
    """Write the filament list into this Orca install. Returns the backup path of the old conf."""
    if not fils:
        raise MissingPreset("no loaded slots")
    if orca.orca_running():
        raise OrcaRunning("OrcaSlicer is running")
    missing = [f.preset for f in fils if not (inst.user_dir / "filament" / f"{f.preset}.json").exists()]
    if missing:
        raise MissingPreset("not installed in Orca: " + ", ".join(missing))
    path = inst.root / "OrcaSlicer.conf"
    conf = json.loads(path.read_text(encoding="utf-8"))
    bk_dir = DATA_DIR / "backups"
    bk_dir.mkdir(parents=True, exist_ok=True)
    bk = bk_dir / f"OrcaSlicer.conf-{time.strftime('%Y%m%d-%H%M%S')}"
    shutil.copy2(path, bk)
    apply(conf, fils)
    tmp = path.with_suffix(".conf.tmp")
    tmp.write_text(json.dumps(conf, indent="\t", ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)
    return bk
