"""Builds the carrier PCB: rev 1 outline, holes and tab cutout, J1/J2 at the proven positions,
all parts placed with nets assigned. NOT routed.

    kicad-cli sch export netlist -o /tmp/carrier.net ../kicad/carrier.kicad_sch
    python3 build_pcb.py /tmp/carrier.net ../kicad/carrier.kicad_pcb
"""
import math
import os
import sys

import pcbnew
from sexp import parse, find, find1

NET, OUT = sys.argv[1], sys.argv[2]
KDIR = os.path.dirname(os.path.abspath(OUT))
MM = pcbnew.FromMM

# geometry from hardware/rev1/generator/pcb.py (origin = hole 2 centre, y grows toward the back edge)
X_L, X_R = -4.9, 79.4
Y_FRONT, Y_BACK, Y_TAB = -124.2, 3.9, 9.6
X_TAB = 22.2
SLOT = (X_R - 7.8, X_R - 1.95, Y_BACK - 5.9, Y_BACK - 2.0)
HOLES = {"H1": (38.12, -120.09, 0.75), "H2": (0.0, 0.0, 0.0), "H3": (70.76, -10.24, 0.75)}
HOLE_D = 4.5
OX, OY = 30.0, 140.0

board = pcbnew.BOARD()
board.SetCopperLayerCount(2)
ds = board.GetDesignSettings()
ds.SetBoardThickness(MM(1.6))


def P(x, y):
    return pcbnew.VECTOR2I(MM(x + OX), MM(y + OY))


def seg(a, b, layer=pcbnew.Edge_Cuts, w=0.1):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(P(*a)); s.SetEnd(P(*b)); s.SetLayer(layer); s.SetWidth(MM(w))
    board.Add(s)


pts = [(X_L, Y_FRONT), (X_R, Y_FRONT), (X_R, Y_BACK), (X_TAB, Y_BACK), (X_TAB, Y_TAB), (X_L, Y_TAB)]
for i in range(len(pts)):
    seg(pts[i], pts[(i + 1) % len(pts)])
x0, x1, y0, y1 = SLOT
sl = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
for i in range(4):
    seg(sl[i], sl[(i + 1) % 4])

# nets
x = parse(open(NET).read())[0]
pin_net, netinfo = {}, {}
for n in find(find1(x, "nets"), "net"):
    name = find1(n, "name")[1].lstrip("/")
    if name.startswith("unconnected-"):
        continue
    ni = pcbnew.NETINFO_ITEM(board, name); board.Add(ni); netinfo[name] = ni
    for d in find(n, "node"):
        pin_net[(find1(d, "ref")[1], find1(d, "pin")[1])] = name
comps = []
for c in find(find1(x, "components"), "comp"):
    ref = find1(c, "ref")[1]
    if ref.startswith("#"):
        continue
    comps.append((ref, find1(c, "value")[1], find1(c, "footprint")[1]))

fps = {}
for ref, val, fp in comps:
    lib, name = fp.split(":")
    path = os.path.join(KDIR, "carrier.pretty") if lib == "carrier" else f"/usr/share/kicad/footprints/{lib}.pretty"
    m = pcbnew.FootprintLoad(path, name)
    m.SetReference(ref); m.SetValue(val)
    m.SetFPID(pcbnew.LIB_ID(lib, name))
    for pad in m.Pads():
        net = pin_net.get((ref, pad.GetNumber()))
        if net:
            pad.SetNet(netinfo[net])
    board.Add(m)
    fps[ref] = m


def place(ref, x, y, rot=0):
    m = fps[ref]
    m.SetOrientationDegrees(rot)
    m.SetPosition(P(x, y))


