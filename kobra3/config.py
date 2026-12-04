"""User settings, stored as JSON in ~/.config/kobra3-control/config.json."""
from __future__ import annotations

import json
import os
from pathlib import Path

CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "kobra3-control"
DATA_DIR = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "kobra3-control"
CONFIG_FILE = CONFIG_DIR / "config.json"

DEFAULTS = {
    "printer_ip": "",        # last known address; refreshed automatically if the printer moves
    "printer_serial": "",    # the printer's "cn"; used to find it again after a DHCP change
    "printer_name": "",
    "bridge_port": 7126,     # OrcaSlicer's print host points at 127.0.0.1:<bridge_port>
    "auto_leveling": True,   # bed leveling before every print started by this app/bridge
    "ace_presets": {},       # {"<slot 0-3>": Orca filament preset} chosen in the ACE tab (orca_sync)
    "ace_pa": {},            # {"<slot 0-3>": {"preset", "value"}} pressure advance typed in the ACE tab (pressure)
}


def load() -> dict:
    cfg = dict(DEFAULTS)
    try:
        cfg.update(json.loads(CONFIG_FILE.read_text()))
    except (OSError, ValueError):
        pass
    if os.environ.get("KOBRA_IP"):  # legacy/override
        cfg["printer_ip"] = os.environ["KOBRA_IP"]
    return cfg


def save(cfg: dict) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    tmp = CONFIG_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(cfg, indent=2, ensure_ascii=False))
    tmp.replace(CONFIG_FILE)


def remember_printer(cfg: dict, printer) -> dict:
    cfg.update(printer_ip=printer.ip, printer_serial=printer.serial, printer_name=printer.name)
    save(cfg)
    return cfg
