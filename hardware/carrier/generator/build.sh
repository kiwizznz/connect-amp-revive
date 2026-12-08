#!/bin/sh
# Rebuilds the KiCad project, checks the netlist, places the board, exports PDF.
set -e
cd "$(dirname "$0")"
python3 build_kicad.py ../kicad
kicad-cli sch export netlist -o /tmp/carrier.net ../kicad/carrier.kicad_sch
python3 netcheck.py /tmp/carrier.net
python3 build_pcb.py /tmp/carrier.net ../kicad/carrier.kicad_pcb
kicad-cli sch export pdf -o ../carrier-revA-kicad-schematic.pdf ../kicad/carrier.kicad_sch
# pcbnew rewrites the .kicad_pro on save; put the root sheet back
python3 - <<'PY'
import json
p = "../kicad/carrier.kicad_pro"
d = json.load(open(p))
root = open("../kicad/carrier.kicad_sch").read().split('(uuid "', 1)[1].split('"', 1)[0]
d["sheets"] = [[root, ""]]
json.dump(d, open(p, "w"), indent=2)
PY
