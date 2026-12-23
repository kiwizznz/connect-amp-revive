"""Places the debug board (rev B2) and writes the board with its hand-made tracks, ready for the router's.

    kicad-cli sch export netlist -o /tmp/debugboard.net ../kicad/debugboard.kicad_sch
    python3 build_pcb.py /tmp/debugboard.net ../kicad/debugboard.kicad_pcb

Layout (100 x 100 mm, 2 layers, all parts on top), signal flow bottom to top:
  bottom edge   J1 (cable to the amp), J4 test row, J3 patch panel, test points, JP2, J5
  lower band    the 12 input channels in a row, in patch-panel order
  middle        power and the speaker-sense ADC (J8, J9) on the left, drivers and their LEDs on the
                right; front panel J2/J10 on the right edge
  top           the plug-in ESP32-S3 DevKit on two 1x22 sockets (USB ports at its right end), with
                the DAC and the 3.3 V regulator underneath it; expander and 5 V buffer to its right
Big parts sit at fixed spots; every small part is placed next to the pads it connects to,
inside its block's area. Those spots are frozen in ../kicad/placement.json, because the search
follows the nets: without the file, a small change in the schematic could move parts off their
tracks. Delete the file to place from scratch (the board then has to be routed again as well).
Deterministic: the same netlist gives the same board.
"""
import json
import math
import os
import sys

import pcbnew
from sexp import parse, find, find1
import design as D

NET, OUT = sys.argv[1], sys.argv[2]
KICAD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "kicad")
FPLIB = os.path.join(KICAD, "debugboard.pretty")
FROZEN_AT = os.path.join(KICAD, "placement.json")
FROZEN = json.load(open(FROZEN_AT)) if os.path.exists(FROZEN_AT) else {}     # ref -> [x, y, rotation]
MM = pcbnew.FromMM
V = pcbnew.VECTOR2I
W, H = 100.0, 100.0
OX, OY = 100.0, 50.0          # board origin on the KiCad page
EDGE = 0.6                    # parts keep this far from the board edge
GNDN = "GND"
POWER = {"+5V", "+3V3", "+3V3A", "+5VA", "+5V_AMP", "ESP_5V", "AMP_AGND"}

board = pcbnew.BOARD()
board.SetCopperLayerCount(2)
ds = board.GetDesignSettings()
ds.SetBoardThickness(MM(1.6))


def P(x, y):
    return V(MM(x + OX), MM(y + OY))


def bx(v):
    return pcbnew.ToMM(v.x) - OX, pcbnew.ToMM(v.y) - OY


def seg(a, b, layer=pcbnew.Edge_Cuts, w=0.1):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(P(*a)); s.SetEnd(P(*b)); s.SetLayer(layer); s.SetWidth(MM(w))
    board.Add(s)


OUTLINE = [(0, 0), (W, 0), (W, H), (0, H)]
for i in range(4):
    seg(OUTLINE[i], OUTLINE[(i + 1) % 4])

# ------------------------------------------------------------------ netlist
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
    fields = {}
    fl = find1(c, "fields")
    if fl:
        for f in find(fl, "field"):
            fields[find1(f, "name")[1]] = f[2] if len(f) > 2 else ""
    props = {find1(p, "name")[1]: (find1(p, "value")[1] if find1(p, "value") else "")
             for p in c if isinstance(p, list) and p and str(p[0]) == "property"}
    path = find1(find1(c, "sheetpath"), "tstamps")[1] + find1(c, "tstamps")[1]
    comps.append((ref, find1(c, "value")[1], find1(c, "footprint")[1], fields, "dnp" in props, path))

fps, dnp = {}, set()
for ref, val, fp, fields, is_dnp, path in comps:
    lib, name = fp.split(":")
    libdir = FPLIB if lib == "debugboard" \
        else f"/usr/share/kicad/footprints/{lib}.pretty"
    m = pcbnew.FootprintLoad(libdir, name)
    m.SetReference(ref); m.SetValue(val)
    m.SetFPID(pcbnew.LIB_ID(lib, name))
    m.SetPath(pcbnew.KIID_PATH(path))
    for k, v in fields.items():
        m.SetProperty(k, v)
    if len(m.Pads()) <= 6 and not ref.startswith(("J", "SW", "TP", "H")):
        m.Reference().SetTextSize(V(MM(0.7), MM(0.7)))
        m.Reference().SetTextThickness(MM(0.12))
    if is_dnp:
        dnp.add(ref)
        m.SetAttributes(m.GetAttributes() | pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
    for pad in m.Pads():
        net = pin_net.get((ref, pad.GetNumber()))
        if net:
            pad.SetNet(netinfo[net])
    board.Add(m)
    fps[ref] = m


def net_refs(net):
    return sorted({r for (r, p), n in pin_net.items() if n == net})


# J1's ground pins sit between other pins: diagonal spokes reach the pour, straight ones can't
for pad in fps["J1"].Pads():
    if pad.GetNetname() == GNDN:
        pad.SetThermalSpokeAngleDegrees(45)

# ------------------------------------------------------------------ geometry cache
GEO = {}


def geo(ref, rot):
    """(bbox, pads) of a footprint at the origin with this rotation; bbox excludes text."""
    key = (ref, rot % 360)
    if key not in GEO:
        m = fps[ref]
        m.SetOrientationDegrees(rot % 360); m.SetPosition(V(0, 0))
        bb = m.GetBoundingBox(False, False)
        box = (pcbnew.ToMM(bb.GetX()), pcbnew.ToMM(bb.GetY()), pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom()))
        pads = [(p.GetNumber(), pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y), p.GetNetname())
                for p in m.Pads()]
        GEO[key] = (box, pads)
    return GEO[key]


occupied = []          # (x0, y0, x1, y1, ref)
placed_pads = {}       # net -> [(x, y)]
pos = {}               # ref -> (x, y, rot)


def put(ref, x, y, rot=0, reserve=True, grow=0.0):
    box, pads = geo(ref, rot)      # before positioning: geo() moves the footprint to the origin
    m = fps[ref]
    m.SetOrientationDegrees(rot % 360)
    m.SetPosition(P(x, y))
    pos[ref] = (x, y, rot % 360)
    if reserve:
        occupied.append((x + box[0] - grow, y + box[1] - grow, x + box[2] + grow, y + box[3] + grow, ref))
    for num, dx, dy, net in pads:
        if net:
            placed_pads.setdefault(net, []).append((x + dx, y + dy))


