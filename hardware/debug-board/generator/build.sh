#!/bin/sh
# Regenerates the debug board (rev B2): KiCad schematic, review files and the placed board.
#   ../kicad/                       KiCad 7 project (schematic + board)
#   ../debugboard-revB2-schematic.pdf, -block-diagram.svg, -cable.svg, -bom.csv
# netcheck.py stops the build if KiCad's own netlist differs from what build_kicad.py meant
# to draw, or breaks a rule in design.py. Needs Python 3 and KiCad 7 (kicad-cli + pcbnew).
#
# Routing, order files and pictures (after this script):
#   python3 ses_import.py ../kicad/debugboard.kicad_pcb ../kicad/debugboard-routed.ses
#   python3 fab.py ../kicad/debugboard.kicad_pcb /tmp/debugboard.net ../fab
#   python3 render.py ../kicad/debugboard.kicad_pcb top ../debugboard-revB2-top.png    (and bottom)
#   python3 jlc_check.py ../kicad/debugboard.kicad_pcb ../fab/debugboard-revB2-jlc-cpl.csv jlc-check.svg
#   and the PNGs of the block diagram, the cable and the JLC check with any SVG rasteriser (rsvg-convert)
# The placement (../kicad/placement.json holds the parts that a program placed) and the pre-routes are
# deterministic, so the committed routing snapshot (.ses) fits every rebuild.
#
# Where the snapshot comes from: Freerouting routed rev B (a few minutes),
#   xvfb-run -a java -jar freerouting-1.9.0.jar -de ../kicad/debugboard.dsn -do routed.ses -mp 80 -mt 0
# and maze.py joined the few links it had left open. For rev B2 only the tracks of the changed nets were
# redone by hand on that result, and ses_export.py wrote it back to the snapshot.
set -e
cd "$(dirname "$0")"
python3 footprints.py ../kicad/debugboard.pretty
python3 build_kicad.py ../kicad
kicad-cli sch export netlist -o /tmp/debugboard.net ../kicad/debugboard.kicad_sch
python3 netcheck.py /tmp/debugboard.net ../kicad/intent.json ../kicad/roles.json
kicad-cli sch export pdf -o ../debugboard-revB2-schematic.pdf ../kicad/debugboard.kicad_sch
python3 block_diagram.py ../debugboard-revB2-block-diagram.svg
python3 cable_diagram.py ../debugboard-revB2-cable.svg
python3 bom.py ../kicad/intent.json ../debugboard-revB2-bom.csv
python3 build_pcb.py /tmp/debugboard.net ../kicad/debugboard.kicad_pcb
# DSN without the GND pours, so the router really routes GND (it treats pours as planes)
python3 - <<'PY'
import pcbnew
b = pcbnew.LoadBoard("../kicad/debugboard.kicad_pcb")
for z in list(b.Zones()):
    if not z.GetIsRuleArea():
        b.Remove(z)
pcbnew.ExportSpecctraDSN(b, "../kicad/debugboard.dsn")
PY
python3 dsn_classes.py ../kicad/debugboard.dsn
# pcbnew rewrites the .kicad_pro on save; put the root sheet and the net classes back
python3 - <<'PY'
import json
p = "../kicad/debugboard.kicad_pro"
d = json.load(open(p))
root = open("../kicad/debugboard.kicad_sch").read().split('(uuid "', 1)[1].split('"', 1)[0]
d["sheets"] = [[root, ""]]
ns = d.setdefault("net_settings", {})
from design import NET_CLASSES
ns["netclass_patterns"] = [{"netclass": c, "pattern": n} for c, (_, _, nets) in NET_CLASSES.items() for n in nets]
# "footprint library not in this machine's table" says nothing about the board; KiCad's own
# libraries hold every footprint used here (debugboard.pretty holds J1)
d.setdefault("board", {}).setdefault("design_settings", {}).setdefault("rule_severities", {})["lib_footprint_issues"] = "ignore"
json.dump(d, open(p, "w"), indent=2)
PY
