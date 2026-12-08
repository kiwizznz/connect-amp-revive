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

# solid (not thermal) pour connection for the module's ground pad and the USB shell
for ref, num in (("U1", "41"), ("J3", "S1"), ("J4", "3")):
    for pad in fps[ref].Pads():
        if pad.GetNumber() == num:
            pad.SetZoneConnection(pcbnew.ZONE_CONNECTION_FULL)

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


def rect_of(m, grow=0.5):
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
occupied.append(rect_of(fps["J3"], grow=4.0))   # room for the USB-C fan-out behind the pads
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

# ------------------------------------------------------------------ USB-C pre-routes
# The receptacle splits VBUS (A4/B9 and A9/B4) and GND (A1/B12 and B1/A12) across the pad row;
# the router can't reach the outer ones, so join them here: GND to the shell, VBUS by a bottom bridge.
def j3_preroute():
    m = fps["J3"]
    cx0, cy0 = pcbnew.ToMM(m.GetPosition().x) - OX, pcbnew.ToMM(m.GetPosition().y) - OY
    th = math.radians(m.GetOrientationDegrees())
    ref = [p for p in m.Pads() if p.GetNumber() == "A4"][0]
    want = pad_xy(ref)
    # find the local->board mapping that puts A4 (local -2.45, -4.045) where KiCad has it
    for sgn in (1, -1):
        c, s_ = math.cos(sgn * th), math.sin(sgn * th)
        f = lambda lx, ly: (cx0 + lx * c + ly * s_, cy0 - lx * s_ + ly * c)
        if math.hypot(f(-2.45, -4.045)[0] - want[0], f(-2.45, -4.045)[1] - want[1]) < 0.01:
            W = f
            break
    else:
        raise SystemExit("J3 transform not found")
    PY = -4.045          # pad row centre (local y); the board interior is toward -y

    def D(lx, d):        # local x, depth behind the pad row
        return W(lx, PY - d)

    def trk(pts, net, layer=pcbnew.F_Cu, w=0.15):
        for a_, b_ in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(board); t.SetStart(P(*a_)); t.SetEnd(P(*b_)); t.SetWidth(MM(w))
            t.SetLayer(layer); t.SetNet(netinfo[net]); board.Add(t)

    def via(pt, net):
        v = pcbnew.PCB_VIA(board); v.SetPosition(P(*pt)); v.SetWidth(MM(0.6)); v.SetDrill(MM(0.3))
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetNet(netinfo[net]); board.Add(v)

    net = {p.GetNumber(): p.GetNetname() for p in m.Pads()}
    # GND pads at both ends of the row -> the nearest shell tab
    trk([D(-3.25, 0), W(-4.32, -3.13)], "GND", w=0.35)
    trk([D(3.25, 0), W(4.32, -3.13)], "GND", w=0.35)
    # D- (B7, A7): a via behind each pad, joined on the bottom layer
    dm = net["A7"]
    trk([D(-0.75, 0), D(-0.85, 1.45)], dm); via(D(-0.85, 1.45), dm)
    trk([D(0.25, 0), D(0.35, 1.45)], dm); via(D(0.35, 1.45), dm)
    trk([D(-0.85, 1.45), D(0.35, 1.45)], dm, layer=pcbnew.B_Cu, w=0.2)
    # D+ (A6, B6): on top, between the D- vias, joined behind them
    dp = net["A6"]
    trk([D(-0.25, 0), D(-0.25, 2.35), D(1.05, 2.35), D(1.05, 1.25), D(0.75, 0.95), D(0.75, 0)], dp)
    # CC1 / CC2 stubs out of the pad row
    trk([D(-1.25, 0), D(-1.25, 0.95), D(-1.6, 1.3), D(-1.6, 2.3)], net["A5"])
    trk([D(1.75, 0), D(1.75, 2.3)], net["B5"])
    # VBUS: both pad pairs down to vias, bridged on the bottom layer
    vb = net["A4"]
    trk([D(-2.45, 0), D(-2.45, 3.1)], vb, w=0.4); via(D(-2.45, 3.1), vb)
    trk([D(2.45, 0), D(2.45, 3.1)], vb, w=0.4); via(D(2.45, 3.1), vb)
    trk([D(-2.45, 3.1), D(2.45, 3.1)], vb, layer=pcbnew.B_Cu, w=0.4)


j3_preroute()

