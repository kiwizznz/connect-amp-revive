#!/bin/sh
# Regenerates the debug board (rev B) KiCad project and its review files:
#   ../kicad/                       KiCad 7 project (schematic only, not laid out yet)
#   ../debugboard-revB-schematic.pdf
#   ../debugboard-revB-block-diagram.svg
#   ../debugboard-revB-bom.csv
# netcheck.py stops the build if KiCad's own netlist differs from what build_kicad.py meant
# to draw, or breaks a rule in design.py. Needs Python 3 and KiCad 7 (kicad-cli).
set -e
cd "$(dirname "$0")"
python3 build_kicad.py ../kicad
kicad-cli sch export netlist -o /tmp/debugboard.net ../kicad/debugboard.kicad_sch
python3 netcheck.py /tmp/debugboard.net ../kicad/intent.json ../kicad/roles.json
kicad-cli sch export pdf -o ../debugboard-revB-schematic.pdf ../kicad/debugboard.kicad_sch
python3 block_diagram.py ../debugboard-revB-block-diagram.svg
python3 bom.py ../kicad/intent.json ../debugboard-revB-bom.csv