# mounting holes: NPTH, slotted on H1/H3 as rev 1
for ref, (hx, hy, slot) in HOLES.items():
    m = pcbnew.FOOTPRINT(board); m.SetReference(ref); m.SetValue("M3 slotted" if slot else "M3")
    m.Reference().SetVisible(False)
    pad = pcbnew.PAD(m); pad.SetAttribute(pcbnew.PAD_ATTRIB_NPTH); pad.SetLayerSet(pad.UnplatedHoleMask())
    if slot:
        pad.SetShape(pcbnew.PAD_SHAPE_OVAL); sz = pcbnew.VECTOR2I(MM(HOLE_D), MM(HOLE_D + 2 * slot))
        pad.SetSize(sz); pad.SetDrillShape(pcbnew.PAD_DRILL_SHAPE_OBLONG); pad.SetDrillSize(sz)
    else:
        pad.SetShape(pcbnew.PAD_SHAPE_CIRCLE); sz = pcbnew.VECTOR2I(MM(HOLE_D), MM(HOLE_D))
        pad.SetSize(sz); pad.SetDrillSize(sz)
    m.Add(pad)
    c = pcbnew.FP_SHAPE(m); c.SetShape(pcbnew.SHAPE_T_CIRCLE); c.SetLayer(pcbnew.F_CrtYd); c.SetWidth(MM(0.05))
    c.SetCenter(pcbnew.VECTOR2I(0, 0)); c.SetEnd(pcbnew.VECTOR2I(MM(HOLE_D / 2 + 2.5), 0)); m.Add(c)
    board.Add(m)
    m.SetPosition(P(hx, hy))

# fixed parts (same positions as the rev 1 board that fit-checked)
place("J1", 20.1, -3.0, 90)
place("J2", 8.3, 6.5, 0)
# modules (PLACEHOLDER positions)
place("U1", 6.0, -15.5, 0)      # pad 1 of the DevKit's J1 row; rows run along x, USB toward +x
place("U2", 4.0, -50.0, 0)      # DAC module control header pad 1
place("U3", 40.0, -58.0, 90)
place("U4", 60.0, -58.0, 90)

# everything else: rows, grouped by function, from y = -76 toward the front edge
groups = [
    ["F1", "D1", "D2", "C1", "C2"],
    ["R1", "R2", "R3", "R4"],
    ["Q1", "Q2", "Q3", "Q4", "R5", "R6", "R7", "R8", "R9", "R10", "R11", "R12", "R13", "R14", "R15", "R16"],
    ["C3", "C4"] + [f"R{i}" for i in range(17, 44)],
    [f"R{i}" for i in range(44, 54)],
]


def bbox(m):
    """Pad extents at the origin plus a 0.6 mm margin (courtyard caches aren't built here)."""
    m.SetOrientationDegrees(0); m.SetPosition(pcbnew.VECTOR2I(0, 0))
    xs, ys = [], []
    for pad in m.Pads():
        bb = pad.GetBoundingBox()
        xs += [pcbnew.ToMM(bb.GetX()), pcbnew.ToMM(bb.GetRight())]
        ys += [pcbnew.ToMM(bb.GetY()), pcbnew.ToMM(bb.GetBottom())]
    g = 0.6
    return min(xs) - g, min(ys) - g, max(xs) + g, max(ys) + g


X0, XMAX = X_L + 1.0, X_R - 1.0
X, Y, rowh = X0, -76.0, 0.0
for grp in groups:
    for ref in grp:
        a, b, c, d = bbox(fps[ref])
        w, h = c - a, d - b
        if X + w > XMAX:
            X = X0; Y -= rowh + 1.0; rowh = 0
        place(ref, X - a, Y - d)
        X += w + 1.0; rowh = max(rowh, h)
    X = X0; Y -= rowh + 3.0; rowh = 0
assert Y > Y_FRONT + 2, f"ran out of board: {Y}"

# notes on the fab layer
for i, t in enumerate(["CARRIER REV A - DRAFT PLACEMENT, NOT ROUTED",
                       "U1/U2 positions and footprints are placeholders",
                       "All parts on F (faces down in the unit, like the old board)"]):
    tx = pcbnew.PCB_TEXT(board); tx.SetText(t); tx.SetLayer(pcbnew.Cmts_User)
    tx.SetPosition(P(X_L, Y_FRONT - 4 - 3 * i)); tx.SetTextSize(pcbnew.VECTOR2I(MM(1.5), MM(1.5)))
    tx.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
    board.Add(tx)

board.BuildConnectivity()
pcbnew.SaveBoard(OUT, board)
b2 = pcbnew.LoadBoard(OUT)
rep = os.path.join(KDIR, "drc-report.txt")
pcbnew.WriteDRCReport(b2, rep, pcbnew.EDA_UNITS_MILLIMETRES, False)
print("saved", OUT, "parts", len(fps), "unrouted connections",
      b2.GetConnectivity().GetUnconnectedCount(False) if hasattr(b2.GetConnectivity(), "GetUnconnectedCount") else "?")