def put_pad(ref, pad, x, y, rot=0, **kw):
    """Place so that the given pad lands on (x, y)."""
    _, pads = geo(ref, rot)
    dx, dy = next((a, b) for n, a, b, _ in pads if n == pad)
    put(ref, x - dx, y - dy, rot, **kw)


def pad_at(ref, num):
    for p in fps[ref].Pads():
        if p.GetNumber() == num:
            return bx(p.GetPosition())
    raise KeyError((ref, num))


def free(r, region, gap=0.15):
    a, b, c, d = r
    if region and (a < region[0] or b < region[1] or c > region[2] or d > region[3]):
        return False
    if a < EDGE or b < EDGE or c > W - EDGE or d > H - EDGE:
        return False
    for o in occupied:
        if a < o[2] + gap and c > o[0] - gap and b < o[3] + gap and d > o[1] - gap:
            return False
    return True


def cost(ref, rot, x, y, anchor=None):
    _, pads = geo(ref, rot)
    s = 0.0
    for num, dx, dy, net in pads:
        if not net or net == GNDN:
            continue
        pts = placed_pads.get(net)
        if not pts:
            continue
        d = min(math.hypot(x + dx - qx, y + dy - qy) for qx, qy in pts)
        s += d * (0.35 if net in POWER else 1.0)
    if anchor:
        ax, ay = anchor
        s += min(math.hypot(x + dx - ax, y + dy - ay) for _, dx, dy, _ in pads) * 1.5
    return s


auto_placed = []


def auto(ref, region, anchor=None, rots=(0, 90, 180, 270), step=0.25, gap=0.15):
    """Put ref inside region, as close as possible to what it connects to (or on its frozen spot)."""
    auto_placed.append(ref)
    if FROZEN:
        put(ref, *FROZEN[ref])
        return
    _, pads = geo(ref, 0)
    pts = [p for num, dx, dy, net in pads if net and net != GNDN for p in placed_pads.get(net, [])]
    if anchor:                      # a decoupling cap etc.: search outward from its pin
        tx, ty = anchor
    elif pts:
        tx = sum(p[0] for p in pts) / len(pts); ty = sum(p[1] for p in pts) / len(pts)
    else:
        tx, ty = (region[0] + region[2]) / 2, (region[1] + region[3]) / 2
    tx = min(max(tx, region[0]), region[2]); ty = min(max(ty, region[1]), region[3])
    best = None
    for ring in range(0, 400):
        rr = ring * step
        if ring == 0:
            cands = [(tx, ty)]
        else:
            n = max(8, int(2 * math.pi * rr / step))
            cands = [(tx + rr * math.cos(2 * math.pi * k / n), ty + rr * math.sin(2 * math.pi * k / n)) for k in range(n)]
        for cx, cy in cands:
            cx = round(cx / step) * step; cy = round(cy / step) * step
            for rot in rots:
                box, _ = geo(ref, rot)
                r = (cx + box[0], cy + box[1], cx + box[2], cy + box[3])
                if not free(r, region, gap):
                    continue
                c = cost(ref, rot, cx, cy, anchor) + 0.4 * rr
                if best is None or c < best[0]:
                    best = (c, cx, cy, rot)
        if best and rr > 2.5:
            break
    if not best:
        raise SystemExit(f"no room for {ref} in {region}")
    _, cx, cy, rot = best
    put(ref, cx, cy, rot)


# ------------------------------------------------------------------ fixed parts
HOLE_AT = {"H1": (3.5, 3.5), "H2": (W - 3.5, 3.5), "H3": (3.5, H - 3.5), "H4": (W - 3.5, H - 3.5)}
for ref, (hx, hy) in HOLE_AT.items():
    put(ref, hx, hy)
    fps[ref].Reference().SetVisible(False)

# amp side, along the bottom edge: J1 pin n -> J4 test row -> J3 patch panel, left to right in J1 order
J3_X0, J3_Y = 28.4, 81.0         # J3 pin 1; odd pins (J1 lines) on this row, even pins 2.54 mm above
PITCH = 2.54
put_pad("J1", "1", 35.0, 96.0, 90)        # odd row at y 96, even row at y 94, pin 1 on the left
put_pad("J4", "1", J3_X0, 87.0, 90)
put_pad("J3", "1", J3_X0, J3_Y, 90)
put_pad("J5", "1", 77.0, 93.5, 90)
put_pad("JP2", "1", 23.0, 95.5, 90)
# test points in a labelled grid at the bottom left (TP1 and TP2, rev B's amp-rail pads, are gone)
TP_AT = {"TP3": (14.8, 80.0), "TP8": (19.3, 80.0),
         "TP4": (5.8, 85.5), "TP5": (10.3, 85.5), "TP6": (14.8, 85.5), "TP7": (19.3, 85.5)}
for ref, (tx_, ty_) in TP_AT.items():
    put(ref, tx_, ty_)

# top: the DevKit socket. Pads 1-22 (the DevKit's J1) along the lower row from the antenna end on the
# left, pads 23-44 (its J3) along the upper row; its USB ports face right. It stands 8.5 mm up on its
# sockets, so only the two header strips are reserved: low SMD parts go underneath it.
DK_X, DK_Y1, DK_ROW = 9.0, 26.86, 22.86
DK_Y3 = DK_Y1 - DK_ROW
put_pad("U1", "1", DK_X, DK_Y1, 0, reserve=False)
DK_E0, DK_E1 = DK_X - (62.87 - 21 * 2.54) / 2, DK_X + 21 * 2.54 + (62.87 - 21 * 2.54) / 2   # limits for the parts under it
for yr in (DK_Y1, DK_Y3):
    occupied.append((DK_X - 1.8, yr - 1.8, DK_X + 21 * 2.54 + 1.8, yr + 1.8, "U1 header"))   # its courtyard
