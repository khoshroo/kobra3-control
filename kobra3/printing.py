"""High-level "send this file and print it" used by both the GUI and the OrcaSlicer bridge."""
from __future__ import annotations

import hashlib

from . import config, pressure
from .discovery import find_printer
from .gcode import ace_mapping, used_filaments
from .gcode_live import remember_job
from .lan import KobraLan, LanError, upload_file


def resolve_printer_ip(cfg: dict | None = None) -> str:
    """Current IP of the configured printer, rediscovering it (by serial) if it moved."""
    cfg = cfg or config.load()
    p = find_printer(cfg.get("printer_ip"), cfg.get("printer_serial"))
    if not p:
        raise LanError("printer not found on the network")
    if p.ip != cfg.get("printer_ip") or p.serial != cfg.get("printer_serial"):
        config.remember_printer(cfg, p)
    return p.ip


def send_and_print(filename: str, data: bytes, mapping: list[dict] | None = None,
                   cfg: dict | None = None, progress=None) -> list[dict]:
    """Check the printer is idle, upload, then start the print with an ACE slot mapping.

    ``mapping`` defaults to :func:`kobra3.gcode.ace_mapping` (automatic). Returns the mapping used.
    ``progress`` is an optional callable(str) for status text.
    """
    cfg = cfg or config.load()
    say = progress or (lambda _m: None)
    ip = resolve_printer_ip(cfg)
    with KobraLan(ip) as k:
        say("checking")
        state = k.status()
        if state != "free":
            raise LanError(f"printer is busy (state: {state})")
        slots = k.ace().get("slots", [])
        if mapping is None:
            mapping = ace_mapping(used_filaments(data), slots)
        # each slot's pressure advance from the ACE tab (fresh config: the GUI's copy may be old)
        data = pressure.apply(data, pressure.values_for(mapping, slots))
        say("uploading")
        remote = upload_file(ip, filename, data)
        say("starting")
        k.start_print(remote, len(data), hashlib.md5(data).hexdigest(), mapping,
                      auto_leveling=cfg.get("auto_leveling", True))
    remember_job(remote, data)  # lets the status page follow this print line by line
    return mapping


def print_stored_file(filename: str, size: int, mapping: list[dict], cfg: dict | None = None) -> None:
    """Start a file that is already on the printer's storage."""
    cfg = cfg or config.load()
    ip = resolve_printer_ip(cfg)
    with KobraLan(ip) as k:
        state = k.status()
        if state != "free":
            raise LanError(f"printer is busy (state: {state})")
        k.start_print(filename, size, hashlib.md5(filename.encode()).hexdigest(), mapping,
                      auto_leveling=cfg.get("auto_leveling", True))