# ------------------------------------------------------------------ GND fan-out vias
# Every GND pad gets a short stub to a via into the bottom pour, so the autorouter never has
# to route GND (the pours on both sides do it).
def fanout():
    obst = []   # (x, y, radius) of pads and vias, board mm
    for m in board.GetFootprints():
        for pad in m.Pads():
            bb = pad.GetBoundingBox()
            obst.append(((pcbnew.ToMM(bb.GetX()) - OX, pcbnew.ToMM(bb.GetY()) - OY,
                          pcbnew.ToMM(bb.GetRight()) - OX, pcbnew.ToMM(bb.GetBottom()) - OY),
                         (m.GetReference(), pad.GetNumber(), pad.GetPosition().x, pad.GetPosition().y)))
    for t in board.GetTracks():     # pre-routes (USB-C) as obstacles too
        a0, b0 = t.GetStart(), t.GetEnd()
        w = pcbnew.ToMM(t.GetWidth()) / 2 if t.GetClass() == "PCB_TRACK" else 0.3
        xa, ya = pcbnew.ToMM(a0.x) - OX, pcbnew.ToMM(a0.y) - OY
        xb, yb = pcbnew.ToMM(b0.x) - OX, pcbnew.ToMM(b0.y) - OY
        for k in range(0, 11):
            x_ = xa + (xb - xa) * k / 10; y_ = ya + (yb - ya) * k / 10
            obst.append(((x_ - w, y_ - w, x_ + w, y_ + w), ("trk", k, x_, y_)))
    vias = []
    VR = 0.3 + 0.25    # via radius + clearance
    n = 0
    for m in board.GetFootprints():
        for pad in m.Pads():
            if pad.GetNetname() != "GND" or pad.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH):
                continue
            px, py = pad_xy(pad)
            bb = pad.GetBoundingBox()
            hw = pcbnew.ToMM(bb.GetWidth()) / 2; hh = pcbnew.ToMM(bb.GetHeight()) / 2
            done = False
            for d in (0.95, 1.3, 1.8):
                for ang in range(0, 360, 30):
                    a = math.radians(ang)
                    vx = px + math.cos(a) * (hw + d * 0.5 + 0.3) if abs(math.cos(a)) > 0.01 else px
                    vy = py + math.sin(a) * (hh + d * 0.5 + 0.3) if abs(math.sin(a)) > 0.01 else py
                    ok = True
                    # via body, and the stub (0.4 mm wide) sampled along its length
                    samples = [(vx, vy, VR)] + [(px + (vx - px) * k / 6, py + (vy - py) * k / 6, 0.2 + 0.22)
                                                for k in range(1, 6)]
                    me = (m.GetReference(), pad.GetNumber(), pad.GetPosition().x, pad.GetPosition().y)
                    for (a0, b0, c0, d0), q in obst:
                        if q == me:
                            continue
                        for sx, sy, rad in samples:
                            cx = min(max(sx, a0), c0); cy = min(max(sy, b0), d0)
                            if math.hypot(sx - cx, sy - cy) < rad:
                                ok = False; break
                        if not ok:
                            break
                    if ok:
                        ok = all(math.hypot(vx - x2, vy - y2) > 1.0 for x2, y2 in vias)
                    if ok:
                        ok = X_L + 0.8 < vx < X_R - 0.8 and Y_FRONT + 0.8 < vy
                    if not ok:
                        continue
                    v = pcbnew.PCB_VIA(board); v.SetPosition(P(vx, vy)); v.SetWidth(MM(0.6)); v.SetDrill(MM(0.3))
                    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetNet(netinfo["GND"]); board.Add(v)
                    t = pcbnew.PCB_TRACK(board); t.SetStart(P(px, py)); t.SetEnd(P(vx, vy)); t.SetWidth(MM(0.4))
                    t.SetLayer(pcbnew.F_Cu); t.SetNet(netinfo["GND"]); board.Add(t)
                    vias.append((vx, vy)); n += 1; done = True
                    break
                if done:
                    break
            if not done:
                print("no GND via for", m.GetReference(), pad.GetNumber())
    print("GND fan-out vias:", n)


fanout()

# ------------------------------------------------------------------ edge keep-outs (the router ignores edge clearance)
def keepout(x0, y0, x1, y1):
    z = pcbnew.ZONE(board); z.SetIsRuleArea(True); z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True)
    z.SetDoNotAllowCopperPour(False); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.B_Cu)
    z.SetLayerSet(ls)
    ol = z.Outline(); ol.NewOutline()
    for px, py in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        ol.Append(MM(px + OX), MM(py + OY))
    board.Add(z)


K = 0.7
segs = [(OUTLINE[i], OUTLINE[(i + 1) % len(OUTLINE)]) for i in range(len(OUTLINE))]
segs += [(sl[i], sl[(i + 1) % 4]) for i in range(4)]
for (xa, ya), (xb, yb) in segs:
    keepout(min(xa, xb) - K, min(ya, yb) - K, max(xa, xb) + K, max(ya, yb) + K)

# ------------------------------------------------------------------ rules, net classes, pours
ds.m_CopperEdgeClearance = MM(0.3)
ds.m_TrackMinWidth = MM(0.15)
ds.m_ViasMinSize = MM(0.6)
ds.m_MinThroughDrill = MM(0.3)
ds.m_HoleClearance = MM(0.25)
nset = ds.m_NetSettings
default = nset.m_DefaultNetClass
default.SetTrackWidth(MM(0.25)); default.SetClearance(MM(0.2)); default.SetViaDiameter(MM(0.6)); default.SetViaDrill(MM(0.3))
pwr = pcbnew.NETCLASS("Power"); pwr.SetTrackWidth(MM(0.4)); pwr.SetClearance(MM(0.2))
pwr.SetViaDiameter(MM(0.8)); pwr.SetViaDrill(MM(0.4))
nset.m_NetClasses["Power"] = pwr
power_like = ["+5V", "+5V_HDR", "+3V3"] + [n for n in netinfo if n.startswith("Net-(D3") or n.startswith("Net-(D1") or n.startswith("Net-(F1")]
for n in power_like:
    netinfo[n].SetNetClass(pwr)


def pour(layer, net):
    z = pcbnew.ZONE(board); z.SetLayer(layer); z.SetNet(netinfo[net])
    z.SetMinThickness(MM(0.25)); z.SetLocalClearance(MM(0.3)); z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefGap(MM(0.3)); z.SetThermalReliefSpokeWidth(MM(0.4))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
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
