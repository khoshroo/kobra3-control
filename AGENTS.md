# AGENTS.md — working on Kobra 3 Control

Guide for AI agents and developers. User-facing guides: [README.md](README.md) (English) and [README.fa.md](README.fa.md) (Persian, the full user guide).
Read this whole file before changing anything; it lists the rules that keep the printer and the
user's OrcaSlicer setup safe.

## What this project is

A per-user Linux app for an **Anycubic Kobra 3 Combo + ACE Pro on stock firmware in LAN mode**:

1. **GUI** (`kobra3/gui/`, PySide6, Persian, right-to-left, Vazirmatn font): status, ACE slots,
   files on the printer, send & print, OrcaSlicer profile management, a Persian G-code reference
   and tutorial, settings.
2. **Bridge** (`kobra3/bridge.py`): an OctoPrint-compatible HTTP API on `127.0.0.1:7126`, so that
   OrcaSlicer's "Upload and Print" uploads and starts the job with ACE slot mapping. Runs as the
   systemd user service `kobra3-bridge.service`.
3. **Profiles** (`profiles/`): OrcaSlicer user presets (1 machine, 15 process, 14 filament) for a
   0.4 mm hardened-steel nozzle, including Iranian filament brands. See `docs/profiles.md`.
4. **Installer** (`install.sh` / `uninstall.sh`): installs everything for the current user on any
   Linux machine and never loses profiles.

## Layout

```
kobra3/
  lan.py         printer protocol: /info, /ctrl handshake (AES), upload, MQTT/TLS client, commands
  discovery.py   find printers: parallel probe of local subnets on TCP 18910 (/info)
  gcode.py       which filaments a .gcode/.gcode.3mf uses; automatic & manual ACE slot mapping
  gcode_live.py  Persian explanation of each G-code line; estimate the current line (layer + time); job copies
  printing.py    send_and_print(): check idle -> per-slot pressure advance -> upload -> start with mapping
  pressure.py    pressure advance per ACE slot (ACE tab input, preset default); inserted after every T<n>
  bridge.py      OctoPrint-compatible API + status page for Orca's Device tab
  orca.py        find Orca data dirs; install presets (with backup); export edited presets back
  orca_sync.py   ACE slots -> Orca's remembered filament list (OrcaSlicer.conf), flush matrix; Orca must be closed
  config.py      ~/.config/kobra3-control/config.json (printer ip/serial, bridge port, auto leveling)
  gcode_ref.py   G-code reference data (Persian): every firmware command, what runs from a file, tutorial
  __main__.py    CLI: gui | bridge | discover | status | profiles list|install|export | ace-to-orca
  gui/
    app.py           QApplication setup (RTL, fonts, stylesheet)
    main_window.py   header + tabs, wires worker signals to pages
    worker.py        QThread worker owning the MQTT connection; command names documented at top
    strings.py       ALL user-visible text (Persian) + Jalali date, durations, error translation
    theme.py         stylesheet, fonts (Vazirmatn FD = Persian digits, Vazirmatn = Latin digits)
    widgets.py       label()/button()/card()/Swatch, ltr() bidi isolation, dialogs
    pages/           one module per tab: status (+ live.py G-code panel), ace, files, send, profiles, gcode,
                     settings, mapping(dialog)
profiles/{machine,process,filament}/   <name>.json + <name>.info pairs, exactly as Orca stores them
tools/
  gen_presets.py   generates the "@K3 Combo HS" process + brand filament presets from tables
  gen_gcode_doc.py writes docs/gcode.md from kobra3/gcode_ref.py (--check: is it current?)
  flatten.py       resolves "inherits" chains (needs Orca 2.4 JSON system profiles) for CLI slicing
  slice_test.sh    slices a model with every preset via the Orca CLI; prints time/grams/result (SUPPORT=1)
  make_test_models.py  writes tools/models/support_test.stl (bridge + flat lip + 45° wall)
  support_check.py     checks a sliced support_test: supports + interface under bridge and lip
  screenshot.py    renders every GUI tab to PNG, connected to the real printer (offscreen)
tests/             pytest: gcode mapping, profile rules, Persian strings/Jalali, bridge HTTP
packaging/         systemd unit + .desktop templates (@APP@/@VENV@/@BIN@ filled by install.sh)
assets/            app icon, bundled fonts (OFL licensed, see assets/fonts/OFL.txt)
docs/              protocol.md, profiles.md, gcode.md (generated), ui-text.md
```

