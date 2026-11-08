"""Reading which filaments a sliced file uses, and mapping them onto ACE Pro slots."""
from __future__ import annotations

import io
import re
import zipfile


def _hex_rgb(h: str) -> list[int]:
    """First #RRGGBB in an entry; Orca may quote it ("#F2754E") or add alpha. White if there is none."""
    m = re.search(r"#?([0-9A-Fa-f]{6})", h)
    return [int(m.group(1)[i:i + 2], 16) for i in (0, 2, 4)] if m else [255, 255, 255]


def gcode_text(data: bytes) -> str:
    """Plain G-code text from either a .gcode or a .gcode.3mf (first plate) file."""
    if data[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            plates = sorted(n for n in z.namelist() if n.startswith("Metadata/plate_") and n.endswith(".gcode"))
            if plates:
                return z.read(plates[0]).decode("utf-8", "replace")
        return ""
    return data.decode("utf-8", "replace")


def used_filaments(data: bytes) -> list[tuple[int, list[int], str]]:
    """[(tool index, [r,g,b], material type)] for every filament the file actually uses.

    Reads OrcaSlicer's config footer (``; filament_colour = ...``, ``; filament_type = ...``)
    and the tool changes (``T0``, ``T1`` ...). Files without tool changes use filament 0.
    """
    text = gcode_text(data)
    colours = re.search(r"^; filament_colour = (.*)$", text, re.M)
    types = re.search(r"^; filament_type = (.*)$", text, re.M)
    colours = colours.group(1).split(";") if colours else ["#FFFFFF"]
    types = types.group(1).split(";") if types else ["PLA"]
    used = sorted({int(t) for t in re.findall(r"^T(\d+)", text, re.M)}) or [0]
    return [(i, _hex_rgb(colours[min(i, len(colours) - 1)]), types[min(i, len(types) - 1)].strip().strip('"'))
            for i in used]


def ace_mapping(filaments, slots: list[dict]) -> list[dict]:
    """Map each used filament to an ACE slot.

    Rule: the slot with the same number if its material matches; otherwise the loaded slot with
    the same material and the closest colour; otherwise the same number. ``slots`` are the ACE
    report's slot dicts (``index``, ``type``, ``color``, ``status`` where 5 means loaded).
    """
    loaded = {s["index"]: s for s in slots if s.get("status") == 5}
    mapping, taken = [], set()
    for idx, rgb, mtype in filaments:
        slot = loaded.get(idx)
        if not slot or slot.get("type", "").upper() != mtype.upper():
            same = [s for i, s in loaded.items() if s.get("type", "").upper() == mtype.upper() and i not in taken]
            if same:
                slot = min(same, key=lambda s: sum((a - b) ** 2 for a, b in zip(s["color"], rgb)))
        ams_index = slot["index"] if slot else idx
        taken.add(ams_index)
        mapping.append({"paint_index": idx, "ams_index": ams_index, "paint_color": list(rgb) + [255],
                        "ams_color": list((slot or {}).get("color", rgb)), "material_type": mtype})
    return mapping


def manual_mapping(pairs: list[tuple[int, int]], slots: list[dict]) -> list[dict]:
    """Build a mapping from explicit (tool index, slot index) pairs, taking colour/type from the slot."""
    by_index = {s["index"]: s for s in slots}
    out = []
    for tool, slot_idx in pairs:
        s = by_index.get(slot_idx, {})
        color = list(s.get("color", [255, 255, 255]))
        out.append({"paint_index": tool, "ams_index": slot_idx, "paint_color": color + [255],
                    "ams_color": color, "material_type": s.get("type") or "PLA"})
    return out