# The DevKit's own board runs from ~1.5 mm before pin 1 to ~8.5 mm past pin 22 (its USB ports), and the
# module's PCB antenna sticks out to ~7.5 mm before pin 1: no copper under it, right to the board edge.
ANT = (0.0, DK_Y3 + 1.0, DK_X + 2.8, DK_Y1 - 1.0)
occupied.append(ANT + ("antenna keep-out",))
UNDER = (DK_X + 3.4, DK_Y3 + 1.2, DK_E1 - 0.6, DK_Y1 - 1.2)   # free space under the DevKit
put_pad("JP1", "1", 11.0, 31.6, 90)       # pins 1 (AMP) 2 (to fuse) 3 (USB) left to right
put_pad("J9", "1", 2.6, 30.4, 0)          # mic header down the left edge, below the DevKit's antenna end
put_pad("J8", "1", 5.6, 48.0, 270)        # speaker-sense screw terminal, wire entry on the left edge
put_pad("J7", "1", 84.0, 80.0, 90)        # expansion 2x4, right of the patch panel
put_pad("J11", "1", 30.0, 31.4, 90)       # logic-analyser header (not fitted), under the DevKit's I2S pins
# front panel on the right edge: PicoBlade with its opening on the edge, the 2.54 mm copy beside it
put("J2", 96.4, 21.5, 90)
put_pad("J10", "1", 90.0, 9.5, 0)
# ICs
put("U5", 54.5, 16.6, 270)     # DAC under the DevKit, I2S pins (bottom row) facing its I2S header pins
put("U6", 24.75, 50.0, 0)      # speaker-sense ADC next to J8
put("U7", 73.0, 8.6, 0)        # expander, right of the DevKit's USB end
put("U8", 73.0, 23.0, 0)       # 5 V buffer
# cable-check LEDs in a labelled row under J5: R1, then white OK, then red REV
put("R1", 76.8, 97.6, 0)
put("D1", 80.8, 97.6, 0)
put("D2", 86.0, 97.6, 0)

# ------------------------------------------------------------------ input channels: a row of cells
cells = []
for row, (pin, func) in enumerate(D.PATCH):
    if not func.startswith("IN"):
        continue
    inn, ins = func, func + "_S"
    r_ser = [r for r in net_refs(inn) if r in net_refs(ins) and r.startswith("R")][0]
    r_pu = [r for r in net_refs(inn) if r.startswith("R") and r != r_ser][0]
    c_f = [r for r in net_refs(ins) if r.startswith("C")][0]
    d_cl = [r for r in net_refs(ins) if r.startswith("D")][0]
    r_pd = [r for r in net_refs(ins) if r.startswith("R") and r != r_ser]
    cells.append((func, r_ser, r_pu, c_f, d_cl, r_pd[0] if r_pd else None))
CELL_X0, CELL_DX, CELL_Y = 7.9, 7.5, 59.5
for i, (func, r_ser, r_pu, c_f, d_cl, r_pd) in enumerate(cells):
    cx, cy = CELL_X0 + i * CELL_DX, CELL_Y
    put(d_cl, cx, cy + 3.2, 270)          # BAT54S: common pin (IN_S) down, clamp pins up
    put(r_ser, cx, cy + 7.5, 90)          # 20k: amp side (pad 1) down
    put(c_f, cx - 2.3, cy + 7.0, 90)      # 1 nF: IN_S down, GND up
    put(r_pu, cx + 1.9, cy + 10.4, 180)   # pull-up pad (fitted on IN8 and IN12 only)
    if r_pd:
        put(r_pd, cx + 2.3, cy + 7.0, 270)

# ------------------------------------------------------------------ driver channels: LEDs in a labelled row,
# each channel's parts in a column above its LED
def facing(ref, x_, y_, net, target, rots=(90, 270)):
    """Put ref at (x_, y_) in whichever rotation brings its pad on net closest to target."""
    def d(rot):
        _, pads = geo(ref, rot)
        return min(math.hypot(x_ + dx - target[0], y_ + dy - target[1]) for _, dx, dy, n in pads if n == net)
    put(ref, x_, y_, min(rots, key=d))


def other_net(r, net):
    return [pin_net[(r, p)] for p in ("1", "2") if pin_net.get((r, p)) != net][0]


def led_pair(ctl):
    r = [r for r in net_refs(ctl) if r.startswith("R") and any(
        pin_net.get((r, p), "").startswith("Net-(D") for p in ("1", "2"))][0]
    led_net = other_net(r, ctl)
    return r, led_net, [q for q in net_refs(led_net) if q.startswith("D")][0]


LEDS = [(f"PL{i}", f"PL{i}_CTL") for i in range(1, 5)] + [(f"DH{i}", f"DH{i}_CTL") for i in range(1, 5)]
LED_X0, LED_DX, LED_Y = 56.5, 4.6, 51.0
COL_Y0 = 32.2                       # top of the channel columns
columns = []
for i, (name, ctl) in enumerate(LEDS):
    r, led_net, d = led_pair(ctl)
    cx = LED_X0 + i * LED_DX
    put(d, cx, LED_Y, 90)                                  # anode (pad 2) up, toward its resistor
    facing(r, cx, LED_Y - 3.2, led_net, pad_at(d, "2"))     # the resistor's LED end down
    col = (cx - LED_DX / 2 + 0.08, COL_Y0, cx + LED_DX / 2 - 0.08, LED_Y - 4.75)
    if name.startswith("PL"):
        # PLn_CTL -> 100R -> 2N7002 gate (100k down), drain -> 220R -> PLn (10k pull-up pad)
        r_gate = [q for q in net_refs(ctl) if q.startswith("R") and q != r][0]
        gate = other_net(r_gate, ctl)
        fet = [q for q in net_refs(gate) if q.startswith("Q")][0]
        r_pd = [q for q in net_refs(gate) if q.startswith("R") and q != r_gate][0]
        drain = pin_net[(fet, "3")]
        r_drain = [q for q in net_refs(drain) if q.startswith("R")][0]
        out = other_net(r_drain, drain)
        r_pu = [q for q in net_refs(out) if q.startswith("R") and q != r_drain][0]
        columns.append((col, [r_gate, fet, r_pd, r_drain, r_pu], pad_at(r, [p for p in ("1", "2") if pin_net[(r, p)] == ctl][0])))
    else:
        # DHn_CTL -> U8 input (its 100k pull-down sits by U8); U8 output -> 1k -> DHn
        out_b = [n for n in pin_net.values() if n == f"{name}_B"][0]
        r_ser = [q for q in net_refs(out_b) if q.startswith("R")][0]
        columns.append((col, [r_ser], None))

# status LEDs for the rails, in a row under JP1
STAT = [("D3", "R2"), ("D4", "R3"), ("D5", "R4")]
STAT_X0, STAT_Y = 9.6, 40.2
for i, (d, r) in enumerate(STAT):
    cx = STAT_X0 + i * 3.6
    put(d, cx, STAT_Y, 90)
    led_net = [pin_net[(r, p)] for p in ("1", "2") if pin_net[(r, p)] in {pin_net.get((d, "1")), pin_net.get((d, "2"))}][0]
    facing(r, cx, STAT_Y - 3.2, led_net, pad_at(d, [p for p in ("1", "2") if pin_net.get((d, p)) == led_net][0]))

