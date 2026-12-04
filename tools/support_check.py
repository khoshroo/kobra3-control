"""Check a sliced tools/models/support_test.stl: is everything that needs support really supported?

    python3 tools/support_check.py <file.gcode> [...]

The flat lip must have support with an interface on top; the 30 mm bridge must have none (bridges print
in the air as thick bridges: bridge_no_support). Over both, the first layer must be straight "Bridge"
lines, not concentric "Overhang wall" loops.
Exit code 1 if any file fails. Coordinates match make_test_models.py (model centred on the bed).
"""
import re
import sys

OX = 127.5 - 30  # make_test_models.py centres the 60 mm wide profile
SUPPORTED = {"bridge": False, "lip": True}
REGIONS = {"bridge": (OX + 9.5, OX + 36.5), "lip": (OX + 51.5, OX + 59.5)}  # inner parts, clear of walls
UNDERSIDE = 15.0  # z of the bridge and lip underside


def regions(path):
    """{(layer z, region, feature type): extruded length in mm}"""
    z, typ, x, y, out = 0.0, "", 0.0, 0.0, {}
    for line in open(path, errors="replace"):
        if line.startswith(";Z:"):
            z = float(line[3:])
        elif line.startswith(";TYPE:"):
            typ = line[6:].strip()
        elif line.startswith(("G0", "G1", "G2", "G3")):
            m = dict((k, float(v)) for k, v in re.findall(r"([XYE])(-?[\d.]+)", line))
            nx, ny = m.get("X", x), m.get("Y", y)
            if m.get("E", 0) > 0:
                for name, (a, b) in REGIONS.items():
                    if a <= (x + nx) / 2 <= b:
                        key = (z, name, typ)
                        out[key] = out.get(key, 0) + ((nx - x) ** 2 + (ny - y) ** 2) ** 0.5
            x, y = nx, ny
    return out


def check(path):
    r = regions(path)
    problems = []
    for name in REGIONS:
        below = sorted({z for (z, n, t) in r if n == name and t.startswith("Support") and z < UNDERSIDE})
        if not SUPPORTED[name]:
            if below:
                problems.append(f"{name}: has support, bridges should print in the air")
        elif not below:
            problems.append(f"{name}: no support under it")
        elif (below[-1], name, "Support interface") not in r:
            problems.append(f"{name}: top support layer z={below[-1]} has no interface")
        above = min(z for (z, n, t) in r if n == name and z > UNDERSIDE)
        loops = r.get((above, name, "Overhang wall"), 0)
        lines = r.get((above, name, "Bridge"), 0)
        if lines <= loops:
            problems.append(f"{name}: first layer z={above} is loops ({loops:.0f} mm), not bridge lines ({lines:.0f} mm)")
    return problems


if __name__ == "__main__":
    bad = 0
    for p in sys.argv[1:]:
        problems = check(p)
        bad += bool(problems)
        print(("FAIL " if problems else "ok   ") + p + "".join("\n     " + s for s in problems))
    sys.exit(1 if bad else 0)
