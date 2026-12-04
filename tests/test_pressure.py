"""Pressure advance per ACE slot (kobra3/pressure.py) and its input in the ACE tab."""
import pytest

from kobra3 import config, pressure as P

PLA = "Generic Iran PLA @K3 Combo HS"
SLOTS = [{"index": 0, "type": "PETG", "color": [0, 0, 0], "status": 5},
         {"index": 2, "type": "PLA", "color": [0, 71, 187], "status": 5}]


@pytest.fixture
def cfg_file(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    return tmp_path / "config.json"


def test_defaults_come_from_calibrated_presets():
    assert P.default_value(PLA) == pytest.approx(0.04)
    assert P.default_value("Generic Iran PETG @K3 Combo HS") == P.STOCK  # not calibrated yet
    assert P.default_value(None) == P.STOCK


def test_user_value_belongs_to_the_preset():
    cfg = {}
    P.set_user_value(cfg, 2, PLA, 0.035)
    assert P.slot_value(cfg, SLOTS[1]) == pytest.approx(0.035)
    # another preset chosen for the slot: the typed value no longer applies
    cfg["ace_presets"] = {"2": "Xtrusion PLA Plus @K3 Combo HS"}
    assert P.slot_value(cfg, SLOTS[1]) == P.STOCK
    # typing the default (or resetting) forgets it
    P.set_user_value(cfg, 2, PLA, 0.04)
    assert "2" not in cfg["ace_pa"]
    P.set_user_value(cfg, 2, PLA, 9)  # clamped to the firmware's range
    assert cfg["ace_pa"]["2"]["value"] == P.MAX


def test_apply_after_every_tool_change():
    cfg = {"ace_pa": {"0": {"preset": "Generic Iran PETG @K3 Combo HS", "value": 0.06}}}
    mapping = [{"paint_index": 0, "ams_index": 0}, {"paint_index": 1, "ams_index": 2}]
    values = P.values_for(mapping, SLOTS, cfg)
    assert values == {0: (0, 0.06), 1: (2, pytest.approx(0.04))}
    out = P.apply(b"M900 K0.051\nT1 ; change extruder\nG1 X1 E1\nT0\nG1 X2 E1\nT10\n", values).decode().split("\n")
    assert out[2].startswith("SET_PRESSURE_ADVANCE ADVANCE=0.04 ;") and "slot 3" in out[2]
    assert out[5].startswith("SET_PRESSURE_ADVANCE ADVANCE=0.06 ;") and "slot 1" in out[5]
    assert out[6] == "G1 X2 E1" and out[7] == "T10"  # T10 is not T1, and not in this print


def test_apply_without_tool_changes():
    values = {0: (2, 0.04)}
    out = P.apply(b"G9111\nM117\nM900 K0.051\nG1 Z1\n;LAYER_CHANGE\n", values).decode().split("\n")
    assert out[3].startswith("SET_PRESSURE_ADVANCE ADVANCE=0.04")
    out = P.apply(b"G28\n;LAYER_CHANGE\nG1 X1\n", values).decode().split("\n")
    assert out[1].startswith("SET_PRESSURE_ADVANCE") and out[2] == ";LAYER_CHANGE"
    assert P.apply(b"PK\x03\x04zip", values) == b"PK\x03\x04zip"


def test_firmware_runs_it_from_a_file():
    from kobra3.gcode_ref import runs_from_file
    assert runs_from_file("SET_PRESSURE_ADVANCE")


def test_ace_page_input(qapp, cfg_file):
    from kobra3.gui.pages.ace import AcePage

    class W:
        class command:
            @staticmethod
            def emit(*a):
                pass

    page = AcePage(W())
    page.set_ace({"slots": SLOTS, "loaded_slot": 2})
    spin = page.pa[2][1]
    assert spin.value() == pytest.approx(0.04) and not page.pa[1][0].isVisibleTo(page)
    spin.setValue(0.032)
    assert config.load()["ace_pa"]["2"] == {"preset": PLA, "value": 0.032}
    page.set_ace({"slots": SLOTS, "loaded_slot": 2})  # a poll doesn't undo it
    assert spin.value() == pytest.approx(0.032)
    page._pa_changed(2, None)  # «پیش‌فرض»
    assert spin.value() == pytest.approx(0.04) and "2" not in config.load()["ace_pa"]