for col, refs, anchor in columns:
    for k, ref in enumerate(refs):
        auto(ref, col, anchor if k == 0 else None)

# ------------------------------------------------------------------ silkscreen
def silk(text, x_, y_, size=0.8, rot=0, just="center", layer=pcbnew.F_SilkS, bold=False):
    """size = letter width; letters are at least 1.0 mm high, JLC's minimum for legible text."""
    t = pcbnew.PCB_TEXT(board); t.SetText(text); t.SetLayer(layer)
    t.SetTextSize(V(MM(size), MM(max(size, 1.0))))
    t.SetTextThickness(MM(max(0.2, size * 0.2) if bold else max(0.15, size * 0.15)))   # JLC: 0.15 mm stroke min
    t.SetPosition(P(x_, y_)); t.SetTextAngleDegrees(rot)
    t.SetHorizJustify({"left": pcbnew.GR_TEXT_H_ALIGN_LEFT, "right": pcbnew.GR_TEXT_H_ALIGN_RIGHT,
                       "center": pcbnew.GR_TEXT_H_ALIGN_CENTER}[just])
    board.Add(t)
    bb = t.GetBoundingBox()      # parts placed after this keep off the label
    occupied.append((pcbnew.ToMM(bb.GetX()) - OX, pcbnew.ToMM(bb.GetY()) - OY,
                     pcbnew.ToMM(bb.GetRight()) - OX, pcbnew.ToMM(bb.GetBottom()) - OY, "label " + text))


FUNC_SHORT = {"DAC_R": "DAC R", "DAC_L": "DAC L"}
for row, (pin, func) in enumerate(D.PATCH):
    xr = J3_X0 + row * PITCH
    silk(FUNC_SHORT.get(func, func), xr, J3_Y - PITCH - 1.6, 1.0, rot=90, just="left")   # function, above
    silk(str(pin), xr, J3_Y + 2.9, 1.0)                                                  # J1 pin, below
silk("J1 PIN", J3_X0 - 2.2, J3_Y + 2.9, 1.0, just="right")
silk("PATCH PANEL", 14.0, 74.8, 1.0, bold=True)
silk("J1 LINE (LOWER ROW)", 14.0, 76.3, 0.8)
silk("TO FUNCTION (UPPER)", 14.0, 77.95, 0.8)
for k, name in ((19, "G"), (20, "G")):
    silk(name, J3_X0 + (k - 1) * PITCH, 87.0 + 2.1, 1.0)
silk("TEST", J3_X0 - 2.2, 87.0, 1.0, just="right")
for i, (func, *_rest) in enumerate(cells):
    silk(func, CELL_X0 + i * CELL_DX, CELL_Y + 0.1, 1.0)
for i, (name, _) in enumerate(LEDS):
    silk(name, LED_X0 + i * LED_DX, LED_Y + 2.5, 1.0)
for i, txt in enumerate(["AMP", "5V", "3V3"]):
    silk(txt, STAT_X0 + i * 3.6, STAT_Y + 2.35, 0.8)
TP_TXT = {"TP3": "AMP5V", "TP8": "FP10", "TP4": "+5V", "TP5": "3V3", "TP6": "GND", "TP7": "GND"}
for ref, (tx_, ty_) in TP_AT.items():
    silk(TP_TXT[ref], tx_, ty_ + 2.1, 0.8)
    fps[ref].Reference().SetVisible(False)
for pin_, txt in (("1", "AMP"), ("2", "5V"), ("3", "USB")):     # 1-2 = 5 V from the amp, 2-3 = from USB
    xj, yj = pad_at("JP1", pin_)
    silk(txt, xj, yj + 2.25, 0.8)
xg, yg = pad_at("JP2", "1")
silk("AMP GND LINK", xg + 1.27, yg - 2.1, 0.8)
for i, txt in enumerate(["PL3", "PL4", "DH3", "DH4", "G", "G"]):
    xj, yj = pad_at("J5", str(i + 1))
    silk(txt, xj, yj - 2.0, 0.8)
J7_TXT = ["G", "5V", "3V3", "G", "SDA", "SCL", "P16", "P17"]   # 3 chars fit the pitch
for i, txt in enumerate(J7_TXT):
    xj, yj = pad_at("J7", str(i + 1))
    silk(txt, xj, yj + (2.2 if i % 2 == 0 else -2.2), 0.8)
for i, txt in enumerate(["3V3", "GND", "SCK", "WS", "SD", "GND"]):
    xj, yj = pad_at("J9", str(i + 1))
    silk(txt, xj + 1.7, yj, 0.8, just="left")
silk("MIC", 2.6, 28.4, 0.8)
for i, txt in enumerate(["MUTE", "GRN", "ORG", "WHT", "RED", "GND", "GND", "VOL+", "VOL-", "NC"]):
    xj, yj = pad_at("J10", str(i + 1))
    silk(txt, xj - 1.7, yj, 0.8, just="right")
for i, txt in enumerate(["L+", "R+"]):
    xj, yj = pad_at("J8", str(i + 1))
    silk(txt, xj + 5.7, yj, 0.8, just="left")      # just outside the terminal body
silk("SPK SENSE", 5.6, 56.8, 0.8)
silk("NO GND!", 5.6, 58.0, 0.8)
for i, txt in enumerate(["MCLK", "BCK", "LRCK", "DOUT", "DIN", "SDA", "SCL", "GND"]):
    xj, yj = pad_at("J11", str(i + 1))
    silk(txt, xj, yj + 1.5, 0.8, rot=90, just="right")      # reads upward, ends under its pin
for pin_, dx in (("1", -2.5), ("2", -2.5), ("31", 2.8), ("32", 2.8)):      # outside the plug's outline
    xj, yj = pad_at("J1", pin_)
    silk(pin_, xj + dx, yj, 0.8)
