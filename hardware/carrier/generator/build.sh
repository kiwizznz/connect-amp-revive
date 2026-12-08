#!/bin/sh
# Rebuilds the KiCad project, checks the netlist, places the board and writes the DSN for
# Freerouting. After routing:  python3 ses_import.py ../kicad/carrier.kicad_pcb routed.ses
#                              python3 fab.py ../kicad/carrier.kicad_pcb /tmp/carrier.net ../fab
set -e
cd "$(dirname "$0")"
python3 build_kicad.py ../kicad
kicad-cli sch export netlist -o /tmp/carrier.net ../kicad/carrier.kicad_sch
python3 netcheck.py /tmp/carrier.net
python3 build_pcb.py /tmp/carrier.net ../kicad/carrier.kicad_pcb
python3 -c "import pcbnew; pcbnew.ExportSpecctraDSN(pcbnew.LoadBoard('../kicad/carrier.kicad_pcb'), '../kicad/carrier.dsn')"
python3 dsn_classes.py ../kicad/carrier.dsn
kicad-cli sch export pdf -o ../carrier-revA-kicad-schematic.pdf ../kicad/carrier.kicad_sch
# pcbnew rewrites the .kicad_pro on save; put the root sheet back
python3 - <<'PY'
import json
p = "../kicad/carrier.kicad_pro"
d = json.load(open(p))
root = open("../kicad/carrier.kicad_sch").read().split('(uuid "', 1)[1].split('"', 1)[0]
d["sheets"] = [[root, ""]]
d.setdefault("net_settings", {})["netclass_patterns"] = [
    {"netclass": "Power", "pattern": n} for n in ("GND", "+3V3", "+5V", "+5V_HDR", "Net-(D1-A)", "Net-(D3-A)")]
json.dump(d, open(p, "w"), indent=2)
PY
