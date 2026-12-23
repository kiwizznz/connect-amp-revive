"""Order files from the routed debug board: gerbers + drill (zip), BOM and pick-and-place.

    python3 fab.py ../kicad/debugboard.kicad_pcb /tmp/debugboard.net ../fab

JLCPCB: -jlc-bom.csv and -jlc-cpl.csv hold every fitted part (Economic PCBA, top side), the
through-hole connectors included, so nothing is left to solder by hand. U1 (the plug-in DevKit) is
listed as its two 1x22 female headers, U1A (DevKit pads 1-22) and U1B (pads 23-44). Every part sits at
the middle of its pads, where JLC's library parts have their origin (KiCad's is pin 1 for through-hole
parts, and 0.95 mm off for J2). SMD rotations carry JLC's usual corrections. Through-hole parts turn
like JLC's library parts: a header row runs to the right from pin 1 at 0 deg, so the angle is the
direction from pin 1 along its row; J8's library part lies the other way round. Check J1's notch and
J8's wire entry in JLC's placement preview before paying.

Any other assembler (PCBWay etc.): the same gerber zip, -assembly-bom.csv/.xlsx (PCBWay's template
columns, maker part numbers, every fitted part) and -centroid.csv (the same parts, KiCad's own
rotations, same origin as the gerbers; parts at the centre of their pads).

The two sets don't mix: JLC's BOM goes with JLC's CPL, the assembly BOM with the centroid. DNP pads
are in neither (they stay empty on purpose; the full BOM lists them). Each pair is checked below to
hold exactly the same designators.
"""
import collections
import csv
import datetime
import math
import os
import shutil
import sys
import zipfile

import pcbnew
from sexp import parse, find, find1
import bom as BOM
import design as D

src, netf, out = sys.argv[1:4]
out = os.path.abspath(out)      # KiCad resolves a relative plot directory against the board's folder
os.makedirs(out, exist_ok=True)
NAME = D.FILES
DAY = datetime.datetime.strptime(D.DATE, "%Y-%m-%d")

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
        zi = zipfile.ZipInfo(f, date_time=DAY.timetuple()[:6])   # stable zip bytes
        zi.compress_type = zipfile.ZIP_DEFLATED
        z.writestr(zi, open(os.path.join(gdir, f), "rb").read())

# JLC part-model rotation corrections (KiCad 0 deg -> JLC 0 deg), from the rev A / rev 1 previews.
# SOT-23-5 (the AP2112K regulators U3, U9) is -90, not the 3-pin SOT-23's 180: JLC's 15 Dec 2026
# preview with 180 drew both regulators turned 90 degrees on their pads (pin-1 dot beside pad 5).
ROT_FIX = {"Molex_PicoBlade_53261-1071_1x10-1MP_P1.25mm_Horizontal": 90}
ROT_PREFIX = [("SOIC-", -90), ("SSOP-", -90), ("TSSOP-", -90), ("SOT-23-5", -90), ("SOT-23", 180), ("SOT-363", 180)]
bom = collections.OrderedDict()
rows = []


def natural(ref):
    head = ref.rstrip("0123456789")
    return head, int(ref[len(head):] or 0)


def parts():
    """(designator, value, footprint, LCSC, footprint object, pad numbers) for every fitted part.
    The DevKit socket U1 is two physical parts: U1A = pads 1-22, U1B = pads 23-44."""
    for m in sorted(b.GetFootprints(), key=lambda m: natural(m.GetReference())):
        ref = m.GetReference()
        if m.GetAttributes() & (pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_BOARD_ONLY) or ref.startswith(("TP", "H")):
            continue
        fp = m.GetFPID().GetLibItemName().wx_str()
        if ref == "U1":
            for half, nums in (("A", range(1, 23)), ("B", range(23, 45))):
                yield (ref + half, "1x22 female header (DevKit socket)", "PinSocket_1x22_P2.54mm_Vertical",
                       BOM.DEVKIT_SOCKET, m, [str(n) for n in nums])
        else:
            yield ref, m.GetValue(), fp, LCSC.get(ref, ""), m, None


