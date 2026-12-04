"""Write the calibration/test models in tools/models/ (binary STL).

    python3 tools/make_test_models.py

support_test.stl — 60 × 20 × 19 mm, one solid piece, side view (X right, Z up):

        ____________________________          z 19
       |                            |___      beam 4 mm thick
       |    ________________   _____    |     z 15
       |   |    bridge      | /   lip   |     14 mm flat lip needs support
       |   |   30 mm span   |/          |
       |___|                |  45° wall
      x0   8               38  46       60

- the 30 mm bridge is shorter than max_bridge_length (50 mm): it prints in the air as a thick bridge;
- the lip is a flat overhang: supports must hold it and come off cleanly;
- the right leg's slope is 45°, which should print without support.
Print it with supports on to judge removal and the underside.
"""
import struct
from pathlib import Path

OUT = Path(__file__).resolve().parent / "models"
DEPTH = 20.0
# profile in XZ, counter-clockwise
PROFILE = [(0, 0), (8, 0), (8, 15), (38, 15), (38, 0), (46, 0), (46, 11), (50, 15), (60, 15), (60, 19), (0, 19)]


def _area(poly):
    return sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1])) / 2


def _inside(p, a, b, c):
    def s(p1, p2, p3):
        return (p1[0] - p3[0]) * (p2[1] - p3[1]) - (p2[0] - p3[0]) * (p1[1] - p3[1])
    d1, d2, d3 = s(p, a, b), s(p, b, c), s(p, c, a)
    return not ((d1 < 0 or d2 < 0 or d3 < 0) and (d1 > 0 or d2 > 0 or d3 > 0))


def earclip(poly):
    """Triangulate a simple CCW polygon -> list of index triples."""
    idx = list(range(len(poly)))
    tris = []
    while len(idx) > 3:
        for k in range(len(idx)):
            i, j, m = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            a, b, c = poly[i], poly[j], poly[m]
            if (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) <= 0:
                continue  # reflex or flat
            if any(_inside(poly[o], a, b, c) for o in idx if o not in (i, j, m)):
                continue
            tris.append((i, j, m))
            idx.pop(k)
            break
        else:
            raise ValueError("cannot triangulate")
    tris.append(tuple(idx))
    return tris


def prism(profile, depth):
    """Extrude an XZ profile along Y -> triangles ((x,y,z) * 3), outward facing."""
    assert _area(profile) > 0
    # centred on the 255 mm bed: the Kobra 3 excludes a 2 mm border, and the Orca CLI keeps file coordinates
    w = max(x for x, _ in profile)
    ox, oy = 127.5 - w / 2, 127.5 - depth / 2
    front = [(x + ox, oy, z) for x, z in profile]
    back = [(x + ox, oy + depth, z) for x, z in profile]
    tris = []
    # a CCW profile in XZ, seen from -Y (the front), turns clockwise in X-Y-Z right-handed terms
    for i, j, k in earclip(profile):
        tris.append((front[i], front[j], front[k]))  # y=0 face, normal -Y
        tris.append((back[i], back[k], back[j]))     # y=depth face, normal +Y
    n = len(profile)
    for i in range(n):
        a, b = i, (i + 1) % n
        tris.append((front[a], back[b], front[b]))
        tris.append((front[a], back[a], back[b]))
    return tris


def _normal(t):
    (ax, ay, az), (bx, by, bz), (cx, cy, cz) = t
    ux, uy, uz, vx, vy, vz = bx - ax, by - ay, bz - az, cx - ax, cy - ay, cz - az
    nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
    ln = (nx * nx + ny * ny + nz * nz) ** 0.5 or 1
    return nx / ln, ny / ln, nz / ln


def write_stl(path, tris, name):
    with open(path, "wb") as f:
        f.write(name.encode().ljust(80, b"\0"))
        f.write(struct.pack("<I", len(tris)))
        for t in tris:
            f.write(struct.pack("<3f", *_normal(t)))
            for v in t:
                f.write(struct.pack("<3f", *v))
            f.write(b"\0\0")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    tris = prism(PROFILE, DEPTH)
    write_stl(OUT / "support_test.stl", tris, "kobra3-control support test")
    print(f"wrote {OUT / 'support_test.stl'} ({len(tris)} triangles)")
