"""Generate the "@K3 Combo HS" OrcaSlicer presets (15 process + brand filaments).

Tables: TIERS (speed/quality per tier), SEAM_COMMON, SUPPORT_COMMON, BRIDGE_COMMON, FILAMENTS.

    python3 tools/gen_presets.py profiles        # regenerate in place

Edit the tables below (TIERS, SEAM_COMMON, FILAMENTS) rather than the JSON files for these presets,
then regenerate and run the tests. Presets not produced here (the machine preset and the
"Anycubic ... @Kobra 3 Combo HS 0.4" filaments) are edited directly as JSON.
Writes <out>/process/*.json|.info and <out>/filament/*.json|.info
"""
import json
import os
import sys

OUT = sys.argv[1]
PRINTER = "Anycubic Kobra 3 Combo ACE Pro 0.4 nozzle"
VER = "2.5.0.0"

# ---------------------------------------------------------------- process
BASE_PROCESS = {  # layer height -> (system preset to inherit, setting_id)
    0.12: ("0.12mm Detail @Anycubic Kobra 3 0.4 nozzle", "AWLEg4FRuO88XinK"),
    0.16: ("0.16mm Optimal @Anycubic Kobra 3 0.4 nozzle", "TTQdkZA2uJRYHhG2"),
    0.20: ("0.20mm Standard @Anycubic Kobra 3 0.4 nozzle", "zAh3OBPup750aLrS"),
    0.24: ("0.24mm Draft @Anycubic Kobra 3 0.4 nozzle", "xDnGqSIVqiagTsHH"),
    0.28: ("0.28mm SuperDraft @Anycubic Kobra 3 0.4 nozzle", "2vhe6g90nuRDOMMH"),
}

# Seam hiding, shared by every profile: aligned seam (lands in corners), conditional
# scarf joint on the outer wall (only on smooth/curved loops where a corner can't hide it),
# wipe at loop end + before outer wall, staggered inner seams so they don't stack.
SEAM_COMMON = {
    "seam_position": "aligned",
    "seam_gap": "10%",
    "seam_slope_type": "external",
    "seam_slope_conditional": "1",
    "scarf_angle_threshold": "155",
    "scarf_overhang_threshold": "40%",
    "seam_slope_entire_loop": "0",
    "seam_slope_start_height": "10%",
    "seam_slope_min_length": "20",
    "scarf_joint_flow_ratio": "1",
    "wipe_on_loops": "1",
    "wipe_before_external_loop": "1",
    "role_based_wipe_speed": "1",
    "staggered_inner_seams": "1",
    "reduce_crossing_wall": "0",
}

# Supports: tuned to come off cleanly and leave a clean underside. Sources in docs/profiles.md.
# Organic tree supports (least contact, easiest to remove), also on the model surface (Anycubic's base
# only supports from the plate, which leaves overhangs above the model unsupported).
# Top/bottom Z gap ~0.2 mm, as a whole number of layers: Orca rounds it to layers for Organic and
# whenever a prime tower is printed (always, in multi-colour), so 0.12 mm layers get 2 layers (0.24).
SUPPORT_COMMON = {
    "support_type": "tree(auto)", "support_style": "organic",
    "support_on_build_plate_only": "0", "support_remove_small_overhang": "1",
    "support_interface_bottom_layers": "2", "support_bottom_interface_spacing": "0.5",
    "support_base_pattern": "default", "support_base_pattern_spacing": "2.5",
    "support_interface_pattern": "auto", "support_line_width": "0.42",
    "support_interface_not_for_body": "1",
    "tree_support_angle_slow": "25", "tree_support_tip_diameter": "0.8", "tree_support_top_rate": "30%",
    "tree_support_auto_brim": "1", "tree_support_wall_count": "0",
    # bridges up to 50 mm print in the air as thick bridges (the user's choice): supports under a thick
    # bridge fuse to it (Orca #16011). For tree supports max_bridge_length is what decides; Orca's tooltip:
    # "set it to a very large value if you don't want any bridges to be supported". Longer ones get support.
    "max_bridge_length": "50", "bridge_no_support": "1",
}

