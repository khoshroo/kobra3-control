# Kobra 3 Control

**Print from OrcaSlicer on Linux to an Anycubic Kobra 3 Combo, multi-colour with the ACE Pro, over your local network.**

[![tests](https://github.com/khoshroo/kobra3-control/actions/workflows/tests.yml/badge.svg)](https://github.com/khoshroo/kobra3-control/actions/workflows/tests.yml)
[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)

[فارسی](README.fa.md) · [Protocol notes](docs/protocol.md) · [Profiles](docs/profiles.md) · [Developer guide](AGENTS.md)

Anycubic Slicer Next does not run on many Linux distributions, and OrcaSlicer cannot print directly to a
Kobra 3 on stock firmware. This project fills the gap. It is a desktop app, a small local bridge and a set of
tuned OrcaSlicer presets. Together they let Orca's **Upload and Print** button start the job on the printer,
with every colour mapped to the right ACE Pro slot. No cloud and no Anycubic account are needed.

> [!IMPORTANT]
> **The user interface is in Persian (right-to-left).** The OrcaSlicer bridge, the presets, the installer
> and the command line work the same for everyone. All UI text lives in [`kobra3/gui/strings.py`](kobra3/gui/strings.py),
> so translations are welcome.

| ACE Pro slots | OrcaSlicer bridge |
|---|---|
| ![ACE Pro tab](docs/screenshots/ace.png) | ![Settings tab with the OrcaSlicer bridge](docs/screenshots/settings.png) |
| **OrcaSlicer presets** | **G-code reference** |
| ![Orca profiles tab](docs/screenshots/orca-profiles.png) | ![G-code reference tab](docs/screenshots/gcode-guide.png) |

## Features

- **Direct printing from OrcaSlicer.** The bridge offers an OctoPrint-compatible API on `127.0.0.1:7126`.
  Orca's *Upload and Print* uploads the file, starts it and maps each colour to an ACE slot.
- **ACE Pro → Orca.** One click puts the loaded slots into Orca as filaments 1…n. Each one gets the slot's
  colour, a matching preset and a flush-volume matrix from Orca's own formula.
- **Pressure advance per slot.** Each ACE slot can have its own value. It is inserted after every tool
  change when a file is sent.
- **30 OrcaSlicer presets.** For a 0.4 mm hardened-steel nozzle: 15 process presets (5 layer heights ×
  Fast / Balanced / Quality) and 14 filament presets. These include Anycubic filaments and the Iranian brands
  Xtrusion and Trustfil. Sources and reasoning are in [docs/profiles.md](docs/profiles.md).
- **Printer status and control.** Temperatures, progress, layer and time left. Pause, resume and cancel, the
  light, and the files on the printer.
- **Live G-code panel.** Shows the line being printed and its neighbours, each explained in plain language.
  The position is an estimate; see [Limitations](#limitations).
- **G-code reference.** Every command the published Kobra 3 firmware registers, and whether it runs from a
  print file ([docs/gcode.md](docs/gcode.md), in Persian).
- **Automatic discovery.** Finds the printer on the local network and finds it again by serial number when
  its IP changes.
- **Safe installer.** Per user, no root. It backs up OrcaSlicer's presets before touching them and keeps
  your presets and settings on update and uninstall.

## Requirements

- An **Anycubic Kobra 3 Combo** with **ACE Pro**, on **stock firmware** with **LAN Mode** turned on in the
  printer's network settings. The printer and the computer must be on the same network.
- Linux with Python 3.11 or newer. It is developed and used on Debian. Any distribution with Python and Qt 6
  libraries should work.
- [OrcaSlicer](https://github.com/SoftFever/OrcaSlicer) 2.x (Flatpak, AppImage or native), opened at least
  once so that its config folder exists.

## Install

```bash
sudo apt install git python3 python3-venv libxcb-cursor0   # Debian/Ubuntu; use your distro's equivalents
git clone https://github.com/khoshroo/kobra3-control.git
cd kobra3-control
./install.sh
```

The installer:

1. copies the app to `~/.local/share/kobra3-control` and adds a menu entry;
2. installs the bridge as the systemd user service `kobra3-bridge.service`;
3. finds the printer on the network and saves its address;
4. backs up OrcaSlicer's `user/` folder, then installs the presets.

| Option | Effect |
|---|---|
| `--no-profiles` | don't touch OrcaSlicer presets |
| `--no-service` | don't install the bridge service |
| `--no-desktop` | don't add a menu entry |

To update, pull and run `./install.sh` again. `./uninstall.sh` removes the app but keeps presets, backups and
settings. `./uninstall.sh --purge` removes everything.

## Printing from OrcaSlicer

1. Select the printer preset **Anycubic Kobra 3 Combo ACE Pro 0.4 nozzle** and a `@K3 Combo HS` process preset.
2. Optional: close Orca, open the app's **ACE Pro** tab, pick a preset per slot and press
   **«فرستادن فیلامنت‌ها به Orca»** (*send filaments to Orca*). Then reopen Orca.
3. Slice and press **Upload and Print**.

> [!WARNING]
> **Never use plain "Upload".** On stock firmware an uploaded file that is not started leaves the printer
> stuck on *downloading files* until you power-cycle it. The bridge refuses upload-only requests for this
> reason.

## Command line

```bash
kobra3-control                      # the GUI
kobra3-control discover             # find printers on the local network
kobra3-control status               # printer status as JSON
kobra3-control profiles list|install|export
kobra3-control ace-to-orca --dry-run
```

From a checkout, use `.venv/bin/python -m kobra3 <command>` instead.

## Limitations

- Tested on **one** Kobra 3 Combo + ACE Pro with firmware **2.4.6.7**. Other firmware versions may behave differently.
- Pause, resume, cancel, light and file delete follow the protocol but have **not been verified on a real
  printer** yet. They are marked in the app and in [docs/protocol.md](docs/protocol.md).
- The firmware reports only the current layer, not the current line. The live G-code panel places the
  layer exactly and estimates the position inside it by time.
- Stock firmware has no network command for raw G-code (no terminal). G-code reaches the printer only inside
  a print file.

## Contributing

Bug reports and pull requests are welcome. Please read [CONTRIBUTING.md](CONTRIBUTING.md) first, especially the
safety rules: some commands move or heat a real machine.

## Disclaimer

This is an **unofficial** project. It is not affiliated with, endorsed by or supported by Anycubic.
"Anycubic", "Kobra" and "ACE Pro" are trademarks of their owners. You use this software at your own risk.
It talks to a machine that heats up and moves, so stay near your printer.

## License

[GNU General Public License v3.0](LICENSE). The bundled Vazirmatn fonts are under the SIL Open Font License
([assets/fonts/OFL.txt](assets/fonts/OFL.txt)).