silk("AMP CABLE (32-WAY 2.0 MM)", 50.0, 90.6, 0.8)
silk("KEY", 52.4, 98.6, 0.8, just="left")            # beside the outline's tab: the plug's key goes there
silk("FRONT", 95.9, 7.7, 0.8); silk("PANEL", 95.9, 9.0, 0.8)
silk("RED WIRE", 95.4, 32.1, 0.8)                        # J2's pad 1 end: the cable's red wire goes here
silk("SPARE DRIVERS", pad_at("J5", "1")[0] + 2.5 * PITCH, pad_at("J5", "1")[1] - 3.5, 0.8)
silk("EXPANSION", pad_at("J7", "1")[0] + 1.5 * PITCH, pad_at("J7", "2")[1] - 3.8, 0.8)
silk("LOGIC", pad_at("J11", "8")[0] + 1.8, pad_at("J11", "8")[1], 0.8, just="left")
d1x, d1y = pos["D1"][:2]; d2x, d2y = pos["D2"][:2]
silk("OK", d1x + 1.45, d1y, 0.8, just="left"); silk("REV", d2x + 1.45, d2y, 0.8, just="left")
silk("CABLE", 75.3, 97.6, 0.8, just="right")
# the DevKit: where its own board ends, which way round it goes, and the antenna keep-out. The right end
# is only drawn between U7 and U8, the left one between the two sockets.
for xe, ya_, yb_ in ((DK_X - 1.65, 5.7, 25.2), (DK_X + 61.4, 13.2, 19.3)):
    seg((xe, ya_), (xe, yb_), pcbnew.F_SilkS, 0.15)
silk("USB", DK_E1 - 2.4, (DK_Y1 + DK_Y3) / 2 - 3.2, 1.0, rot=90, bold=True)
silk("PORTS", DK_E1 - 2.4, (DK_Y1 + DK_Y3) / 2 + 3.4, 1.0, rot=90, bold=True)
silk("ANTENNA", 4.3, (DK_Y1 + DK_Y3) / 2, 0.8, rot=90)
silk("ESP32-S3-DEVKITC-1", 24.0, DK_Y3 + 3.2, 1.0, bold=True)
silk("USB PORTS TO THE RIGHT", 24.0, DK_Y3 + 4.7, 0.8)
silk("5V", DK_X + 20 * 2.54, DK_Y1 + 2.25, 0.8)
silk("G", DK_X + 21 * 2.54, DK_Y1 + 2.25, 0.8)
silk("3V3", DK_X + 1.27 + 1.63, DK_Y1 + 2.25, 0.8)       # beside the socket's pin-1 mark
silk("CONNECT-AMP-REVIVE", 14.0, 72.0, 1.0, bold=True)
silk(f"DEBUG BOARD REV {D.REV}  {D.DATE[:7]}", 14.0, 73.3, 0.8)

# keep parts off the DevKit's pin-1 mark (silk, below its pin 1) and off the spot left of JP1 where
# its reference goes
occupied.append((DK_X - 1.6, DK_Y1 + 1.7, DK_X - 0.9, DK_Y1 + 3.1, "U1 pin-1 mark"))
occupied.append((7.7, 30.1, 9.2, 33.1, "JP1 reference"))

# the speaker-sense ADC's 5 V supply, fixed: F1 -> straight down on the bottom layer -> ferrite bead
# FB1 -> its two caps -> U6 VCC (pin 3). Left to the router, +5V could never get back into the bead
# once the ADC's neighbours had filled the area. The two vias and stubs are reserved here and drawn
# with the other pre-routes.
put("F1", 19.25, 32.5, -90)
put("FB1", 19.25, 47.1, -90)
put("C23", 19.4, 49.35, 180)
put("C22", 19.0, 51.6, 180)
occupied.append((18.6, 34.4, 19.9, 35.6, "+5V via below F1"))
occupied.append((18.6, 44.6, 19.9, 46.6, "+5V via above FB1"))


# ------------------------------------------------------------------ everything else, block by block
BLOCKS = [
    # (refs, region (x0, y0, x1, y1), optional anchor pad: search outward from that pin)
    # under the DevKit: the 33R series resistors right at its I2S and mic pins, the 3.3 V regulator
    # on the left, the DAC (supply caps at their pins first, then the charge pump and LDO caps, the
    # output filter, U9) by the I2S pins
    (["R5", "R6", "R7", "R8"], (44, UNDER[1], UNDER[2], UNDER[3]), None),
    (["R9", "R10", "R30"], (22, UNDER[1], 40, UNDER[3]), None),
    (["U3"], (UNDER[0], UNDER[1], 30, UNDER[3]), None),
    (["C3"], (UNDER[0], UNDER[1], 30, UNDER[3]), ("U3", "1")), (["C4", "C5"], (UNDER[0], UNDER[1], 30, UNDER[3]), ("U3", "5")),
    (["C10"], UNDER, ("U5", "20")), (["C9"], UNDER, ("U5", "1")),
    (["C11", "C12"], UNDER, ("U5", "8")),
    (["C15"], UNDER, ("U5", "2")), (["C17"], UNDER, ("U5", "5")), (["C16"], UNDER, ("U5", "18")),
    (["U9"], UNDER, ("U5", "8")),
    (["C14"], UNDER, ("U9", "5")), (["C13"], UNDER, ("U9", "1")),
    (["R17", "R20", "C18", "C19", "R18", "R21", "R19", "R22", "R16"], (34, UNDER[1], UNDER[2], UNDER[3]), None),
    (["D6"], (50, UNDER[1], UNDER[2], UNDER[3]), ("U1", "21")),        # Schottky by the DevKit's 5V pin
    (["R67", "R68", "R69", "R70"], (UNDER[0], UNDER[1], 44, UNDER[3]), None),   # panel-LED pull-downs
    (["C1", "C2"], (17.5, 28.6, 30, 35), ("JP1", "2")),
    # speaker-sense ADC: supply and VREF caps at their pins, then the front end toward J8
    (["C27", "C30", "R26", "R29"], (9, 41.8, 22, 58.8), None),     # the 100 V caps and 1206 100k by J8
    (["C24"], (14, 41.8, 32, 58.8), ("U6", "4")),
    (["C31"], (3.4, 28.6, 10.2, 40.0), ("J9", "1")),               # the mic header's own decoupling cap
    (["C21", "C20"], (14, 41.8, 32, 58.8), ("U6", "1")),
    (["R24", "R25", "R27", "R28", "C26", "C29", "D7", "D8", "C25", "C28"], (9, 41.8, 40, 58.8), None),
    (["R23"], (14, 41.8, 40, 58.8), None),
    # expander and 5 V buffer, right of the DevKit (under its USB cable: SMD only)
    (["C32", "C33"], (DK_E1 + 0.4, 0.7, 84.6, 31.8), ("U7", "24")),
    (["C34"], (DK_E1 + 0.4, 0.7, 84.6, 31.8), ("U8", "20")),
    (["C6", "R11", "R12"], (DK_E1 + 0.4, 0.7, 84.6, 31.8), ("U7", "3")),
    (["R31", "R32", "R33", "R34"], (DK_E1 + 0.4, 0.7, 84.6, 31.8), None),
    (["R63", "R64", "R65", "R66"], (DK_E1 + 0.4, 0.7, 84.6, 31.8), None),
    (["R59", "R60", "R61", "R62"], (DK_E1 + 0.4, 0.7, 84.6, 31.8), None),
    (["R101", "R102", "R103", "R104", "R105", "R106"], (DK_E1 + 0.4, 0.7, 84.6, 31.8), None),
]
for refs, region, anchor in BLOCKS:
    for ref in refs:
        a = pad_at(*anchor) if anchor else None
        auto(ref, region, a)

