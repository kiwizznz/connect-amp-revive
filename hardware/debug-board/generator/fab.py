"""Order files from the routed debug board: gerbers + drill (zip), BOM and pick-and-place.

    python3 fab.py ../kicad/debugboard.kicad_pcb /tmp/debugboard.net ../fab

JLCPCB: -jlc-bom.csv and -jlc-cpl.csv hold the SMD parts only (Economic PCBA, top side). The
through-hole connectors in HAND are left out and soldered by hand (U1 is the plug-in DevKit: only
its two 1x22 female headers are soldered); their suggested parts are in the full BOM
(../debugboard-revB-bom.csv). JLC rotations carry JLC's usual corrections; check them in JLC's
placement preview before paying.

Any other assembler (PCBWay etc.): the same gerber zip, -assembly-bom.csv/.xlsx (PCBWay's template
columns, maker part numbers, every fitted part including the through-hole ones) and -centroid.csv
(the same parts, KiCad's own rotations, same origin as the gerbers).

The two sets don't mix: JLC's BOM goes with JLC's CPL, the assembly BOM with the centroid. DNP pads
are in neither (they stay empty on purpose; the full BOM lists them). Each pair is checked below to
hold exactly the same designators.
"""
import collections
import csv
import os
import shutil
import sys
import zipfile

import pcbnew
from sexp import parse, find, find1
import bom as BOM

src, netf, out = sys.argv[1:4]
out = os.path.abspath(out)      # KiCad resolves a relative plot directory against the board's folder
os.makedirs(out, exist_ok=True)
HAND = {"U1", "J1", "J3", "J4", "J5", "J7", "J8", "J9", "J10", "J11", "JP1", "JP2"}
NAME = "debugboard-revB"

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
po.SetDrillMarksType(pcbnew.DRILL_MARKS_NO_DRILL_SHAPE)   # the pcbnew default (small marks) dots every via on the silk
for lay, name in ((pcbnew.F_Cu, "F_Cu"), (pcbnew.B_Cu, "B_Cu"), (pcbnew.F_SilkS, "F_Silkscreen"),
                  (pcbnew.B_SilkS, "B_Silkscreen"), (pcbnew.F_Mask, "F_Mask"), (pcbnew.B_Mask, "B_Mask"),
                  (pcbnew.F_Paste, "F_Paste"), (pcbnew.B_Paste, "B_Paste"), (pcbnew.Edge_Cuts, "Edge_Cuts")):
    pc.SetLayer(lay); pc.OpenPlotfile(name, pcbnew.PLOT_FORMAT_GERBER, name); pc.PlotLayer()
pc.ClosePlot()
dw = pcbnew.EXCELLON_WRITER(b)
dw.SetOptions(False, True, b.GetDesignSettings().GetAuxOrigin(), False)
dw.SetFormat(True)
dw.CreateDrillandMapFilesSet(gdir, True, False)
with zipfile.ZipFile(os.path.join(out, f"{NAME}-gerbers.zip"), "w", zipfile.ZIP_DEFLATED) as z:
    for f in sorted(os.listdir(gdir)):
        zi = zipfile.ZipInfo(f, date_time=(2026, 12, 15, 0, 0, 0))   # stable zip bytes
        zi.compress_type = zipfile.ZIP_DEFLATED
        z.writestr(zi, open(os.path.join(gdir, f), "rb").read())

# JLC part-model rotation corrections (KiCad 0 deg -> JLC 0 deg), from the rev A / rev 1 previews
ROT_FIX = {"Molex_PicoBlade_53261-1071_1x10-1MP_P1.25mm_Horizontal": 90}
ROT_PREFIX = [("SOIC-", -90), ("SSOP-", -90), ("TSSOP-", -90), ("SOT-23", 180), ("SOT-363", 180)]
bom = collections.OrderedDict()
rows = []


def natural(ref):
    head = ref.rstrip("0123456789")
    return head, int(ref[len(head):] or 0)


