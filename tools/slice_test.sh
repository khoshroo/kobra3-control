#!/bin/bash
# Slice a model with every process preset (one filament) and every filament preset (one process)
# using the OrcaSlicer CLI, to prove the presets load and to compare print times.
#
# usage: tools/slice_test.sh [profiles-dir] [work-dir] [model]
#   defaults: ./profiles, a temp dir, Orca's bundled 3DBenchy
#   SUPPORT=1 ARRANGE=0 tools/slice_test.sh profiles /tmp/x tools/models/support_test.stl   -> supports on
#   ONLY="0.28mm Balanced @K3 Combo HS|Generic Iran PLA @K3 Combo HS" tools/slice_test.sh ...  -> one pair only
#   (ARRANGE=0 keeps the model where the file puts it; Orca's CLI arrange can land it on the 2 mm border)
# needs: OrcaSlicer flatpak 2.5+ (slicer) AND the readable JSON system profiles of a flatpak
#        "stable" Orca 2.4 install (flatten.py resolves "inherits" from them; 2.5 packs them in .opc).
S=$(cd "$(dirname "$0")" && pwd)
ST=${1:-$S/../profiles}; W=${2:-$(mktemp -d)}; MODEL=${3:-/app/share/OrcaSlicer/handy_models/3DBenchy.drc}
P=$(flatpak info --show-location com.orcaslicer.OrcaSlicer//stable)/files/share/OrcaSlicer/profiles
D=$HOME/.var/app/com.orcaslicer.OrcaSlicer/config/OrcaSlicer
rm -rf "$W"; mkdir -p "$W"
fl() { python3 -I "$S/flatten.py" "$P" "$ST" "$1" "$2" "$3" && python3 -I -c "
import json,sys;d=json.load(open(sys.argv[1]))
if d['type']!='machine': d['compatible_printers']=[];d['compatible_printers_condition']=''
else: d['retraction_distances_when_cut']=['18']
if d['type']=='process' and sys.argv[2]=='1': d['enable_support']='1'
json.dump(d,open(sys.argv[1],'w'))" "$3" "${SUPPORT:-0}"; }
fl "Anycubic Kobra 3 Combo ACE Pro 0.4 nozzle" machine "$W/m.json"
run() { # proc fil
  local id=$(echo "$1|$2" | md5sum | cut -c1-8); local o="$W/$id"; mkdir -p "$o"
  fl "$1" process "$o/p.json"; fl "$2" filament "$o/f.json"
  timeout 600 flatpak run --filesystem="$W" --filesystem=/tmp --command=orca-slicer com.orcaslicer.OrcaSlicer --datadir "$D" \
    --slice 0 --arrange ${ARRANGE:-1} --load-settings "$W/m.json;$o/p.json" --load-filaments "$o/f.json" --outputdir "$o" "$MODEL" >"$o/log" 2>&1
  local rc=$(python3 -I -c "import json,sys;r=json.load(open(sys.argv[1]));print(r['return_code'],r['error_string'])" "$o/result.json" 2>/dev/null)
  local t=$(grep -a '^; estimated printing time (normal mode)' "$o"/*.gcode 2>/dev/null | cut -d= -f2)
  local g=$(grep -a '^; total filament used \[g\]' "$o"/*.gcode 2>/dev/null | cut -d= -f2)
  printf '%-34s | %-34s | %-14s | %6s g | %s\n' "$1" "$2" "$t" "$g" "$rc"
}
if [ -n "$ONLY" ]; then run "${ONLY%%|*}" "${ONLY#*|}"; exit; fi   # ONLY="<process>|<filament>": just that pair
for f in "$ST"/process/*.json; do run "$(basename "$f" .json)" "Xtrusion PLA Plus @K3 Combo HS"; done
for f in "$ST"/filament/*.json; do run "0.20mm Balanced @K3 Combo HS" "$(basename "$f" .json)"; done