left = [r for r in fps if r not in pos]
if left:
    raise SystemExit("not placed: " + " ".join(left))


# ------------------------------------------------------------------ copper helpers
def trk(pts, net, layer=pcbnew.F_Cu, w=0.25):
    for a_, b_ in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(board); t.SetStart(P(*a_)); t.SetEnd(P(*b_)); t.SetWidth(MM(w))
        t.SetLayer(layer); t.SetNet(netinfo[net]); board.Add(t)


def via(pt, net, d=0.6, drill=0.3):
    v = pcbnew.PCB_VIA(board); v.SetPosition(P(*pt)); v.SetWidth(MM(d)); v.SetDrill(MM(drill))
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetNet(netinfo[net]); board.Add(v)


# ------------------------------------------------------------------ pre-routes
# AP2112K: EN (pad 3) is tied to VIN (pad 1) with GND (pad 2) between them, so the strap runs under
# the body, midway between the two pad rows (0.3 mm track, 0.33 mm from the pads on either side).
def en_strap(ref):
    cx, cy = bx(fps[ref].GetPosition())
    p1, p3 = pad_at(ref, "1"), pad_at(ref, "3")
    net = fps[ref].FindPadByNumber("1").GetNetname()
    assert fps[ref].FindPadByNumber("3").GetNetname() == net, ref
    ux, uy = p3[0] - p1[0], p3[1] - p1[1]
    n = math.hypot(ux, uy); ux, uy = ux / n, uy / n

    def mid(p):
        t = (p[0] - cx) * ux + (p[1] - cy) * uy
        return (cx + t * ux, cy + t * uy)
    trk([p3, mid(p3), mid(p1), p1], net, w=0.3)


for r in ("U3", "U9"):
    en_strap(r)
# the amp's ground (J1-15 and 16) to JP2: one wide track along the bottom edge under J1, since it is the
# reference for the audio
xj, yj = pad_at("J1", "15")
x2, y2 = pad_at("J1", "16")
xg, yg = pad_at("JP2", "1")
trk([(xg, yg), (xg, H - 3.8), (xg + 1.4, H - 2.4), (xj, H - 2.4), (xj, yj)], "AMP_AGND", w=1.2)
trk([(xj, yj), (x2, y2)], "AMP_AGND", layer=pcbnew.B_Cu, w=1.0)     # POL_A runs between the rows on top
# front panel: J10's pins run down the board in the same order as the wires of J2's cable, so each link is a
# short run on the top layer: out of J10, up or down in its own lane, into J2's pad. The lanes are
# nested, the longest nearest to J2; the red LED's row is close enough for a plain diagonal.
def panel_link(wire, lane):
    (xa, ya), (xb, yb) = pad_at("J10", str(wire)), pad_at("J2", str(11 - wire))
    net = D.PANEL[wire]
    assert fps["J2"].FindPadByNumber(str(11 - wire)).GetNetname() == net, wire
    s = 1 if yb > ya else -1
    if lane is None:
        pts = [(xa, ya), (xa + abs(yb - ya), yb), (xb, yb)]
    else:
        c = 0.3                                                # corners cut at 45 degrees
        pts = [(xa, ya), (lane - c, ya), (lane, ya + s * c), (lane, yb - s * c), (lane + c, yb), (xb, yb)]
    trk(pts, net)


for wire, lane in ((1, 92.75), (2, 92.25), (3, 91.75), (4, 91.25), (5, None), (8, 91.25), (9, 91.75), (10, 92.25)):
    panel_link(wire, lane)
# +5V from F1 down to FB1 (bottom layer between the two vias), then +5VA: bead -> C23 -> U6 VCC, and
# C23 -> C22 (the bulk cap)
f1x, f1y = pad_at("F1", "2")
b1x, b1y = pad_at("FB1", "1")
va, vb = (f1x, 35.0), (b1x, 45.3)
trk([(f1x, f1y), va], "+5V", w=0.4)
via(va, "+5V", d=0.8, drill=0.4)
trk([va, vb], "+5V", layer=pcbnew.B_Cu, w=0.4)
via(vb, "+5V", d=0.8, drill=0.4)
trk([vb, (b1x, b1y)], "+5V", w=0.4)
c23 = pad_at("C23", "1")
trk([pad_at("FB1", "2"), c23], "+5VA", w=0.4)
trk([c23, pad_at("U6", "3")], "+5VA", w=0.3)
trk([c23, pad_at("C22", "1")], "+5VA", w=0.4)


