#!/usr/bin/env bash
# Remove Kobra 3 Control.
#
#   ./uninstall.sh          remove the program, launcher, menu entry and bridge service.
#                           KEEPS your profiles, backups and settings, and never touches OrcaSlicer's presets.
#   ./uninstall.sh --purge  also delete profiles, backups and settings
set -euo pipefail
DATA="${XDG_DATA_HOME:-$HOME/.local/share}/kobra3-control"
UNIT="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user/kobra3-bridge.service"

if command -v systemctl >/dev/null && [ -f "$UNIT" ]; then
  systemctl --user disable --now kobra3-bridge.service 2>/dev/null || true
  rm -f "$UNIT"
  systemctl --user daemon-reload || true
fi
rm -f "$HOME/.local/bin/kobra3-control" \
      "$HOME/.local/share/applications/kobra3-control.desktop" \
      "$HOME/.local/share/icons/hicolor/scalable/apps/kobra3-control.svg" \
      "$HOME"/.local/share/icons/hicolor/*x*/apps/kobra3-control.png
rm -rf "$DATA/app" "$DATA/venv"

if [ "${1:-}" = "--purge" ]; then
  rm -rf "$DATA" "${XDG_CONFIG_HOME:-$HOME/.config}/kobra3-control"
  echo "Removed everything, including profiles and settings."
else
  echo "Removed. Kept: $DATA/profiles, $DATA/backups, ~/.config/kobra3-control"
  echo "OrcaSlicer presets were not touched."
fi