for m in sorted(b.GetFootprints(), key=lambda m: natural(m.GetReference())):
    ref = m.GetReference()
    if m.GetAttributes() & (pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_BOARD_ONLY) or ref in HAND:
        continue
    if ref.startswith(("TP", "H")):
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
with open(os.path.join(out, f"{NAME}-jlc-bom.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
    for val, fp, code, refs in bom.values():
        w.writerow([val, ",".join(refs), fp, code])
with open(os.path.join(out, f"{NAME}-jlc-cpl.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Designator", "Val", "Package", "Mid X", "Mid Y", "Layer", "Rotation"])
    w.writerows(rows)
# assembler-neutral BOM (PCBWay's template columns) and centroid (every part, KiCad rotations)
intent = os.path.join(os.path.dirname(os.path.abspath(src)), "intent.json")
arows = BOM.assembly_rows(intent, HAND)
with open(os.path.join(out, f"{NAME}-assembly-bom.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(arows[0]))
    w.writeheader()
    w.writerows(arows)
try:
    import datetime
    import openpyxl
    from openpyxl.styles import Font, Alignment
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "BOM"
    ws.append(list(arows[0]))
    for c in ws[1]:
        c.font = Font(bold=True)
    for r in arows:
        ws.append(list(r.values()))
    for col, width in zip("ABCDEFGHIJ", (7, 40, 6, 26, 24, 60, 44, 7, 60, 12)):
        ws.column_dimensions[col].width = width
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
    wb.properties.creator = "connect-amp-revive"
    wb.properties.created = wb.properties.modified = datetime.datetime(2026, 12, 15)
    wb.save(os.path.join(out, f"{NAME}-assembly-bom.xlsx"))
except ImportError:
    print("openpyxl missing: no .xlsx BOM")
cent = []
for m in sorted(b.GetFootprints(), key=lambda m: natural(m.GetReference())):
    ref = m.GetReference()
    if m.GetAttributes() & (pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_BOARD_ONLY) or ref.startswith(("TP", "H")):
        continue
    p = m.GetPosition()
    cent.append([ref, m.GetValue(), m.GetFPID().GetLibItemName().wx_str(), "%.3f" % (p.x / 1e6), "%.3f" % (-p.y / 1e6),
                 "%.1f" % (m.GetOrientationDegrees() % 360), "Top" if m.GetLayer() == pcbnew.F_Cu else "Bottom",
                 "THT" if m.GetAttributes() & pcbnew.FP_THROUGH_HOLE else "SMD"])
with open(os.path.join(out, f"{NAME}-centroid.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Designator", "Value", "Package", "Mid X (mm)", "Mid Y (mm)", "Rotation", "Layer", "Type"])
    w.writerows(cent)
print(f"assembly BOM lines {len(arows)}, centroid parts {len(cent)}")


def refs_of(lines):
    return sorted(r for line in lines for r in line.split(","))


# every BOM designator needs a position and every position a BOM line, or the assembler drops parts
jb, jc = refs_of(",".join(v[3]) for v in bom.values()), refs_of(r[0] for r in rows)
assert jb == jc, ("JLC BOM vs CPL", sorted(set(jb) ^ set(jc)))
ab, ac = refs_of(r["Designator"] for r in arows), refs_of(c[0] for c in cent)
assert ab == ac, ("assembly BOM vs centroid", sorted(set(ab) ^ set(ac)))
print(f"designators match: JLC BOM = CPL ({len(jb)}), assembly BOM = centroid ({len(ab)})")

# the DRC report that ses_import.py wrote next to the board goes with the order files
rep = os.path.join(os.path.dirname(os.path.abspath(src)), "drc-report.txt")
if os.path.exists(rep):
    shutil.copy(rep, os.path.join(out, f"{NAME}-drc-report.txt"))
missing = [v[3] for v in bom.values() if not v[2]]
joints = sum(1 for m in b.GetFootprints() if m.GetReference() in {r[0] for r in rows} for _ in m.Pads())
print(f"BOM lines {len(bom)}, placed parts {len(rows)}, pads {joints}, missing LCSC: {missing}")
assert not missing, "every assembled part needs an LCSC number"
