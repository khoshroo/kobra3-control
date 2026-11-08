"""ACE slots -> OrcaSlicer's remembered filament list (kobra3/orca_sync.py)."""
import json

import pytest

from kobra3 import orca, orca_sync as O

SLOTS = [
    {"index": 0, "type": "PETG", "color": [33, 39, 33], "status": 5},
    {"index": 1, "type": "ABS", "color": [33, 39, 33], "status": 5},
    {"index": 2, "type": "PLA", "color": [0, 71, 187], "status": 5},
    {"index": 3, "type": "PLA", "color": [186, 12, 47], "status": 0},  # empty
]


@pytest.mark.parametrize("name,mat", [("PLA", "PLA"), ("PLA High Speed", "PLA"), ("PLA+", "PLA"), ("PLA-CF", "PLA"),
                                      ("PETG", "PETG"), ("ABS", "ABS"), ("Generic Iran PETG @K3 Combo HS", "PETG"),
                                      ("TPU 95A", "TPU"), ("", "PLA")])
def test_material_of(name, mat):
    assert O.material_of(name) == mat


def test_every_material_has_a_default_preset():
    presets = O.filament_presets()
    for mat, name in O.DEFAULT_PRESETS.items():
        assert name in presets[mat]


def test_plan_takes_loaded_slots_in_order_and_user_choice():
    fils = O.plan(SLOTS, {"2": "Xtrusion PLA Plus @K3 Combo HS", "1": "not a preset"})
    assert [f.slot for f in fils] == [0, 1, 2]
    assert [f.preset for f in fils] == ["Generic Iran PETG @K3 Combo HS", "Generic Iran ABS @K3 Combo HS",
                                        "Xtrusion PLA Plus @K3 Combo HS"]


def test_plan_without_preset_for_material():
    with pytest.raises(O.MissingPreset):
        O.plan([{"index": 0, "type": "Nylon", "color": [0, 0, 0], "status": 5}])


def test_flush_volume_follows_orca_formula():
    black, white, red = [0, 0, 0], [255, 255, 255], [255, 0, 0]
    assert O.flush_volume(red, red) == 60            # same colour, another filament: Orca's floor
    assert O.flush_volume(black, white) in (559, 560)  # dark -> light needs the most (float rounding)
    assert O.flush_volume(white, black) in (79, 80)
    assert O.flush_volume(white, red) > 60


def test_apply_rewrites_only_the_combo_entry():
    conf = {"orca_presets": [
        {"machine": "Other printer", "filament": "X", "filament_01": "Y"},
        {"machine": O.MACHINE_PRESET, "process": "0.20mm Quality @K3 Combo HS", "filament": "old",
         "filament_01": "a", "filament_02": "b", "filament_03": "c", "filament_colors": "#FFFFFF;#000000",
         "filament_is_mixed": "0", "filament_mixed_components": "", "flush_multiplier": "1.000000"}],
        "presets": {"machine": "Other printer"}}
    O.apply(conf, O.plan(SLOTS))
    other, combo = conf["orca_presets"]
    assert other == {"machine": "Other printer", "filament": "X", "filament_01": "Y"}
    assert combo["filament"] == "Generic Iran PETG @K3 Combo HS"
    assert combo["filament_01"] == "Generic Iran ABS @K3 Combo HS"
    assert combo["filament_02"] == "Generic Iran PLA @K3 Combo HS"
    assert "filament_03" not in combo and "filament_is_mixed" not in combo
    assert combo["filament_colors"] == "#212721,#212721,#0047BB"
    assert combo["filament_color_types"] == "1,1,1"
    matrix = [float(x) for x in combo["flush_volumes_matrix"].split("|")]
    assert len(matrix) == 9 and matrix[0] == matrix[4] == matrix[8] == 0
    assert matrix[1] == 60  # slot 1 -> 2: same black colour, PETG -> ABS still flushes
    assert combo["process"] == "0.20mm Quality @K3 Combo HS" and combo["flush_multiplier"] == "1.000000"
    assert conf["presets"]["machine"] == O.MACHINE_PRESET


def test_apply_creates_missing_entry():
    conf = O.apply({}, O.plan(SLOTS[:1]))
    assert conf["orca_presets"][0]["machine"] == O.MACHINE_PRESET
    assert conf["orca_presets"][0]["process"] == O.DEFAULT_PROCESS


def _fake_orca(tmp_path, monkeypatch):
    root = tmp_path / "OrcaSlicer"
    fil = root / "user" / "default" / "filament"
    fil.mkdir(parents=True)
    for f in O.plan(SLOTS):
        (fil / f"{f.preset}.json").write_text("{}")
    (root / "OrcaSlicer.conf").write_text(json.dumps({"app": {"x": 1}, "orca_presets": []}, indent="\t"))
    monkeypatch.setattr(O, "DATA_DIR", tmp_path / "data")
    return orca.OrcaInstall("test", root)


def test_sync_writes_conf_with_backup(tmp_path, monkeypatch):
    inst = _fake_orca(tmp_path, monkeypatch)
    monkeypatch.setattr(orca, "orca_running", lambda: False)
    bk = O.sync(inst, O.plan(SLOTS))
    assert json.loads(bk.read_text()) == {"app": {"x": 1}, "orca_presets": []}
    conf = json.loads((inst.root / "OrcaSlicer.conf").read_text())
    assert conf["app"] == {"x": 1} and conf["orca_presets"][0]["filament_02"] == "Generic Iran PLA @K3 Combo HS"


def test_sync_refuses_while_orca_runs(tmp_path, monkeypatch):
    inst = _fake_orca(tmp_path, monkeypatch)
    monkeypatch.setattr(orca, "orca_running", lambda: True)
    before = (inst.root / "OrcaSlicer.conf").read_text()
    with pytest.raises(O.OrcaRunning):
        O.sync(inst, O.plan(SLOTS))
    assert (inst.root / "OrcaSlicer.conf").read_text() == before


def test_sync_refuses_presets_not_installed(tmp_path, monkeypatch):
    inst = _fake_orca(tmp_path, monkeypatch)
    monkeypatch.setattr(orca, "orca_running", lambda: False)
    with pytest.raises(O.MissingPreset):
        O.sync(inst, O.plan(SLOTS, {"2": "Xtrusion PLA Plus @K3 Combo HS"}))


def test_synced_slots_map_back_to_the_same_slots():
    """A file sliced with the synced list prints each T<n> from the slot it came from."""
    from kobra3.gcode import ace_mapping
    fils = O.plan(SLOTS)
    used = [(i, f.rgb, O.material_of(f.preset)) for i, f in enumerate(fils)]
    mapping = ace_mapping(used, SLOTS)
    assert [m["ams_index"] for m in mapping] == [f.slot for f in fils]