# Bridges and overhangs. Thick external bridges (line height = nozzle diameter): Orca's tooltip says thin
# bridges are "generally reliable only for shorter spans", and thin ones sagged and hung loose over the
# 30 mm bridge of the support test print. Thick bridges can fuse to tree supports under them (OrcaSlicer
# issue #16011), which bridge_no_support avoids. Internal thick bridges + an extra external bridge layer,
# as the Orca wiki recommends; overhang walls reversed on even layers (internal walls only).
BRIDGE_COMMON = {
    "thick_bridges": "1", "thick_internal_bridges": "1", "bridge_flow": "0.9", "internal_bridge_flow": "1",
    "bridge_density": "100%", "enable_extra_bridge_layer": "external_bridge_only",
    "detect_overhang_wall": "1",
    # off (Orca's default): it fills overhang areas with concentric loops, also where supports hold them,
    # which left a wavy, stringy underside on the supported lip in the test print
    "extra_perimeters_on_overhangs": "0",
    "overhang_reverse": "1", "overhang_reverse_internal_only": "1",
    # Orca forces the threshold to 0% whenever internal_only is on (ConfigManipulation.cpp); anything else
    # makes every load of the preset show up as "modified"
    "overhang_reverse_threshold": "0%",
}


def support_gap(lh):
    """~0.2 mm as the nearest whole number of layers (see SUPPORT_COMMON): 0.12 -> 0.24, 0.16 -> 0.16."""
    n = max(1, round(0.2 / lh))
    return f"{n * lh:.2f}"


