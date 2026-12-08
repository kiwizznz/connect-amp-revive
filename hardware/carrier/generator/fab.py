"""JLCPCB order files from the routed carrier board: gerbers + drill (zip), BOM, CPL.

    python3 fab.py ../kicad/carrier.kicad_pcb /tmp/carrier.net ../fab
"""
import collections
import csv
import os
import sys
import zipfile

import pcbnew
from sexp import parse, find, find1

src, netf, out = sys.argv[1:4]
os.makedirs(out, exist_ok=True)
LCSC = {}
for c in find(find1(parse(open(netf).read())[0], "components"), "comp"):
    fl = find1(c, "fields")
    for f in (find(fl, "field") if fl else []):
        if find1(f, "name")[1] == "LCSC":
            LCSC[find1(c, "ref")[1]] = f[2]

b = pcbnew.LoadBoard(src)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
gdir = os.path.join(out, "gerbers")
os.makedirs(gdir, exist_ok=True)
for f in os.listdir(gdir):
    os.remove(os.path.join(gdir, f))
pc = pcbnew.PLOT_CONTROLLER(b)
po = pc.GetPlotOptions()
po.SetOutputDirectory(gdir); po.SetPlotFrameRef(False); po.SetUseGerberProtelExtensions(True)
po.SetCreateGerberJobFile(False); po.SetUseGerberX2format(False); po.SetIncludeGerberNetlistInfo(False)
po.SetSubtractMaskFromSilk(True); po.SetUseAuxOrigin(False); po.SetPlotValue(False); po.SetPlotReference(True)
for lay, name in ((pcbnew.F_Cu, "F_Cu"), (pcbnew.B_Cu, "B_Cu"), (pcbnew.F_SilkS, "F_Silkscreen"),
                  (pcbnew.B_SilkS, "B_Silkscreen"), (pcbnew.F_Mask, "F_Mask"), (pcbnew.B_Mask, "B_Mask"),
                  (pcbnew.F_Paste, "F_Paste"), (pcbnew.B_Paste, "B_Paste"), (pcbnew.Edge_Cuts, "Edge_Cuts")):
    pc.SetLayer(lay); pc.OpenPlotfile(name, pcbnew.PLOT_FORMAT_GERBER, name); pc.PlotLayer()
pc.ClosePlot()
dw = pcbnew.EXCELLON_WRITER(b)
dw.SetOptions(False, True, b.GetDesignSettings().GetAuxOrigin(), False)
dw.SetFormat(True)
dw.CreateDrillandMapFilesSet(gdir, True, False)
with zipfile.ZipFile(os.path.join(out, "carrier-revA-gerbers.zip"), "w", zipfile.ZIP_DEFLATED) as z:
    for f in sorted(os.listdir(gdir)):
        z.write(os.path.join(gdir, f), f)

# JLC part-model rotation corrections, from the rev 1 order preview
ROT_FIX = {"PinSocket_2x16_P2.00mm_Vertical_SMD": -90, "Molex_PicoBlade_53261-1071_1x10-1MP_P1.25mm_Horizontal": 90}
ROT_PREFIX = [("SOIC-", -90), ("SSOP-", -90), ("TSSOP-", -90), ("SOT-23", 180), ("SOT-363", 180)]
bom = collections.OrderedDict()
rows = []
for m in sorted(b.GetFootprints(), key=lambda m: (m.GetReference()[0], int("".join(c for c in m.GetReference() if c.isdigit()) or 0))):
    ref = m.GetReference()
    if m.GetAttributes() & (pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_BOARD_ONLY):
        continue
    fp = m.GetFPID().GetLibItemName().wx_str()
    code = LCSC.get(ref, "")
    e = bom.setdefault(code or (m.GetValue(), fp), [m.GetValue(), fp, code, []])
    e[3].append(ref)
    if m.GetValue() not in e[0].split(" / "):
        e[0] += " / " + m.GetValue()
    p = m.GetPosition()
    fix = ROT_FIX.get(fp)
    if fix is None:
        fix = next((v for k, v in ROT_PREFIX if fp.startswith(k)), 0)
    rows.append([ref, m.GetValue(), fp, "%.3fmm" % (p.x / 1e6), "%.3fmm" % (-p.y / 1e6),
                 "Top" if m.GetLayer() == pcbnew.F_Cu else "Bottom", "%.1f" % ((m.GetOrientationDegrees() + fix) % 360)])
with open(os.path.join(out, "carrier-revA-bom.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
    for val, fp, code, refs in bom.values():
        w.writerow([val, ",".join(refs), fp, code])
with open(os.path.join(out, "carrier-revA-cpl.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Designator", "Val", "Package", "Mid X", "Mid Y", "Layer", "Rotation"])
    w.writerows(rows)
missing = [v[3] for v in bom.values() if not v[2]]
print("BOM lines", len(bom), "placed parts", len(rows), "missing LCSC:", missing)