## Commands

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt pytest   # dev environment
.venv/bin/python -m pytest -q                                   # always run after any change
.venv/bin/python -m kobra3 gui                                  # run from the checkout
.venv/bin/python -m kobra3 discover | status | profiles list
QT_QPA_PLATFORM=offscreen .venv/bin/python tools/screenshot.py /tmp/shots   # then look at the PNGs
tools/slice_test.sh                                             # real Orca CLI slicing of all presets
```

## Safety rules (do not break these)

1. **Never upload a file to the printer without starting it.** On stock firmware an upload puts the
   printer on "downloading files" until a print-start command arrives; the only way out is a power
   cycle. `printing.send_and_print()` does both; the bridge refuses upload-only (HTTP 409).
2. **Commands that move or heat the printer, or start/stop prints, are tested only with the user
   present at the printer and with their explicit OK.** Read-only queries (status, info, ACE,
   file list) are safe to run any time.
3. **Unverified commands are marked** in `lan.py` docstrings and in `docs/protocol.md`. When you
   verify one on the real printer, update both. Don't guess new payloads and send them unasked.
4. **Profiles are never lost:** `orca.install()` backs up Orca's whole `user/` folder first and only
   writes same-named files; `install.sh` backs up `profiles/` and copies with `cp -u`;
   `uninstall.sh` keeps profiles/backups/settings unless `--purge`. Keep it that way.
5. The installed launcher uses `python -P` so it never imports code from the current directory
   (without it, running from inside a checkout used the checkout's package and wrote profiles into it).

## Where profiles live

- In a **git checkout**: `profiles/` in the repo (detected by `.git`).
- In an **installed copy**: `~/.local/share/kobra3-control/profiles` (seeded/updated by `install.sh`).
  `kobra3.orca.PROFILES_DIR` resolves this; always use it.

## Adding or editing a profile

- **Brand filament** (the usual case): add a row to `FILAMENTS` in `tools/gen_presets.py`
  (vendor, product, base, temp, first-layer temp, range low/high, bed, bed first layer, max
  volumetric mm³/s, flow ratio, cooling dict). Use the maker's published settings, +5 °C for the
  hardened-steel nozzle, ~10% lower volumetric speed; keep retraction ≤1.2 mm (direct drive).
  Then: `python3 tools/gen_presets.py profiles && .venv/bin/python -m pytest -q && tools/slice_test.sh`.
  Document the source in `docs/profiles.md`.
- **Process tiers / seam / support / bridge settings**: edit `TIERS`, `SEAM_COMMON`, `SUPPORT_COMMON`,
  `BRIDGE_COMMON` in `gen_presets.py`, regenerate. Support Z gaps must be whole layers (Orca rounds them
  for Organic and with a prime tower; tests enforce it). Check supports with
  `SUPPORT=1 ARRANGE=0 tools/slice_test.sh profiles /tmp/x tools/models/support_test.stl`, then
  `python3 tools/support_check.py /tmp/x/*/*.gcode` (lip supported with an interface, bridge unsupported, first
  layer over both straight bridge lines?). "It sliced" is not enough: a first version printed the supported
  lip as loops (`extra_perimeters_on_overhangs=1`), found only in a real print. Bridges are thick and never
  supported (`thick_bridges=1` + `bridge_no_support=1`; thick bridges fuse to tree supports, Orca #16011).
  `ONLY="<process>|<filament>"` slices one pair.
- **Machine preset or the "Anycubic … @Kobra 3 Combo HS 0.4" filaments**: hand-edited JSON.
- Rules enforced by `tests/test_profiles.py`: name == file name; `from: User`; has `inherits` and a
  `.info` with `base_id`; `compatible_printers` contains the Combo machine preset; every filament
  sets bed temperature for **all six plate types** (otherwise Orca falls back to the parent, e.g. a
  35 °C cool-plate bed); nozzle temps inside the declared range; 3 tiers per layer height;
  machine `retraction_distances_when_cut` is not 0 (Orca 2.5 rejects it).
- `.info` `base_id` = the inherited system preset's `setting_id` (see the table in
  `tools/gen_presets.py` for the Kobra 3 bases).
- To get presets edited in Orca back into the project: `python -m kobra3 profiles export` from the
  checkout (or the GUI button in an installed copy).

## GUI conventions

- **All text goes in `gui/strings.py`**, in natural everyday Persian, not literal translation.
  Follow `docs/ui-text.md`. Error messages from lower layers are English; map them to Persian in
  `strings.ERRORS` / `error_text()`.
- The app is right-to-left. Use `widgets.label()` (adds an RLM so lines starting with Latin words
  stay RTL) and wrap Latin fragments (file names, paths, IPs) in `widgets.ltr()`.
- Numbers in UI text show as Persian digits (font "Vazirmatn FD"). Text that must stay exactly as
  typed (file names, IP field) uses the Latin-digit font: `theme.latin_font()` or the widget
  property `latin=True`.
- Dates are shown in the Persian calendar (`strings.date_time()`).
- Network work never runs on the GUI thread: add a command to `gui/worker.py` (`_on_command`) and a
  `sig_*` signal for results; pages call `worker.command.emit(name, arg)`.
- New tab: create `gui/pages/<name>.py` with a QWidget, add it in `main_window.py`, add strings.
- After GUI changes, run `tools/screenshot.py` and look at every PNG (RTL/bidi mistakes are only
  visible there).

## Live G-code panel (status page)

The firmware reports only `curr_layer` (+1 at every `;LAYER_CHANGE` line), whole-number `progress` and
minutes; no line or byte position (checked: `info` reports and every MQTT push during a print). So
`gcode_live.Follower` puts the layer boundary exactly and moves inside the layer by time: per-line seconds
from our own estimate (length / feed rate), scaled by a ratio that starts at Orca's estimate / ours and is
re-learnt from each layer seen start-to-end (median of the last 5; pauses don't count). The UI says it is
an estimate. The file comes from `DATA_DIR/jobs` (`printing.send_and_print` keeps the last 8 sent files),
else an OrcaSlicer temp slice matching the "_12m33s" time in the name and the layer count, else the user
picks it. Explanations: `gcode_live.step()`; keep coordinates inside `ltr()` (RTL text reorders them) and
avoid brackets next to numbers. `gui/pages/live.py` draws rows with its own `OneLine` delegate: Qt's
default draws unwrapped cells left-to-right, which reverses the Persian sentence.

## ACE -> Orca filament sync

`kobra3/orca_sync.py` (GUI: ACE tab button; CLI: `python -m kobra3 ace-to-orca [--dry-run]`).
Loaded slots become Orca filaments 1..n in slot order, with the slot colour and a preset per slot
(user choice in config `ace_presets`, else `DEFAULT_PRESETS` per material). It edits the Combo
printer's entry in `OrcaSlicer.conf` → `orca_presets` (`filament`, `filament_01`…, comma-separated
`filament_colors`, `flush_volumes_matrix` n×n `|`-joined), format taken from Orca 2.5
`PresetBundle::export_selections/load_selections`. Orca rewrites the file when it exits, so `sync()`
refuses while Orca runs, and it backs the file up first. Flush volumes use Orca's colour formula
(`FlushVolCalc.cpp`). If a future Orca changes these keys, re-read those functions.

## Pressure advance per slot

`kobra3/pressure.py`. The ACE tab has a value per slot (config `ace_pa`: `{"<slot>": {"preset", "value"}}`,
dropped when the slot's preset changes). Default: the preset's `pressure_advance` (calibrated values in
`PRESSURE_ADVANCE` in `tools/gen_presets.py`; Orca's own `enable_pressure_advance` stays 0 so Orca writes
nothing), else the printer's stock 0.051 (`M900 K0.051` in the start G-code). `send_and_print()` inserts
`SET_PRESSURE_ADVANCE ADVANCE=<v>` after every `T<n>` using the print's ACE mapping (no tool change: after the
first `M900`, else before the first layer). The firmware runs it from a file (whitelist) and applies it
(`kinematics_extruder.go`). A later value in the file wins (calibration patterns). Files already on the
printer and `.gcode.3mf` are not changed.

## G-code reference

`kobra3/gcode_ref.py` is the single source for the «راهنمای G-code» tab and `docs/gcode.md`.

- The command list comes from Anycubic's published host firmware
  ([ANYCUBIC-3D/Kobra3](https://github.com/ANYCUBIC-3D/Kobra3), `klipper-go/project`, commit 91d9771).
  `FIRMWARE_COMMANDS` is what it registers; `tests/test_gcode_ref.py` checks every entry against it and
  that every firmware command is covered. If Anycubic publishes newer source, re-grep
  `Register_command\|Register_mux_command` there and update the set.
- **What runs from a print file** (`extras_virtual_sdcard.go`): a line runs only if its first letter is
  M, G or T (a plain first-letter test, so `TURN_OFF_HEATERS` runs too) or it starts with one of
  `FILE_WHITELIST`; everything else is skipped silently. `GCode.in_file` derives this; don't hand-write
  "runs / doesn't run" in notes.
- Tool changes (`T<n>`) and the ACE are handled by Anycubic's closed part, not in the published code.
- Edit entries or `TUTORIAL`, then `python3 tools/gen_gcode_doc.py` (tests fail if docs/gcode.md is stale)
  and check the tab with `tools/screenshot.py`. Text follows `docs/ui-text.md`; put G-code in backticks.
  Numbers glued to units in prose ("50mm/s") mix digit styles: write "50 میلی‌متر بر ثانیه".

## Installer

`install.sh` is idempotent (re-run to update). It copies the tree (minus .venv/.git) to
`~/.local/share/kobra3-control/app`, creates `venv`, writes `~/.local/bin/kobra3-control`, the
menu entry and icon, installs `kobra3-bridge.service` (replacing the legacy
`kobra3-lan-bridge.service` from the first hand-made setup), runs `discover`, then
`profiles install`. Test changes in a throwaway HOME:

```bash
env -u XDG_DATA_HOME -u XDG_CONFIG_HOME HOME=/tmp/sb ./install.sh --no-service
```

(`--no-service` matters there: `systemctl --user` talks to the real user session even with a fake HOME.)

## Protocol

Details, message shapes and the verified/unverified table: [docs/protocol.md](docs/protocol.md).