# ------------------------------------------------------------------ GND fan-out vias
# Every SMD GND pad gets a short stub to a via into the bottom pour, so the router only has to tie
# vias together and the pours do the rest.
def fanout():
    obst = []
    for m in board.GetFootprints():
        for pad in m.Pads():
            bb = pad.GetBoundingBox()
            obst.append(((pcbnew.ToMM(bb.GetX()) - OX, pcbnew.ToMM(bb.GetY()) - OY,
                          pcbnew.ToMM(bb.GetRight()) - OX, pcbnew.ToMM(bb.GetBottom()) - OY),
                         (m.GetReference(), pad.GetNumber(), pad.GetPosition().x, pad.GetPosition().y)))
    for t in board.GetTracks():
        a0, b0 = t.GetStart(), t.GetEnd()
        w = pcbnew.ToMM(t.GetWidth()) / 2 if t.GetClass() == "PCB_TRACK" else 0.3
        xa, ya = bx(a0); xb, yb = bx(b0)
        for k in range(0, 11):
            x_ = xa + (xb - xa) * k / 10; y_ = ya + (yb - ya) * k / 10
            obst.append(((x_ - w, y_ - w, x_ + w, y_ + w), ("trk", k, x_, y_)))
    vias = [bx(t.GetPosition()) for t in board.GetTracks() if t.GetClass() == "PCB_VIA"]
    VR = 0.3 + 0.25
    n = 0
    for m in sorted(board.GetFootprints(), key=lambda m: m.GetReference()):
        for pad in m.Pads():
            if pad.GetNetname() != GNDN or pad.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH):
                continue
            px, py = bx(pad.GetPosition())
            bb = pad.GetBoundingBox()
            hw = pcbnew.ToMM(bb.GetWidth()) / 2; hh = pcbnew.ToMM(bb.GetHeight()) / 2
            done = False
            me = (m.GetReference(), pad.GetNumber(), pad.GetPosition().x, pad.GetPosition().y)
            for d in (0.95, 1.3, 1.8, 2.4, 3.0):
                for ang in range(0, 360, 15):
                    a = math.radians(ang)
                    vx = px + math.cos(a) * (hw + d * 0.5 + 0.3) if abs(math.cos(a)) > 0.01 else px
                    vy = py + math.sin(a) * (hh + d * 0.5 + 0.3) if abs(math.sin(a)) > 0.01 else py
                    samples = [(vx, vy, VR)] + [(px + (vx - px) * k / 6, py + (vy - py) * k / 6, 0.2 + 0.22)
                                                for k in range(1, 6)]
                    ok = EDGE + 0.4 < vx < W - EDGE - 0.4 and EDGE + 0.4 < vy < H - EDGE - 0.4
                    if ok:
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
                    if not ok:
                        continue
                    via((vx, vy), GNDN)
                    trk([(px, py), (vx, vy)], GNDN, w=0.35)
                    vias.append((vx, vy)); n += 1; done = True
                    obst.append(((vx - 0.3, vy - 0.3, vx + 0.3, vy + 0.3), ("via", n, vx, vy)))
                    break
                if done:
                    break
            if not done:
                print("no GND via for", m.GetReference(), pad.GetNumber())
    print("GND fan-out vias:", n)


fanout()


# ------------------------------------------------------------------ edge keep-outs (the router ignores edge clearance)
def keepout(x0, y0, x1, y1, pour=False):
    z = pcbnew.ZONE(board); z.SetIsRuleArea(True); z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True)
    z.SetDoNotAllowCopperPour(pour); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.B_Cu)
    z.SetLayerSet(ls)
    ol = z.Outline(); ol.NewOutline()
    for px, py in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        ol.Append(MM(px + OX), MM(py + OY))
    board.Add(z)


K = 0.5
for (xa, ya), (xb, yb) in [(OUTLINE[i], OUTLINE[(i + 1) % 4]) for i in range(4)]:
    keepout(min(xa, xb) - K, min(ya, yb) - K, max(xa, xb) + K, max(ya, yb) + K)
# no copper at all (tracks, vias or pour) under the DevKit's PCB antenna (a -1U DevKit has a u.FL
# socket instead and doesn't care)
keepout(*ANT[:4], pour=True)

# ------------------------------------------------------------------ rules, net classes, pours
ds.m_MinClearance = MM(0.2)
ds.m_CopperEdgeClearance = MM(0.3)
ds.m_TrackMinWidth = MM(0.15)
ds.m_ViasMinSize = MM(0.6)
ds.m_MinThroughDrill = MM(0.3)
ds.m_HoleClearance = MM(0.25)
nset = ds.m_NetSettings
default = nset.m_DefaultNetClass
default.SetTrackWidth(MM(0.25)); default.SetClearance(MM(0.2)); default.SetViaDiameter(MM(0.6)); default.SetViaDrill(MM(0.3))
for cname, (tw, cl, nets_) in D.NET_CLASSES.items():
    nc = pcbnew.NETCLASS(cname); nc.SetTrackWidth(MM(tw)); nc.SetClearance(MM(cl))
    nc.SetViaDiameter(MM(0.8)); nc.SetViaDrill(MM(0.4))
    nset.m_NetClasses[cname] = nc
    for n_ in nets_:
        netinfo[n_].SetNetClass(nc)


def pour(layer, net):
    z = pcbnew.ZONE(board); z.SetLayer(layer); z.SetNet(netinfo[net])
    z.SetMinThickness(MM(0.25)); z.SetLocalClearance(MM(0.3)); z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefGap(MM(0.3)); z.SetThermalReliefSpokeWidth(MM(0.4))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    ol = z.Outline(); ol.NewOutline()
    for (px, py) in OUTLINE:
        ol.Append(MM(px + OX), MM(py + OY))
    board.Add(z)


pour(pcbnew.B_Cu, GNDN)
pour(pcbnew.F_Cu, GNDN)


# ------------------------------------------------------------------ reference designators
# Letters 1.0 mm high and 0.8 mm wide with a 0.15 mm stroke (JLC's legible minimum), each moved to the first
# spot around its part that clears every pad, every outline and every other label. A reference with no free
# spot moves to the fab layer (it stays on the assembly drawing). Fully deterministic.
def bbmm(bb, grow=0.0):
    return (pcbnew.ToMM(bb.GetX()) - OX - grow, pcbnew.ToMM(bb.GetY()) - OY - grow,
            pcbnew.ToMM(bb.GetRight()) - OX + grow, pcbnew.ToMM(bb.GetBottom()) - OY + grow)


def ink(t):
    """Box around a text's strokes (KiCad's own bounding box is 0.2-0.3 mm bigger on every side)."""
    return bbmm(t.GetEffectiveShape().BBox())


def hits(r, obst):
    a, b_, c, d = r
    return any(a < o[2] and c > o[0] and b_ < o[3] and d > o[1] for o in obst)


def seg_boxes(xa, ya, xb, yb, hw):
    n = max(1, int(math.hypot(xb - xa, yb - ya) / 0.3))
    return [(xa + (xb - xa) * k / n - hw, ya + (yb - ya) * k / n - hw,
             xa + (xb - xa) * k / n + hw, ya + (yb - ya) * k / n + hw) for k in range(n + 1)]


