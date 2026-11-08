import io
import zipfile

from kobra3.gcode import ace_mapping, manual_mapping, used_filaments

GCODE = b"""; HEADER_BLOCK_START
G1 X0
T1
G1 X1
T3
G1 X2
; filament_colour = #FFFFFF;#0000FF;#FF0000;#00FF00
; filament_type = PLA;PLA;PETG;PLA
"""

SLOTS = [
    {"index": 0, "type": "PETG", "color": [33, 39, 33], "status": 5},
    {"index": 1, "type": "ABS", "color": [33, 39, 33], "status": 5},
    {"index": 2, "type": "PLA", "color": [0, 7, 200], "status": 5},
    {"index": 3, "type": "PLA", "color": [250, 250, 250], "status": 5},
]


def test_used_filaments_reads_tools_colours_and_types():
    assert used_filaments(GCODE) == [(1, [0, 0, 255], "PLA"), (3, [0, 255, 0], "PLA")]


def test_no_tool_change_means_filament_zero():
    assert used_filaments(b"G1 X0\n; filament_colour = #112233\n; filament_type = PETG\n") == [
        (0, [0x11, 0x22, 0x33], "PETG")]


def test_gcode_3mf_is_read_from_first_plate():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("Metadata/plate_1.gcode", GCODE)
    assert [f[0] for f in used_filaments(buf.getvalue())] == [1, 3]


def test_mapping_prefers_same_slot_when_material_matches():
    m = ace_mapping([(2, [0, 0, 255], "PLA")], SLOTS)
    assert m[0]["ams_index"] == 2


def test_mapping_falls_back_to_closest_colour_of_same_material():
    m = ace_mapping([(1, [255, 255, 255], "PLA")], SLOTS)  # slot 1 is ABS -> nearest PLA by colour
    assert m[0]["ams_index"] == 3
    assert m[0]["paint_color"] == [255, 255, 255, 255]


def test_two_filaments_do_not_share_a_slot_when_avoidable():
    m = ace_mapping([(0, [255, 255, 255], "PLA"), (1, [255, 255, 250], "PLA")], SLOTS)
    assert m[0]["ams_index"] != m[1]["ams_index"]


def test_unknown_material_keeps_same_index():
    assert ace_mapping([(1, [1, 2, 3], "TPU")], SLOTS)[0]["ams_index"] == 1


def test_manual_mapping_takes_colour_and_type_from_slot():
    m = manual_mapping([(0, 2)], SLOTS)
    assert m == [{"paint_index": 0, "ams_index": 2, "paint_color": [0, 7, 200, 255],
                  "ams_color": [0, 7, 200], "material_type": "PLA"}]


def test_used_filaments_accepts_quoted_and_odd_colours():
    """Orca can write quoted values (seen: HTTP 502 'invalid literal for int() with base 16')."""
    data = b'T0\nT1\nT2\n; filament_colour = "#112233";"#AABBCCFF";""\n; filament_type = "PLA";"PETG";ABS\n'
    assert used_filaments(data) == [(0, [0x11, 0x22, 0x33], "PLA"), (1, [0xAA, 0xBB, 0xCC], "PETG"),
                                    (2, [255, 255, 255], "ABS")]
