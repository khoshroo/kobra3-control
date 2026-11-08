"""Sanity rules every preset in profiles/ must follow. Run after adding or editing a profile."""
import json
from pathlib import Path

import pytest

PROFILES = Path(__file__).resolve().parents[1] / "profiles"
MACHINE = "Anycubic Kobra 3 Combo ACE Pro 0.4 nozzle"
PLATES = ("hot_plate_temp", "textured_plate_temp", "eng_plate_temp", "cool_plate_temp",
          "textured_cool_plate_temp", "supertack_plate_temp")


def presets(kind):
    return sorted((PROFILES / kind).glob("*.json"))


ALL = [p for k in ("machine", "process", "filament") for p in presets(k)]


@pytest.mark.parametrize("path", ALL, ids=lambda p: f"{p.parent.name}/{p.stem}")
def test_preset_is_valid_user_preset(path):
    d = json.loads(path.read_text())
    assert d["name"] == path.stem, "file name must equal the preset name"
    assert d.get("from") == "User"
    assert d.get("inherits"), "user presets must inherit a system preset"
    info = path.with_suffix(".info")
    assert info.exists(), "every preset needs its .info file"
    assert "base_id = " in info.read_text() and info.read_text().split("base_id = ")[1].strip(), \
        ".info must name the parent's setting_id as base_id"


def test_one_machine_preset_points_at_bridge():
    d = json.loads((PROFILES / "machine" / f"{MACHINE}.json").read_text())
    assert d["host_type"] == "octoprint"
    assert d["print_host"].startswith("127.0.0.1:")
    assert d["nozzle_type"] == "hardened_steel"
    # Orca 2.5 rejects 0 (allowed range 10-18); leave it inherited
    assert d.get("retraction_distances_when_cut", ["18"]) != ["0"]
    assert "T[next_extruder]" in d["change_filament_gcode"]


@pytest.mark.parametrize("path", presets("process") + presets("filament"), ids=lambda p: p.stem)
def test_compatible_with_our_printer(path):
    d = json.loads(path.read_text())
    assert MACHINE in d.get("compatible_printers", []), "presets must be limited to the Combo printer preset"


@pytest.mark.parametrize("path", presets("filament"), ids=lambda p: p.stem)
def test_filament_sets_bed_for_every_plate_type(path):
    d = json.loads(path.read_text())
    for k in PLATES:
        assert k in d and k + "_initial_layer" in d, f"missing {k}: the bed would fall back to the parent's value"
    lo, hi = int(d["nozzle_temperature_range_low"][0]), int(d["nozzle_temperature_range_high"][0])
    assert lo <= int(d["nozzle_temperature"][0]) <= hi
    assert lo <= int(d["nozzle_temperature_initial_layer"][0]) <= hi


@pytest.mark.parametrize("path", presets("process"), ids=lambda p: p.stem)
def test_process_name_matches_layer_height(path):
    d = json.loads(path.read_text())
    assert path.stem.startswith(f"{float(d['layer_height']):.2f}mm ")
    assert d["seam_position"] in ("aligned", "aligned_back", "back", "nearest", "random")


def test_three_speed_tiers_per_layer_height():
    names = [p.stem for p in presets("process") if "@K3 Combo HS" in p.stem]
    heights = {n.split("mm")[0] for n in names}
    for h in heights:
        for tier in ("Fast", "Balanced", "Quality"):
            assert f"{h}mm {tier} @K3 Combo HS" in names


def test_no_precise_wall_with_sandwich_wall_order():
    """Orca ignores (and warns about) precise_outer_wall with outer-inner / inner-outer-inner order."""
    for f in (PROFILES / "process").glob("*.json"):
        d = json.loads(f.read_text())
        if d.get("wall_sequence") in ("outer wall/inner wall", "inner-outer-inner wall"):
            assert d.get("precise_outer_wall") != "1", f.name
