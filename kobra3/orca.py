"""Installing the project's OrcaSlicer profiles, and exporting edited ones back into the project.

The project folder ``profiles/{machine,process,filament}`` is the source of truth. Each preset is
a pair of files exactly as Orca stores user presets: ``<name>.json`` (settings, inheriting a system
preset) and ``<name>.info`` (sync metadata, ``base_id`` = the parent's setting_id).

Install never deletes anything: it backs up the whole Orca ``user`` folder to a tar.gz first, then
copies the project's presets over same-named files only.
"""
from __future__ import annotations

import json
import tarfile
import time
from dataclasses import dataclass
from pathlib import Path

from .config import DATA_DIR

PROJECT_ROOT = Path(__file__).resolve().parent.parent
# A git checkout keeps its profiles in the repo; an installed copy keeps them in the user's data
# folder (seeded by install.sh) so they survive reinstalling or uninstalling the app.
PROFILES_DIR = PROJECT_ROOT / "profiles" if (PROJECT_ROOT / ".git").exists() else DATA_DIR / "profiles"
KINDS = ("machine", "process", "filament")
# Presets that belong to this project: everything for the Kobra 3 Combo HS setup.
OWN_MARKERS = ("@K3 Combo HS", "@Kobra 3 Combo HS", "Kobra 3 Combo ACE Pro")

ORCA_LOCATIONS = [
    ("Flatpak", "~/.var/app/com.orcaslicer.OrcaSlicer/config/OrcaSlicer"),
    ("Flatpak قدیمی", "~/.var/app/io.github.softfever.OrcaSlicer/config/OrcaSlicer"),
    ("AppImage یا deb", "~/.config/OrcaSlicer"),
]


@dataclass
class OrcaInstall:
    label: str
    root: Path

    @property
    def user_dir(self) -> Path:
        return self.root / "user" / "default"

    def count(self) -> dict[str, int]:
        return {k: len(list((self.user_dir / k).glob("*.json"))) for k in KINDS}


def find_installs() -> list[OrcaInstall]:
    """Orca data folders that exist on this computer (Orca must have been started once)."""
    out = []
    for label, path in ORCA_LOCATIONS:
        root = Path(path).expanduser()
        if (root / "OrcaSlicer.conf").exists() or (root / "user").exists():
            out.append(OrcaInstall(label, root))
    return out


def project_presets() -> dict[str, list[Path]]:
    return {k: sorted((PROFILES_DIR / k).glob("*.json")) for k in KINDS}


def is_own(name: str) -> bool:
    return any(m in name for m in OWN_MARKERS)


def backup(inst: OrcaInstall) -> Path:
    """tar.gz of the Orca 'user' folder in ~/.local/share/kobra3-control/backups/."""
    dest = DATA_DIR / "backups"
    dest.mkdir(parents=True, exist_ok=True)
    out = dest / f"orca-user-{time.strftime('%Y%m%d-%H%M%S')}.tar.gz"
    with tarfile.open(out, "w:gz") as t:
        t.add(inst.root / "user", arcname="user")
    return out


def install(inst: OrcaInstall, bridge_port: int = 7126) -> tuple[int, Path]:
    """Copy all project presets into Orca. Returns (number of presets, backup path)."""
    bk = backup(inst)
    n = 0
    for kind, files in project_presets().items():
        dst = inst.user_dir / kind
        dst.mkdir(parents=True, exist_ok=True)
        for js in files:
            # the machine preset points Orca's "send" at this computer's bridge
            data = _installed_form(kind, json.loads(js.read_text()), bridge_port)
            (dst / js.name).write_text(json.dumps(data, indent=4, ensure_ascii=False))
            info = js.with_suffix(".info")
            if info.exists():
                (dst / info.name).write_text(info.read_text())
            n += 1
    return n, bk


def _installed_form(kind: str, data: dict, bridge_port: int) -> dict:
    if kind == "machine":
        data = dict(data, host_type="octoprint", print_host=f"127.0.0.1:{bridge_port}")
    return data


def stale(inst: OrcaInstall, bridge_port: int = 7126) -> list[str]:
    """Project presets that are missing in Orca or differ from the installed copy (by content, not count)."""
    out = []
    for kind, files in project_presets().items():
        for js in files:
            dst = inst.user_dir / kind / js.name
            try:
                same = json.loads(dst.read_text()) == _installed_form(kind, json.loads(js.read_text()), bridge_port)
            except (OSError, ValueError):
                same = False
            if not same:
                out.append(js.stem)
    return out


def export(inst: OrcaInstall, include_all: bool = False) -> list[str]:
    """Copy this project's presets (or all user presets with include_all) from Orca into the project.

    Use after editing profiles inside OrcaSlicer so the changes are kept in the project.
    """
    copied = []
    for kind in KINDS:
        for js in sorted((inst.user_dir / kind).glob("*.json")):
            name = js.stem
            if not include_all and not is_own(name):
                continue
            dst = PROFILES_DIR / kind
            dst.mkdir(parents=True, exist_ok=True)
            (dst / js.name).write_text(js.read_text())
            info = js.with_suffix(".info")
            if info.exists():
                (dst / info.name).write_text(info.read_text())
            copied.append(f"{kind}/{name}")
    return copied


def orca_running() -> bool:
    for p in Path("/proc").glob("[0-9]*/comm"):  # process names, not command lines
        try:
            if p.read_text().strip() in ("orca-slicer", "OrcaSlicer"):
                return True
        except OSError:
            continue
    return False