SILK_GAP = 0.12
silk_obst = []
for m in board.GetFootprints():
    for pad in m.Pads():
        silk_obst.append(bbmm(pad.GetBoundingBox(), 0.15))
    for g in m.GraphicalItems():
        if g.GetLayer() != pcbnew.F_SilkS or g.Type() != pcbnew.PCB_FP_SHAPE_T:
            continue
        hw = pcbnew.ToMM(g.GetWidth()) / 2 + SILK_GAP
        if g.GetShape() == pcbnew.SHAPE_T_SEGMENT:
            (xa, ya), (xb, yb) = bx(g.GetStart()), bx(g.GetEnd())
            silk_obst += seg_boxes(xa, ya, xb, yb, hw)
        elif g.GetShape() == pcbnew.SHAPE_T_RECT:
            (xa, ya), (xb, yb) = bx(g.GetStart()), bx(g.GetEnd())
            for p0, p1 in (((xa, ya), (xb, ya)), ((xb, ya), (xb, yb)), ((xb, yb), (xa, yb)), ((xa, yb), (xa, ya))):
                silk_obst += seg_boxes(*p0, *p1, hw)
        else:
            silk_obst.append(bbmm(g.GetBoundingBox(), SILK_GAP))
for d in board.GetDrawings():
    if d.GetLayer() == pcbnew.F_SilkS:
        r = ink(d) if d.GetClass() == "PCB_TEXT" else bbmm(d.GetBoundingBox())
        silk_obst.append((r[0] - SILK_GAP, r[1] - SILK_GAP, r[2] + SILK_GAP, r[3] + SILK_GAP))
# keep two references on the left of their part: above JP1 is the DevKit's "3V3", below J5 the cable-check LEDs
xj, yj = pad_at("JP1", "1")
silk_obst.append((xj - 1.0, yj - 3.4, xj + 7.0, yj - 1.4))
xj, yj = pad_at("J5", "1")
silk_obst.append((xj + 4.3, yj + 1.9, xj + 7.9, yj + 2.6))
# part bodies (fab outline) too: a reference printed under a part can't be read once it is fitted
for m in board.GetFootprints():
    if m.GetReference() == "U1":
        continue        # the DevKit unplugs: references under it are read with it out
    fab = [bbmm(g.GetBoundingBox()) for g in m.GraphicalItems() if g.GetLayer() == pcbnew.F_Fab and g.Type() == pcbnew.PCB_FP_SHAPE_T]
    if fab:
        silk_obst.append((min(r[0] for r in fab), min(r[1] for r in fab), max(r[2] for r in fab), max(r[3] for r in fab)))


def body_of(m):
    """Pads plus the courtyard, in board mm."""
    xs, ys = [], []
    for pad in m.Pads():
        r = bbmm(pad.GetBoundingBox()); xs += [r[0], r[2]]; ys += [r[1], r[3]]
    for g in m.GraphicalItems():
        if g.GetLayer() == pcbnew.F_CrtYd:
            r = bbmm(g.GetBoundingBox()); xs += [r[0], r[2]]; ys += [r[1], r[3]]
    return min(xs), min(ys), max(xs), max(ys)


def place_ref(m, size):
    t = m.Reference()
    t.SetTextSize(V(MM(size), MM(max(size, 1.0)))); t.SetTextThickness(MM(0.15)); t.SetKeepUpright(True)
    t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER); t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
    rot = m.GetOrientationDegrees()

    def at(x_, y_, ang):
        t.SetTextAngle(pcbnew.EDA_ANGLE(ang - rot, pcbnew.DEGREES_T)); t.SetPosition(P(x_, y_))
        return ink(t)

    r0 = at(0, 0, 0)
    tw, th = r0[2] - r0[0], r0[3] - r0[1]
    x0, y0, x1, y1 = body_of(m)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    cands = []
    wide = x1 - x0 >= y1 - y0
    big = m.GetReference().startswith(("U", "J"))
    for extra in (0.0, 0.4) + ((1.0, 1.6, 2.4, 3.2) if big else ()):    # small parts: label right beside it
        g_ = 0.15 + extra
        sides = [("t", cx, y0 - g_ - th / 2, 0), ("b", cx, y1 + g_ + th / 2, 0),
                 ("l", x0 - g_ - tw / 2, cy, 0), ("r", x1 + g_ + tw / 2, cy, 0),
                 ("l", x0 - g_ - th / 2, cy, 90), ("r", x1 + g_ + th / 2, cy, 90),
                 ("t", cx, y0 - g_ - tw / 2, 90), ("b", cx, y1 + g_ + tw / 2, 90)]
        for k in ((0, 1, 4, 5, 2, 3, 6, 7) if wide else (4, 5, 0, 1, 2, 3, 6, 7)):
            side, px, py, ang = sides[k]
            for sh in (0.0, -0.6, 0.6, -1.2, 1.2):
                cands.append((px + sh, py, ang) if side in "tb" else (px, py + sh, ang))
    for px, py, ang in cands:
        r = at(px, py, ang)
        if r[0] < 0.5 or r[1] < 0.5 or r[2] > W - 0.5 or r[3] > H - 0.5:
            continue
        if not hits(r, silk_obst):
            silk_obst.append((r[0] - SILK_GAP, r[1] - SILK_GAP, r[2] + SILK_GAP, r[3] + SILK_GAP))
            return True
    t.SetLayer(pcbnew.F_Fab)
    at(cx, cy, 0)
    return False


def ref_rank(m):
    r = m.GetReference()
    big = 0 if r.startswith(("U", "J", "SW")) else 1 if r.startswith(("Q", "F", "FB", "D", "JP")) else 2
    return (big, -len(m.Pads()), r)


moved = []
for m in sorted(board.GetFootprints(), key=ref_rank):
    if not m.Reference().IsVisible() or m.GetReference().startswith(("TP", "H")):
        continue
    if not place_ref(m, 1.0 if m.GetReference().startswith(("U", "J", "SW")) else 0.8):
        moved.append(m.GetReference())
print("references on silk:", len([m for m in board.GetFootprints() if m.Reference().GetLayer() == pcbnew.F_SilkS
                                  and m.Reference().IsVisible()]), "; on fab only:", " ".join(moved) or "none")

if not FROZEN:
    rows = ",\n".join(f'"{r}": [{pos[r][0]:g}, {pos[r][1]:g}, {pos[r][2]:g}]' for r in auto_placed)
    open(FROZEN_AT, "w").write("{\n" + rows + "\n}\n")
board.BuildConnectivity()
pcbnew.SaveBoard(OUT, board)
# custom DRC rule: a through-hole pin with one spoke on a layer (a track blocks the others) is
# still well tied to ground through both layers; KiCad's default asks for two per layer
with open(os.path.splitext(OUT)[0] + ".kicad_dru", "w") as f:
    f.write('(version 1)\n(rule "through-hole pins: one spoke per layer is enough"\n'
            '  (condition "A.Pad_Type == \'Through-hole\'")\n  (constraint min_resolved_spokes 1))\n')
print("placed", len(pos), "parts; saved", OUT)
