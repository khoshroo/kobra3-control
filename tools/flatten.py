"""Resolve an Orca preset's inherits chain against the 2.4.2 system profiles + user dir."""
import json, os, sys, glob
SYS = sys.argv[1]   # .../share/OrcaSlicer/profiles
USER = sys.argv[2]  # .../user/default
idx = {}
for p in glob.glob(f"{SYS}/*/*/*.json") + glob.glob(f"{USER}/*/*.json"):
    try: d = json.load(open(p))
    except Exception: continue
    if isinstance(d, dict) and "name" in d: idx.setdefault(d["name"], p)
def resolve(name_or_path):
    d = json.load(open(name_or_path if os.path.exists(name_or_path) else idx[name_or_path]))
    base = resolve(d["inherits"]) if d.get("inherits") else {}
    base.update(d); return base
def flat(src, typ, out):
    d = resolve(src); d.pop("inherits", None); d["type"] = typ; d["from"] = "system"; d["instantiation"] = "true"
    json.dump(d, open(out, "w"), indent=1)
if __name__ == "__main__":
    flat(sys.argv[3], sys.argv[4], sys.argv[5])