def tht(m):
    return bool(m.GetAttributes() & pcbnew.FP_THROUGH_HOLE)


def centre(m, nums):
    """The middle of the part's pad centres: the origin of JLC's library parts. KiCad's own origin is
    pin 1 on through-hole parts and the same middle on SMD ones, except on J2: JLC's 15 Dec 2026 preview,
    made with KiCad's origin, drew J2 0.96 mm too far right, and its pads' middle is 0.95 mm to the left."""
    ps = [p.GetPosition() for p in m.Pads() if nums is None or p.GetNumber() in nums]
    xs, ys = [p.x for p in ps], [p.y for p in ps]
    return (min(xs) + max(xs)) / 2e6, (min(ys) + max(ys)) / 2e6


def row_angle(m, nums):
    """JLC rotation of a through-hole connector: JLC's header and socket parts lie with their row
    running to the right from pin 1 at 0 deg, so the angle (counter-clockwise, y up) is the direction
    from pin 1 to the next pin in the same row (pin 3 on a 2-row odd/even header). J8's library part
    (screw terminal C8465) has its wire openings at the top at 0 deg, KiCad's has them at the bottom:
    half a turn more. JLC's 15 Dec 2026 preview without it drew the openings facing into the board."""
    pads = {p.GetNumber(): p.GetPosition() for p in m.Pads()}
    nums = nums or sorted((n for n in pads if n.isdigit()), key=int)
    first = nums[0]
    # two rows (odd/even numbering) when some pad is off pin 1's line in both x and y
    rows2 = any(abs(pads[n].x - pads[first].x) > 1000 and abs(pads[n].y - pads[first].y) > 1000 for n in nums)
    a, c = pads[first], pads[str(int(first) + (2 if rows2 else 1))]
    half = 180 if "TerminalBlock_Phoenix_MKDS" in m.GetFPID().GetLibItemName().wx_str() else 0
    return (math.degrees(math.atan2(-(c.y - a.y), c.x - a.x)) + half) % 360


for ref, val, fp, code, m, nums in parts():
    e = bom.setdefault(code or (val, fp), [val, fp, code, []])
    e[3].append(ref)
    if val not in e[0].split(" / "):
        e[0] += " / " + val
    x, y = centre(m, nums)
    if tht(m):
        rot = row_angle(m, nums)
    else:
        fix = ROT_FIX.get(fp)
        if fix is None:
            fix = next((v for k, v in ROT_PREFIX if fp.startswith(k)), 0)
        rot = (m.GetOrientationDegrees() + fix) % 360
    rows.append([ref, val, fp, "%.3fmm" % x, "%.3fmm" % -y,
                 "Top" if m.GetLayer() == pcbnew.F_Cu else "Bottom", "%.1f" % (round(rot, 1) % 360)])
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
arows = BOM.assembly_rows(intent)
with open(os.path.join(out, f"{NAME}-assembly-bom.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(arows[0]))
    w.writeheader()
    w.writerows(arows)
try:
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
    wb.properties.created = wb.properties.modified = DAY
    wb.save(os.path.join(out, f"{NAME}-assembly-bom.xlsx"))
except ImportError:
    print("openpyxl missing: no .xlsx BOM")
cent = []
for ref, val, fp, code, m, nums in parts():
    x, y = centre(m, nums)
    cent.append([ref, val, fp, "%.3f" % x, "%.3f" % -y, "%.1f" % (m.GetOrientationDegrees() % 360),
                 "Top" if m.GetLayer() == pcbnew.F_Cu else "Bottom", "THT" if tht(m) else "SMD"])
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
smd = sum(len(m.Pads()) for _, _, _, _, m, _ in parts() if not tht(m))
thj = sum(len(nums) if nums else len(m.Pads()) for _, _, _, _, m, nums in parts() if tht(m))
print(f"BOM lines {len(bom)}, placed parts {len(rows)}, SMD pads {smd}, through-hole joints {thj}, missing LCSC: {missing}")
assert not missing, "every assembled part needs an LCSC number"