TIERS = {
    "Fast": {
        "seam_slope_steps": "10", "scarf_joint_speed": "100", "seam_slope_inner_walls": "0", "wipe_inward": "0",
        "wall_sequence": "inner wall/outer wall", "wall_generator": "classic", "precise_outer_wall": "0",
        "wall_loops": "2", "top_shell_thickness": "0.8", "bottom_shell_thickness": "0.6",
        "sparse_infill_density": "12%", "sparse_infill_pattern": "crosshatch",
        "outer_wall_speed": "200", "inner_wall_speed": "300", "small_perimeter_speed": "50%",
        "sparse_infill_speed": "400", "internal_solid_infill_speed": "300", "top_surface_speed": "200",
        "gap_infill_speed": "250", "travel_speed": "500", "initial_layer_speed": "50", "initial_layer_infill_speed": "80",
        "default_acceleration": "12000", "outer_wall_acceleration": "7000", "inner_wall_acceleration": "10000",
        "sparse_infill_acceleration": "12000", "internal_solid_infill_acceleration": "10000",
        "top_surface_acceleration": "5000", "travel_acceleration": "12000", "initial_layer_acceleration": "2000",
        "default_jerk": "20", "outer_wall_jerk": "15", "inner_wall_jerk": "20", "top_surface_jerk": "15",
        "sparse_infill_line_width": "0.45", "internal_solid_infill_line_width": "0.45",
        "detect_thin_wall": "1",  # classic walls need it for walls thinner than two lines (Arachne doesn't)
        "support_threshold_angle": "30", "support_interface_top_layers": "2", "support_interface_spacing": "0.5",
        "support_object_xy_distance": "0.4", "support_speed": "150", "support_interface_speed": "80",
        "tree_support_branch_angle_organic": "45", "dont_filter_internal_bridges": "disabled",
        "ironing_type": "no ironing",
    },
    "Balanced": {
        "seam_slope_steps": "15", "scarf_joint_speed": "60", "seam_slope_inner_walls": "1", "wipe_inward": "1",
        "wall_sequence": "inner wall/outer wall", "wall_generator": "arachne", "precise_outer_wall": "0",
        "wall_loops": "3", "top_shell_thickness": "1.0", "bottom_shell_thickness": "0.8",
        "sparse_infill_density": "15%", "sparse_infill_pattern": "crosshatch",
        "outer_wall_speed": "150", "inner_wall_speed": "250", "small_perimeter_speed": "40%",
        "sparse_infill_speed": "300", "internal_solid_infill_speed": "250", "top_surface_speed": "150",
        "gap_infill_speed": "200", "travel_speed": "450", "initial_layer_speed": "45", "initial_layer_infill_speed": "70",
        "default_acceleration": "10000", "outer_wall_acceleration": "5000", "inner_wall_acceleration": "8000",
        "sparse_infill_acceleration": "10000", "internal_solid_infill_acceleration": "8000",
        "top_surface_acceleration": "3000", "travel_acceleration": "10000", "initial_layer_acceleration": "1500",
        "default_jerk": "15", "outer_wall_jerk": "10", "inner_wall_jerk": "15", "top_surface_jerk": "10",
        "sparse_infill_line_width": "0.45", "internal_solid_infill_line_width": "0.42",
        "support_threshold_angle": "30", "support_interface_top_layers": "2", "support_interface_spacing": "0.4",
        "support_object_xy_distance": "0.4", "support_speed": "120", "support_interface_speed": "60",
        "tree_support_branch_angle_organic": "45", "dont_filter_internal_bridges": "disabled",
        "ironing_type": "no ironing",
    },
    "Quality": {
        "seam_slope_steps": "20", "scarf_joint_speed": "40", "seam_slope_inner_walls": "1", "wipe_inward": "1",
        "wall_sequence": "inner-outer-inner wall", "wall_generator": "arachne", "precise_outer_wall": "0",  # Orca ignores precise wall with this sequence (and warns)
        "wall_loops": "3", "top_shell_thickness": "1.2", "bottom_shell_thickness": "0.8",
        "sparse_infill_density": "15%", "sparse_infill_pattern": "gyroid",
        "outer_wall_speed": "80", "inner_wall_speed": "150", "small_perimeter_speed": "30%",
        "sparse_infill_speed": "220", "internal_solid_infill_speed": "150", "top_surface_speed": "80",
        "gap_infill_speed": "100", "travel_speed": "400", "initial_layer_speed": "35", "initial_layer_infill_speed": "60",
        "default_acceleration": "6000", "outer_wall_acceleration": "2500", "inner_wall_acceleration": "5000",
        "sparse_infill_acceleration": "8000", "internal_solid_infill_acceleration": "5000",
        "top_surface_acceleration": "2000", "travel_acceleration": "8000", "initial_layer_acceleration": "1000",
        "default_jerk": "9", "outer_wall_jerk": "7", "inner_wall_jerk": "9", "top_surface_jerk": "7",
        "sparse_infill_line_width": "0.42", "internal_solid_infill_line_width": "0.42",
        # denser interface = smoother underside; slower interface lines sit flatter
        "support_threshold_angle": "35", "support_interface_top_layers": "3", "support_interface_spacing": "0.25",
        "support_object_xy_distance": "0.35", "support_speed": "100", "support_interface_speed": "40",
        "tree_support_branch_angle_organic": "40",
        "dont_filter_internal_bridges": "limited",  # less pillowing on curved/slanted tops
        # ironing only the topmost flat surface (all top surfaces costs much more time)
        "ironing_type": "topmost", "ironing_flow": "12%", "ironing_spacing": "0.12", "ironing_speed": "30",
        "ironing_inset": "0.21",
    },
}


def write(kind, name, data, base_id):
    d = os.path.join(OUT, kind)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, name + ".json"), "w") as f:
        json.dump(data, f, indent=4)
    with open(os.path.join(d, name + ".info"), "w") as f:
        f.write(f"sync_info = create\nuser_id = \nsetting_id = \nbase_id = {base_id}\nupdated_time = 0\n")


