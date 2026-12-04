#!/usr/bin/env bash
# Kobra 3 Control installer (Linux, per-user, no root needed).
#
#   ./install.sh                 install or update everything
#   ./install.sh --no-profiles   don't touch OrcaSlicer's presets
#   ./install.sh --no-service    don't install/start the OrcaSlicer bridge service
#   ./install.sh --no-desktop    no menu entry
#
# What goes where (all under the current user):
#   ~/.local/share/kobra3-control/app       program files (copy of this folder)
#   ~/.local/share/kobra3-control/venv      Python environment (PySide6, paho-mqtt, cryptography)
#   ~/.local/share/kobra3-control/profiles  the OrcaSlicer presets; kept across updates and uninstall
#   ~/.local/share/kobra3-control/backups   backups of Orca's presets and of profiles/ before changes
#   ~/.config/kobra3-control/config.json    settings (printer address, serial, bridge port)
#   ~/.local/bin/kobra3-control             command / launcher
#   ~/.config/systemd/user/kobra3-bridge.service
set -euo pipefail

SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}/kobra3-control"
APP="$DATA/app"
VENV="$DATA/venv"
BIN="$HOME/.local/bin/kobra3-control"
UNIT_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
DO_PROFILES=1 DO_SERVICE=1 DO_DESKTOP=1
for a in "$@"; do
  case "$a" in
    --no-profiles) DO_PROFILES=0 ;;
    --no-service) DO_SERVICE=0 ;;
    --no-desktop) DO_DESKTOP=0 ;;
    -h|--help) sed -n '2,20p' "$0"; exit 0 ;;
    *) echo "unknown option: $a" >&2; exit 2 ;;
  esac
done

say()  { printf '\033[1;34m==>\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m!!\033[0m %s\n' "$*" >&2; }
die()  { printf '\033[1;31mxx\033[0m %s\n' "$*" >&2; exit 1; }

# ---------------------------------------------------------------- requirements
command -v python3 >/dev/null || die "python3 is required (Debian/Ubuntu: sudo apt install python3 python3-venv)"
python3 -c 'import sys; sys.exit(sys.version_info < (3, 11))' || die "Python 3.11 or newer is required"
python3 -c 'import venv, ensurepip' 2>/dev/null || die "python3-venv is missing (Debian/Ubuntu: sudo apt install python3-venv)"
if [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ] && ! python3 -c 'import ctypes.util,sys; sys.exit(not ctypes.util.find_library("xcb-cursor"))'; then
  warn "libxcb-cursor0 not found; Qt may fail to start on X11 (Debian/Ubuntu: sudo apt install libxcb-cursor0)"
fi

# ---------------------------------------------------------------- program files
say "Copying program to $APP"
mkdir -p "$APP" "$DATA/backups"
if [ "$SRC" != "$APP" ]; then
  rm -rf "$APP.new"
  mkdir -p "$APP.new"
  tar -C "$SRC" --exclude=.venv --exclude=.git --exclude=__pycache__ --exclude=.pytest_cache -cf - . | tar -C "$APP.new" -xf -
  rm -rf "$APP" && mv "$APP.new" "$APP"
fi

# ---------------------------------------------------------------- profiles (never lose user edits)
say "Updating profiles in $DATA/profiles"
if [ -d "$DATA/profiles" ]; then
  tar -C "$DATA" -czf "$DATA/backups/profiles-$(date +%Y%m%d-%H%M%S).tar.gz" profiles
fi
mkdir -p "$DATA/profiles"
# -u: only copy when the shipped file is newer, so presets edited and exported later are kept
cp -ru "$SRC/profiles/." "$DATA/profiles/"

# ---------------------------------------------------------------- python environment
say "Setting up Python environment (first run downloads Qt, ~100 MB)"
[ -x "$VENV/bin/python" ] || python3 -m venv "$VENV"
"$VENV/bin/python" -m pip install -q --upgrade pip
"$VENV/bin/python" -m pip install -q -r "$APP/requirements.txt"

