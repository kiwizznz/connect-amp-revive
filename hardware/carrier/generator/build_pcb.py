"""Builds the carrier PCB: rev 1 outline, holes and tab cutout, J1/J2 at the proven positions,
the ESP32 module, DAC, USB-C and regulator at fixed spots, and every small part placed next to
what it connects to. Writes the board (unrouted) and a Specctra DSN for Freerouting.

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
OUTLINE = [(X_L, Y_FRONT), (X_R, Y_FRONT), (X_R, Y_BACK), (X_TAB, Y_BACK), (X_TAB, Y_TAB), (X_L, Y_TAB)]
POWER_NETS = {"GND", "+5V", "+3V3"}

# fixed parts: ref -> (x, y, rotation)
FIXED = {
    "J1": (20.1, -3.0, 90),       # same spot as the rev 1 board that fit-checked
    "J2": (8.3, 6.5, 0),
    "U1": (44.0, -66.0, 0),       # ESP32-S3-WROOM-1U, u.FL end toward the front edge
    "J3": (X_L + 3.7, -70.0, 270),  # USB-C, opening on the left edge
    "U2": (14.0, -38.0, 0),       # DAC, between the module's I2S pins and J1 audio pins 12/14
    "U3": (40.0, -24.0, 0),
    "U4": (58.0, -24.0, 0),
    "U5": (26.0, -54.0, 0),       # 3.3V LDO next to the module's 3V3 pin
}
# parts with only power nets: put them next to a given pad
ANCHOR = {"C1": ("D1", "1"), "C2": ("D1", "1"), "C5": ("U5", "1"), "C6": ("U5", "5"),
          "C7": ("U1", "2"), "C8": ("U1", "2"), "C9": ("U2", "1"), "C10": ("U2", "20"),
          "C11": ("U2", "8"), "C12": ("U2", "8"), "C3": ("U3", "20"), "C4": ("U4", "20"),
          "J4": ("U1", "37")}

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


for i in range(len(OUTLINE)):
    seg(OUTLINE[i], OUTLINE[(i + 1) % len(OUTLINE)])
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
    fields = {}
    fl = find1(c, "fields")
    if fl:
        for f in find(fl, "field"):
            fields[find1(f, "name")[1]] = f[2] if len(f) > 2 else ""
    dnp = any(isinstance(p, list) and p and str(p[0]) == "property" and find1(p, "name") and find1(p, "name")[1] == "dnp"
              for p in c)
    comps.append((ref, find1(c, "value")[1], find1(c, "footprint")[1], fields, dnp))

fps = {}
for ref, val, fp, fields, dnp in comps:
    lib, name = fp.split(":")
    m = pcbnew.FootprintLoad(f"/usr/share/kicad/footprints/{lib}.pretty", name)
    m.SetReference(ref); m.SetValue(val)
    m.SetFPID(pcbnew.LIB_ID(lib, name))
    if "LCSC" in fields:
        m.SetField("LCSC", fields["LCSC"]) if hasattr(m, "SetField") else None
    if len(m.Pads()) <= 6:     # small parts: smaller silkscreen reference
        m.Reference().SetTextSize(pcbnew.VECTOR2I(MM(0.8), MM(0.8)))
        m.Reference().SetTextThickness(MM(0.12))
    if dnp:
        m.SetAttributes(m.GetAttributes() | pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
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


# the module's thermal vias are 0.2 mm in the stock footprint; JLC's standard minimum is 0.3 mm
for pad in fps["U1"].Pads():
    if pad.GetDrillSize().x and pad.GetDrillSize().x < MM(0.3):
        pad.SetDrillSize(pcbnew.VECTOR2I(MM(0.3), MM(0.3)))

# mounting holes: NPTH, slotted on H1/H3 as rev 1
for ref, (hx, hy, slot) in HOLES.items():
    m = pcbnew.FOOTPRINT(board); m.SetReference(ref); m.SetValue("M3 slotted" if slot else "M3")
    m.Reference().SetVisible(False)
    m.Value().SetVisible(False)
    m.SetAttributes(pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES | pcbnew.FP_BOARD_ONLY)
    pad = pcbnew.PAD(m); pad.SetAttribute(pcbnew.PAD_ATTRIB_NPTH); pad.SetLayerSet(pad.UnplatedHoleMask())
    if slot:
        pad.SetShape(pcbnew.PAD_SHAPE_OVAL); sz = pcbnew.VECTOR2I(MM(HOLE_D), MM(HOLE_D + 2 * slot))
        pad.SetSize(sz); pad.SetDrillShape(pcbnew.PAD_DRILL_SHAPE_OBLONG); pad.SetDrillSize(sz)
    else:
        pad.SetShape(pcbnew.PAD_SHAPE_CIRCLE); sz = pcbnew.VECTOR2I(MM(HOLE_D), MM(HOLE_D))
        pad.SetSize(sz); pad.SetDrillSize(sz)
    m.Add(pad)
    c = pcbnew.FP_SHAPE(m); c.SetShape(pcbnew.SHAPE_T_CIRCLE); c.SetLayer(pcbnew.F_CrtYd); c.SetWidth(MM(0.05))
    c.SetCenter(pcbnew.VECTOR2I(0, 0)); c.SetEnd(pcbnew.VECTOR2I(MM(HOLE_D / 2 + 2.0), 0)); m.Add(c)
    board.Add(m)
    m.SetPosition(P(hx, hy))

# ------------------------------------------------------------------ placement
occupied = []   # (x0, y0, x1, y1) in board mm


def rect_of(m, grow=0.35):
    bb = m.GetBoundingBox(False, False)
    return (pcbnew.ToMM(bb.GetX()) - OX - grow, pcbnew.ToMM(bb.GetY()) - OY - grow,
            pcbnew.ToMM(bb.GetRight()) - OX + grow, pcbnew.ToMM(bb.GetBottom()) - OY + grow)


def free(r):
    a, b, c, d = r
    if a < X_L + 0.5 or c > X_R - 0.5 or b < Y_FRONT + 0.5:
        return False
    if d > Y_BACK - 0.5 and not (c < X_TAB - 0.5 and d < Y_TAB - 0.5):
        return False
    sx0, sx1, sy0, sy1 = SLOT
    if c > sx0 - 0.5 and a < sx1 + 0.5 and d > sy0 - 0.5 and b < sy1 + 0.5:
        return False
    for hx, hy, slot in HOLES.values():
        cx = min(max(hx, a), c); cy = min(max(hy, b), d)
        dy = max(0, abs(cy - hy) - slot)
        if math.hypot(cx - hx, dy) < HOLE_D / 2 + 1.0:
            return False
    for o in occupied:
        if a < o[2] and c > o[0] and b < o[3] and d > o[1]:
            return False
    return True


def pad_xy(pad):
    p = pad.GetPosition()
    return pcbnew.ToMM(p.x) - OX, pcbnew.ToMM(p.y) - OY


for ref, (fx, fy, fr) in FIXED.items():
    place(ref, fx, fy, fr)
    occupied.append(rect_of(fps[ref]))
placed = list(FIXED)


def targets(ref):
    """Per own pad: positions of the placed pads it shares a signal net with."""
    out = []
    for pad in fps[ref].Pads():
        net = pad.GetNetname()
        if not net or net in POWER_NETS:
            continue
        pts = [pad_xy(q) for r2 in placed for q in fps[r2].Pads() if q.GetNetname() == net]
        if pts:
            out.append((pad.GetNumber(), pts))
    return out


def cost(ref, tg):
    m = fps[ref]
    pads = {p.GetNumber(): pad_xy(p) for p in m.Pads()}
    s = 0.0
    for num, pts in tg:
        px, py = pads[num]
        s += min(math.hypot(px - qx, py - qy) for qx, qy in pts)
    return s


todo = [r for r in fps if r not in placed]
while todo:
    # most-attached part first
    scored = []
    for r in todo:
        tg = targets(r)
        if r in ANCHOR:
            a, pn = ANCHOR[r]
            if a not in placed:
                continue
            tg = [(p.GetNumber(), [pad_xy(q) for q in fps[a].Pads() if q.GetNumber() == pn][:1]) for p in fps[r].Pads()][:1]
            scored.append((1, r, tg))   # after everything with signal nets
            continue
        scored.append((-sum(len(t[1]) for t in tg), r, tg))
    scored.sort()
    _, ref, tg = scored[0]
    todo.remove(ref)
    m = fps[ref]
    if tg:
        allp = [p for _, pts in tg for p in pts]
        tx = sum(p[0] for p in allp) / len(allp); ty = sum(p[1] for p in allp) / len(allp)
    else:
        tx, ty = 10.0, -100.0
    best = None
    for ring in range(0, 120):
        rr = ring * 0.5
        cands = [(tx, ty)] if ring == 0 else []
        if ring:
            n = max(8, int(2 * math.pi * rr / 0.5))
            cands = [(tx + rr * math.cos(2 * math.pi * k / n), ty + rr * math.sin(2 * math.pi * k / n)) for k in range(n)]
        for cx, cy in cands:
            cx = round(cx * 4) / 4; cy = round(cy * 4) / 4
            for rot in (0, 90, 180, 270):
                place(ref, cx, cy, rot)
                r = rect_of(m)
                if free(r):
                    c = cost(ref, tg) + 0.6 * rr
                    if best is None or c < best[0]:
                        best = (c, cx, cy, rot)
        if best and rr > 3.0 + best[0] * 0:
            break
    assert best, f"no room for {ref}"
    _, cx, cy, rot = best
    place(ref, cx, cy, rot)
    occupied.append(rect_of(m))
    placed.append(ref)

# ------------------------------------------------------------------ rules, net classes, pours
ds.m_CopperEdgeClearance = MM(0.3)
ds.m_TrackMinWidth = MM(0.15)
ds.m_ViasMinSize = MM(0.6)
ds.m_MinThroughDrill = MM(0.3)
ds.m_HoleClearance = MM(0.25)
nset = ds.m_NetSettings
default = nset.m_DefaultNetClass
default.SetTrackWidth(MM(0.25)); default.SetClearance(MM(0.2)); default.SetViaDiameter(MM(0.6)); default.SetViaDrill(MM(0.3))
pwr = pcbnew.NETCLASS("Power"); pwr.SetTrackWidth(MM(0.6)); pwr.SetClearance(MM(0.25))
pwr.SetViaDiameter(MM(0.8)); pwr.SetViaDrill(MM(0.4))
nset.m_NetClasses["Power"] = pwr
power_like = ["+5V", "+5V_HDR", "+3V3"] + [n for n in netinfo if n.startswith("Net-(D3") or n.startswith("Net-(D1") or n.startswith("Net-(F1")]
for n in power_like:
    netinfo[n].SetNetClass(pwr)


def pour(layer, net):
    z = pcbnew.ZONE(board); z.SetLayer(layer); z.SetNet(netinfo[net])
    z.SetMinThickness(MM(0.25)); z.SetLocalClearance(MM(0.3)); z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefGap(MM(0.3)); z.SetThermalReliefSpokeWidth(MM(0.4))
    ol = z.Outline(); ol.NewOutline()
    for (px, py) in OUTLINE:
        ol.Append(MM(px + OX), MM(py + OY))
    board.Add(z)


pour(pcbnew.B_Cu, "GND")
pour(pcbnew.F_Cu, "GND")

for i, t in enumerate(["CARRIER REV A - parts on this side face DOWN in the unit"]):
    tx = pcbnew.PCB_TEXT(board); tx.SetText(t); tx.SetLayer(pcbnew.Cmts_User)
    tx.SetPosition(P(X_L, Y_FRONT - 4 - 3 * i)); tx.SetTextSize(pcbnew.VECTOR2I(MM(1.5), MM(1.5)))
    tx.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
    board.Add(tx)

board.BuildConnectivity()
pcbnew.SaveBoard(OUT, board)
print("saved", OUT, "parts", len(fps))