for lh, (base, sid) in BASE_PROCESS.items():
    for tier, t in TIERS.items():
        name = f"{lh:.2f}mm {tier} @K3 Combo HS"
        p = {"from": "User", "inherits": base, "name": name, "print_settings_id": name,
             "compatible_printers": [PRINTER], "compatible_printers_condition": "", "version": VER,
             "layer_height": f"{lh:.2f}", "initial_layer_print_height": "0.2",
             "line_width": "0.42", "outer_wall_line_width": "0.42", "inner_wall_line_width": "0.45",
             "top_surface_line_width": "0.40", "initial_layer_line_width": "0.50",
             "top_surface_pattern": "monotonicline", "only_one_wall_top": "1",
             "enable_arc_fitting": "1", "accel_to_decel_enable": "1", "accel_to_decel_factor": "50%",
             "enable_overhang_speed": "1", "overhang_1_4_speed": "0", "overhang_2_4_speed": "50",
             "overhang_3_4_speed": "30", "overhang_4_4_speed": "15", "bridge_speed": "30", "internal_bridge_speed": "70",
             "enable_prime_tower": "1", "prime_tower_width": "35", "prime_volume": "20", "prime_tower_brim_width": "5",
             "flush_into_support": "1",
             "support_top_z_distance": support_gap(lh), "support_bottom_z_distance": support_gap(lh),
             **SEAM_COMMON, **SUPPORT_COMMON, **BRIDGE_COMMON, **t}
        # thin layers: shells by thickness keep the same physical skin; very thin layers get gentler first-layer
        write("process", name, p, sid)

# ---------------------------------------------------------------- filament
BASE_FIL = {  # system preset -> setting_id
    "PLA": ("Anycubic PLA @Anycubic Kobra 3 0.4 nozzle", "qw4uL96miCLTNE7b"),
    "PLA+": ("Anycubic PLA+ @Anycubic Kobra 3 0.4 nozzle", "1va1bLu3J0b5GQt3"),
    "PLA HS": ("Anycubic PLA High Speed @Anycubic Kobra 3 0.4 nozzle", "Sio4qE22N2krNjx1"),
    "PLA Matte": ("Anycubic PLA Matte @Anycubic Kobra 3 0.4 nozzle", "kVOaVF3YyfGrXTdW"),
    "PETG": ("Anycubic PETG @Anycubic Kobra 3 0.4 nozzle", "qe2wYLf7CEMjmfxj"),
    "ABS": ("Generic ABS @Anycubic Kobra 3 0.4 nozzle", "W3GiC5YLzxbbjXLY"),
}


PLATES = ("hot_plate_temp", "textured_plate_temp", "eng_plate_temp", "cool_plate_temp",
          "textured_cool_plate_temp", "supertack_plate_temp")


def bed(temp, first):
    # Same temperature whatever plate type is selected (Kobra 3 has one PEI sheet).
    return {k: [str(temp)] for k in PLATES} | {k + "_initial_layer": [str(first)] for k in PLATES}


# support_material_interface_fan_speed: full fan on support interfaces so they don't fuse to the part
PLA_COOL = {"fan_min_speed": ["100"], "fan_max_speed": ["100"], "close_fan_the_first_x_layers": ["1"],
            "support_material_interface_fan_speed": ["100"],
            "overhang_fan_speed": ["100"], "slow_down_layer_time": ["6"], "slow_down_min_speed": ["20"],
            "filament_retraction_length": ["0.8"], "filament_retraction_speed": ["40"]}
PETG_COOL = {"fan_min_speed": ["40"], "fan_max_speed": ["80"], "close_fan_the_first_x_layers": ["3"],
             "support_material_interface_fan_speed": ["100"],  # PETG bonds to its supports; cool it hard
             "overhang_fan_speed": ["100"], "slow_down_layer_time": ["10"], "slow_down_min_speed": ["20"],
             "filament_retraction_length": ["1.2"], "filament_retraction_speed": ["40"]}
