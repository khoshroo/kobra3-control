# Contributing

Thanks for helping. Read [AGENTS.md](AGENTS.md) before changing code: it describes the layout, the commands
and the rules that keep printers and OrcaSlicer setups safe. It applies to people and AI agents alike.

## Safety first

This software controls a machine that heats up and moves.

- **Never upload a file to the printer without starting it.** On stock firmware this locks the printer until
  it is power-cycled.
- Commands that move or heat the printer, or start or stop prints, are tested only by someone standing at the
  printer. Read-only queries (status, info, ACE, file list) are always safe.
- Don't guess new protocol payloads. Commands not yet verified on a real printer are marked in `kobra3/lan.py`
  and [docs/protocol.md](docs/protocol.md). If you verify one, update both and say so in your pull request
  (printer model and firmware version).
- Never lose user presets: back up before writing, write only same-named files.

## Development

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt pytest
.venv/bin/python -m pytest -q
.venv/bin/python -m kobra3 gui
```

- GUI changes: all user-visible text goes in `kobra3/gui/strings.py`. Run
  `QT_QPA_PLATFORM=offscreen .venv/bin/python tools/screenshot.py /tmp/shots` and look at every PNG.
- Preset changes: edit the tables in `tools/gen_presets.py`, regenerate, run the tests and
  `tools/slice_test.sh` (needs OrcaSlicer). "It sliced" is not enough for support or bridge changes; a real
  print is the test.
- Translations: the UI is Persian today. A pull request that adds a second language through `strings.py` is welcome.

## Pull requests

- Keep a pull request to one topic, with tests where they make sense.
- Describe what you tested and on which printer and firmware, if any.
- Remove IP addresses, serial numbers and home paths from logs and screenshots.
- By contributing you agree that your work is released under the [GPL-3.0](LICENSE).