# ---------------------------------------------------------------- launcher
mkdir -p "$(dirname "$BIN")"
cat > "$BIN" <<EOF
#!/bin/sh
# -P: never import from the current folder, always from the installed copy
PYTHONPATH="$APP" exec "$VENV/bin/python" -P -m kobra3 "\$@"
EOF
chmod +x "$BIN"
case ":$PATH:" in *":$HOME/.local/bin:"*) ;; *) warn "$HOME/.local/bin is not in PATH; run it as $BIN" ;; esac

if [ "$DO_DESKTOP" = 1 ]; then
  say "Adding menu entry"
  ICON_DIR="$HOME/.local/share/icons/hicolor/scalable/apps"
  APPS_DIR="$HOME/.local/share/applications"
  mkdir -p "$ICON_DIR" "$APPS_DIR"
  cp "$APP/assets/kobra3-control.svg" "$ICON_DIR/"
  # PNG sizes too: some panels (KDE task manager, docks) only look up raster icons
  QT_QPA_PLATFORM=offscreen "$VENV/bin/python" -I - "$APP/assets/kobra3-control.svg" "$HOME/.local/share/icons/hicolor" <<'PY' || warn "could not render PNG icons"
import sys
from pathlib import Path
from PySide6.QtGui import QGuiApplication, QIcon
app = QGuiApplication([])
icon = QIcon(sys.argv[1])
for n in (16, 22, 24, 32, 48, 64, 128, 256):
    d = Path(sys.argv[2]) / f"{n}x{n}" / "apps"
    d.mkdir(parents=True, exist_ok=True)
    icon.pixmap(n, n).save(str(d / "kobra3-control.png"))
PY
  sed "s|@BIN@|$BIN|" "$APP/packaging/kobra3-control.desktop" > "$APPS_DIR/kobra3-control.desktop"
  command -v update-desktop-database >/dev/null && update-desktop-database "$APPS_DIR" 2>/dev/null || true
  command -v gtk-update-icon-cache >/dev/null && gtk-update-icon-cache -q -t "$HOME/.local/share/icons/hicolor" 2>/dev/null || true
  # KDE reads menu entries and icons from its own cache (sycoca); without a rebuild the task bar
  # shows a blank icon for the new app
  for k in kbuildsycoca6 kbuildsycoca5; do command -v $k >/dev/null && { $k >/dev/null 2>&1 || true; break; }; done
fi

# ---------------------------------------------------------------- bridge service
if [ "$DO_SERVICE" = 1 ]; then
  if command -v systemctl >/dev/null && systemctl --user show-environment >/dev/null 2>&1; then
    say "Installing OrcaSlicer bridge service"
    mkdir -p "$UNIT_DIR"
    # older hand-made setup used this name; replace it
    if [ -f "$UNIT_DIR/kobra3-lan-bridge.service" ]; then
      systemctl --user disable --now kobra3-lan-bridge.service 2>/dev/null || true
      mv "$UNIT_DIR/kobra3-lan-bridge.service" "$DATA/backups/kobra3-lan-bridge.service.old"
      warn "old kobra3-lan-bridge.service replaced (copy kept in $DATA/backups)"
    fi
    sed -e "s|@APP@|$APP|" -e "s|@VENV@|$VENV|" "$APP/packaging/kobra3-bridge.service" > "$UNIT_DIR/kobra3-bridge.service"
    systemctl --user daemon-reload
    systemctl --user enable kobra3-bridge.service >/dev/null 2>&1
    systemctl --user restart kobra3-bridge.service
  else
    warn "systemd user session not available; start the bridge yourself with: $BIN bridge"
  fi
fi

# ---------------------------------------------------------------- printer + Orca
say "Looking for the printer on the local network"
"$BIN" discover || warn "printer not found now; the app will keep looking (is it on and in LAN mode?)"

if [ "$DO_PROFILES" = 1 ]; then
  say "Installing presets into OrcaSlicer"
  "$BIN" profiles install || warn "OrcaSlicer not found; open Orca once, then run: $BIN profiles install"
fi

say "Done. Open «کبرا ۳ کوفتی من» from the menu, or run: $BIN"