ABS_COOL = {"fan_min_speed": ["0"], "fan_max_speed": ["20"], "close_fan_the_first_x_layers": ["3"],
            "support_material_interface_fan_speed": ["60"],  # some cooling, not enough to warp
            "overhang_fan_speed": ["60"], "overhang_fan_threshold": ["50%"], "slow_down_layer_time": ["15"],
            "slow_down_min_speed": ["20"], "filament_retraction_length": ["1.0"], "filament_retraction_speed": ["40"],
            "during_print_exhaust_fan_speed": ["0"], "complete_print_exhaust_fan_speed": ["0"]}

# (vendor, product, base, temp, first temp, range low, range high, bed, bed first, vol mm3/s, flow, extra)
# Temperatures are manufacturer values +5 °C for the hardened steel nozzle, volumetric limits ~10% lower.
FILAMENTS = [
    ("Xtrusion", "PLA Plus", "PLA+", 220, 225, 205, 235, 55, 60, 11, 0.98, PLA_COOL),
    ("Xtrusion", "PLA Matte", "PLA Matte", 225, 230, 210, 240, 55, 60, 9, 1.00, PLA_COOL),
    ("Xtrusion", "PETG Pro", "PETG", 255, 260, 235, 270, 70, 75, 9, 1.00, PETG_COOL),
    ("Xtrusion", "ABS Plus", "ABS", 265, 270, 245, 280, 90, 95, 11, 0.98, ABS_COOL),
    ("Xtrusion", "ABS Premium", "ABS", 240, 250, 225, 260, 85, 90, 13, 0.94,
     ABS_COOL | {"fan_min_speed": ["30"], "fan_max_speed": ["50"]}),
    ("TrustFil", "Pro PLA", "PLA HS", 220, 225, 205, 240, 55, 60, 14, 0.98, PLA_COOL),
    ("TrustFil", "PLA Plus", "PLA+", 220, 225, 205, 240, 55, 60, 11, 0.98, PLA_COOL),
    ("Generic Iran", "PLA", "PLA", 215, 220, 200, 230, 55, 60, 10, 0.98, PLA_COOL),
    ("Generic Iran", "PETG", "PETG", 245, 250, 230, 260, 70, 75, 8, 0.98, PETG_COOL),
    ("Generic Iran", "ABS", "ABS", 255, 260, 235, 270, 90, 95, 10, 0.98, ABS_COOL),
]

# Calibrated pressure advance (Orca "Pressure advance" pattern, Kobra 3 Combo, 0.4 hardened steel nozzle).
# Orca's own PA stays disabled (inherited enable_pressure_advance = 0): the app writes this value into the
# G-code per ACE slot (kobra3/pressure.py), where the user can change it. Uncalibrated filaments keep the
# printer's stock M900 K0.051 from the start G-code.
PRESSURE_ADVANCE = {
    "Generic Iran PLA @K3 Combo HS": 0.04,  # 2026-11-08, 215 °C, sharpest corners 0.032-0.048
}

TYPE = {"PLA": "PLA", "PLA+": "PLA", "PLA HS": "PLA", "PLA Matte": "PLA", "PETG": "PETG", "ABS": "ABS"}

for vendor, prod, b, t, t0, lo, hi, bt, bt0, vol, flow, extra in FILAMENTS:
    base, sid = BASE_FIL[b]
    name = f"{vendor} {prod} @K3 Combo HS"
    f = {"from": "User", "inherits": base, "name": name, "filament_settings_id": [name],
         "compatible_printers": [PRINTER], "compatible_printers_condition": "", "version": VER,
         "filament_vendor": [vendor], "filament_type": [TYPE[b]],
         "nozzle_temperature": [str(t)], "nozzle_temperature_initial_layer": [str(t0)],
         "nozzle_temperature_range_low": [str(lo)], "nozzle_temperature_range_high": [str(hi)],
         "filament_max_volumetric_speed": [str(vol)], "filament_flow_ratio": [f"{flow:.2f}"],
         **bed(bt, bt0), **extra}
    if name in PRESSURE_ADVANCE:
        f["pressure_advance"] = [f"{PRESSURE_ADVANCE[name]:g}"]
    write("filament", name, f, sid)

print("ok")
