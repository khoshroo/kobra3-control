"""Command line entry point: ``python -m kobra3 <command>``.

Commands:
  gui                      open the control app (default)
  bridge [--port N]        run the OrcaSlicer bridge (normally a systemd user service)
  discover                 find printers on the local network and remember the first one
  status                   print the printer's current state as JSON
  profiles list            show Orca installs and the project's presets
  profiles install         back up Orca's user presets, then install the project's presets
  profiles export [--all]  copy presets edited in Orca back into the project's profiles/ folder
"""
from __future__ import annotations

import argparse
import json
import sys


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="kobra3", description="Anycubic Kobra 3 LAN control")
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("gui")
    b = sub.add_parser("bridge")
    b.add_argument("--port", type=int)
    sub.add_parser("discover")
    sub.add_parser("status")
    p = sub.add_parser("profiles")
    p.add_argument("action", choices=["list", "install", "export"])
    p.add_argument("--all", action="store_true", help="export: include every user preset, not just this project's")
    args = ap.parse_args(argv)

    if args.cmd in (None, "gui"):
        from .gui.app import run
        return run()

    if args.cmd == "bridge":
        from .bridge import serve
        serve(args.port)
        return 0

    from . import config
    if args.cmd == "discover":
        from .discovery import discover
        cfg = config.load()
        found = discover(cfg.get("printer_ip") or None)
        for pr in found:
            print(f"{pr.ip}\t{pr.name}\t{pr.model}\t{pr.serial}\t{pr.mode}")
        if found:
            config.remember_printer(cfg, found[0])
        return 0 if found else 1

    if args.cmd == "status":
        from .lan import KobraLan
        from .printing import resolve_printer_ip
        with KobraLan(resolve_printer_ip()) as k:
            print(json.dumps({"info": k.printer_info(), "ace": k.ace()}, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "profiles":
        from . import orca
        installs = orca.find_installs()
        if args.action == "list":
            for kind, files in orca.project_presets().items():
                print(f"project {kind}: {len(files)}")
            for inst in installs:
                print(f"{inst.label}: {inst.root} {inst.count()}")
            return 0
        if not installs:
            print("OrcaSlicer not found (start it once so it creates its settings folder)", file=sys.stderr)
            return 1
        if orca.orca_running():
            print("warning: OrcaSlicer is running; restart it afterwards to see the changes", file=sys.stderr)
        for inst in installs:
            if args.action == "install":
                n, bk = orca.install(inst, config.load()["bridge_port"])
                print(f"{inst.label}: installed {n} presets (backup: {bk})")
            else:
                done = orca.export(inst, include_all=args.all)
                print(f"{inst.label}: exported {len(done)} presets into {orca.PROFILES_DIR}")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
