import os
"""Build the rev 1 PCB: outline, fixed parts, cluster placement, nets, GND plane. Then Specctra DSN for Freerouting."""
import sys, collections
sys.path.insert(0, '/tmp/hw/gen')
import pcbnew
from sexp import parse, find, find1
import design

MM = pcbnew.FromMM
OUT = sys.argv[1] if len(sys.argv) > 1 else '/tmp/hw/kicad/sonos-brain.kicad_pcb'
NET = '/tmp/hw/kicad/sonos-brain.net'

# ---------- geometry (mm, origin = hole 2 centre, x right, y toward the back edge) ----------
X_L, X_R = -4.9, 79.4          # board left/right edge (back width 84.92 minus margin)
Y_FRONT, Y_BACK, Y_TAB = -124.2, 3.9, 9.6
X_TAB = 22.2                   # J15007 tab right edge
SLOT = (X_R - 7.8, X_R - 1.95, Y_BACK - 5.9, Y_BACK - 2.0)  # middle-board tab cutout (x0, x1, y0, y1)
HOLES = {  # name: (x, y, slot_len_y)  hole 1 and 3 positions still to be confirmed by Chris
    'H1': (38.12, -120.09, 0.75), 'H2': (0.0, 0.0, 0.0), 'H3': (70.76, -10.24, 0.75)}  # from Chris's caliper distances 126 / 71.5 / 114.6
HOLE_D = 4.5
SOCKET = (20.1, -3.0, 90)      # J15503 replacement: centre, rotation
FPCONN = (8.3, 6.5, 0)          # J15007 replacement

board = pcbnew.BOARD()
board.SetCopperLayerCount(6)
ds = board.GetDesignSettings()
ds.m_TrackMinWidth = MM(0.15); ds.m_ViasMinSize = MM(0.6); ds.m_MinThroughDrill = MM(0.2)
ds.SetBoardThickness(MM(1.6))

OX, OY = 30.0, 140.0
def P(x, y): return pcbnew.VECTOR2I(MM(x + OX), MM(y + OY))

def outline():
    pts = [(X_L, Y_FRONT), (X_R, Y_FRONT), (X_R, Y_BACK), (X_TAB, Y_BACK), (X_TAB, Y_TAB), (X_L, Y_TAB)]
    for i in range(len(pts)):
        a, b = pts[i], pts[(i + 1) % len(pts)]
        s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(P(*a)); s.SetEnd(P(*b)); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(MM(0.1))
        board.Add(s)
    # H-shaped cutout of the old CPU board, so the middle board's tab passes through.
    # Chris (board face down): 2.2-7.55 mm from the side edge, 2.3-5.57 mm from the back edge; cut as a rectangle with ~0.3 mm slack.
    x0, x1, y0, y1 = SLOT
    sl = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    for i in range(4):
        s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(P(*sl[i])); s.SetEnd(P(*sl[(i + 1) % 4])); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(MM(0.1))
        board.Add(s)
    return pts
OUTLINE = outline()

# ---------- nets from KiCad's own netlist ----------
x = parse(open(NET).read())[0]
pin_net = {}
netinfo = {}
for n in find(find1(x, 'nets'), 'net'):
    name = find1(n, 'name')[1]
    if name.startswith('unconnected-'): continue
    ni = pcbnew.NETINFO_ITEM(board, name); board.Add(ni); netinfo[name] = ni
    for d in find(n, 'node'):
        pin_net[(find1(d, 'ref')[1], find1(d, 'pin')[1])] = name

fps = {}
def load(p):
    lib, name = p.fp.split(':')
    m = pcbnew.FootprintLoad('/usr/share/kicad/footprints/%s.pretty' % lib, name)
    m.SetReference(p.ref); m.SetValue(p.value)
    for pad in m.Pads():
        net = pin_net.get((p.ref, pad.GetNumber()))
        if net: pad.SetNet(netinfo[net])
    board.Add(m); fps[p.ref] = m
    return m

def place(m, x, y, rot=0):
    m.SetOrientationDegrees(rot)
    m.SetPosition(P(x, y))

def bbox(m):
    m.SetOrientationDegrees(0); m.SetPosition(pcbnew.VECTOR2I(0, 0))
    cy = m.GetCourtyard(pcbnew.F_CrtYd)
    if cy.OutlineCount():
        b = cy.BBox()
        return pcbnew.ToMM(b.GetX()), pcbnew.ToMM(b.GetY()), pcbnew.ToMM(b.GetX() + b.GetWidth()), pcbnew.ToMM(b.GetY() + b.GetHeight())
    b = m.GetBoundingBox(False, False)
    return pcbnew.ToMM(b.GetX()), pcbnew.ToMM(b.GetY()), pcbnew.ToMM(b.GetRight()), pcbnew.ToMM(b.GetBottom())

# ---------- mounting holes (custom: NPTH round / oval slot, no copper) ----------
def hole(ref, x, y, slot):
    m = pcbnew.FOOTPRINT(board); m.SetReference(ref); m.SetValue('M3 slotted')
    m.Reference().SetVisible(False)
    pad = pcbnew.PAD(m); pad.SetAttribute(pcbnew.PAD_ATTRIB_NPTH)
    pad.SetLayerSet(pad.UnplatedHoleMask())
    if slot:
        pad.SetShape(pcbnew.PAD_SHAPE_OVAL); pad.SetSize(pcbnew.VECTOR2I(MM(HOLE_D), MM(HOLE_D + 2 * slot)))
        pad.SetDrillShape(pcbnew.PAD_DRILL_SHAPE_OBLONG); pad.SetDrillSize(pcbnew.VECTOR2I(MM(HOLE_D), MM(HOLE_D + 2 * slot)))
    else:
        pad.SetShape(pcbnew.PAD_SHAPE_CIRCLE); pad.SetSize(pcbnew.VECTOR2I(MM(HOLE_D), MM(HOLE_D)))
        pad.SetDrillSize(pcbnew.VECTOR2I(MM(HOLE_D), MM(HOLE_D)))
    m.Add(pad)
    # keepout ring drawn on courtyard so the placer and DRC keep parts clear
    c = pcbnew.FP_SHAPE(m); c.SetShape(pcbnew.SHAPE_T_CIRCLE); c.SetLayer(pcbnew.F_CrtYd); c.SetWidth(MM(0.05))
    c.SetCenter(P(0, 0)); c.SetEnd(P(HOLE_D / 2 + 2.5, 0)); m.Add(c)
    board.Add(m); place(m, x, y)
    # screw-head keepout on both outer copper layers
    z = pcbnew.ZONE(board); z.SetIsRuleArea(True); z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True)
    z.SetDoNotAllowCopperPour(True); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.B_Cu); z.SetLayerSet(ls)
    # stadium around the slot: screw head / standoff (r 3) plus slot and hole slop
    import math
    r = HOLE_D / 2 + 1.75
    ol = z.Outline(); ol.NewOutline()
    pts = []
    for k in range(0, 19):
        a = math.pi + math.pi * k / 18
        pts.append((r * math.cos(a), -slot + r * math.sin(a)))
    for k in range(0, 19):
        a = math.pi * k / 18
        pts.append((r * math.cos(a), slot + r * math.sin(a)))
    for (dx, dy) in pts:
        ol.Append(MM(x + dx + OX), MM(y + dy + OY))
    board.Add(z)

for h, (hx, hy, sl) in HOLES.items():
    hole(h, hx, hy, sl)

# ---------- collect groups ----------
parts_by_ref = {p.ref: p for p in design.D.all_parts}
groups = []  # (sheet name, group title, [parts])
for sh in design.D.sheets:
    for gr in sh['groups']:
        seen = set(); ps = []
        for p in gr['parts']:
            if p.fp and not p.ref.startswith(('#', 'H')) and p.ref not in seen:
                seen.add(p.ref); ps.append(p)
        if ps: groups.append((sh['name'], gr['title'], ps))

FIXED = {}
for p in design.D.all_parts:
    if p.value.startswith('J15503'): FIXED[p.ref] = SOCKET
    if p.value.startswith('J15007'): FIXED[p.ref] = FPCONN
    if p.value == 'USB-C': FIXED[p.ref] = (X_R - 3.7, -114.0, 90)

for p in design.D.all_parts:
    if p.fp and not p.ref.startswith(('#', 'H')) and p.ref not in fps:
        load(p)
for ref, (fx, fy, fr) in FIXED.items():
    place(fps[ref], fx, fy, fr)

# ---------- zones ----------
def zone_of(sheet, title):
    if sheet.startswith('Explorer'): return 'A'
    if sheet.startswith('I/O'): return 'B'
    if sheet.startswith('Readback'): return 'C'
    if sheet.startswith('Audio'): return 'D'
    if title.startswith('5V input'): return 'P'
    if title.startswith('Front panel') or title.startswith('Optional direct'): return 'F'
    if title.startswith('J1') or title.startswith('Power flags'): return None
    return 'E'

ZONES = {  # name: (x0, x1, y_start, direction)  direction -1 = rows grow toward the front (more negative y)
    'P': (38.5, X_R - 0.5, -0.5, -1),
    'F': (X_TAB - 21.5, X_R - 0.5, -9.0, -1),
    'A': (X_L + 0.5, X_R - 0.5, None, -1),
    'B': (X_L + 0.5, X_R - 0.5, None, -1),
    'C': (X_L + 0.5, X_R - 0.5, None, -1),
    'D': (X_L + 0.5, X_R - 0.5, None, -1),
    'E': (X_L + 0.5, X_R - 0.5, None, -1),
}
GAP = float(os.environ.get('GAP', '0.5'))

def cluster_layout(ps, maxw):
    """lay parts of a group in rows; returns list of (fp, dx, dy, rot) relative to cluster top-left, w, h"""
    items = []; X = 0; Y = 0; rowh = 0; W = 0
    big = sorted(ps, key=lambda p: -(lambda b: (b[2] - b[0]) * (b[3] - b[1]))(bbox(fps[p.ref])))
    order = ps if len(ps) <= 8 else big
    for p in order:
        if p.ref in FIXED: continue
        m = fps[p.ref]; x0, y0, x1, y1 = bbox(m); w = x1 - x0; h = y1 - y0
        if X > 0 and X + w > maxw:
            X = 0; Y += rowh + GAP; rowh = 0
        items.append((m, X - x0, Y - y0))
        X += w + GAP; rowh = max(rowh, h); W = max(W, X)
    return items, W, Y + rowh

order_z = ['P', 'F', 'A', 'B', 'C', 'D', 'E']
by_zone = collections.OrderedDict((z, []) for z in order_z)
for sh, t, ps in groups:
    z = zone_of(sh, t)
    if z: by_zone[z].append((t, ps))
import re
def pin_x(n):
    inv = {design.pad_to_header(p): p for p in range(1, 33)}
    pad = inv[n]; col = (pad + 1) // 2
    return col
def gkey(item):
    t = item[0]
    m = re.match(r'(Header pin|Readback pin|Audio path to header pin) (\d+)', t)
    return (0, pin_x(int(m.group(2)))) if m else (1, 0)
for z in by_zone:
    by_zone[z].sort(key=gkey)

def area(m):
    b = bbox(m); return (b[2] - b[0]) * (b[3] - b[1])

# rectangles to pack, in order: (list of (fp, dx, dy), w, h)
def size(m):
    b = bbox(m); return b[2] - b[0], b[3] - b[1]
def place_c(m, cx, cy, rot=0):
    """place so the courtyard centre lands on (cx, cy)"""
    m.SetOrientationDegrees(0); m.SetPosition(pcbnew.VECTOR2I(0, 0))
    b = bbox(m); ox = (b[0] + b[2]) / 2; oy = (b[1] + b[3]) / 2
    import math
    r = math.radians(rot)
    # KiCad rotation (y down): (x,y) -> (x cos + y sin, -x sin + y cos)
    rx = ox * math.cos(r) + oy * math.sin(r); ry = -ox * math.sin(r) + oy * math.cos(r)
    place(m, cx - rx, cy - ry, rot)
def rsize(m, rot):
    w, h = size(m); return (h, w) if rot % 180 else (w, h)

def col_of(n):
    inv = {design.pad_to_header(p): p for p in range(1, 33)}
    pad = inv[n]; return (pad + 1) // 2, pad % 2   # column, 1 = chip row

UX0, UX1 = X_L + 0.6, X_R - 0.6
grp = {t: ps for sh, t, ps in groups}

SGAP = float(os.environ.get('SGAP', '0.15')); RGAP = float(os.environ.get('RGAP', '0')); KGAP = float(os.environ.get('KGAP', '0'))
# ---- explorer strips: one vertical strip per unknown pin, ordered by socket column
chan = sorted(design.EXP, key=lambda n: (col_of(n)[0], -col_of(n)[1]))
pitch = (UX1 - UX0) / len(chan)
Y_STRIP_BOT = -9.5
for i, n in enumerate(chan):
    ps = grp['Header pin %d' % n]
    by = {}
    for p in ps:
        by.setdefault(p.value.split(' ')[0], []).append(p)
    if '2N7002DW' in by:
        order = [by['1N4148WS'][0], by['100'][0], by['2N7002DW'][0], by['100k'][0], by['AO3401A'][0], by['2.2k'][0]]
        rots = [90, 90, 0, 90, 90, 90]
    else:
        order = [by['100'][0], by['2N7002'][0]]
        rots = [90, 90]
    cx = UX0 + pitch * (i + 0.5); y = Y_STRIP_BOT
    h3x, h3y, h3s = HOLES['H3']
    if abs(cx - h3x) < HOLE_D / 2 + 2.0 + 2.0:
        y = min(y, h3y - h3s - HOLE_D / 2 - 2.3)
    for p, r in zip(order, rots):
        m = fps[p.ref]; w, h = rsize(m, r)
        place_c(m, cx, y - h / 2, r); y -= h + SGAP
    strip_top = min(strip_top, y) if i else y
print('strip top', round(strip_top, 1))

# ---- readback 1M row
rb = sorted([p for p in design.D.all_parts if p.value == '1M'], key=lambda p: 99 if p.nets['1'] == '+5V' else col_of(int(p.nets['1'][2:].split('_')[0]) if p.nets['1'].startswith('HP') else {'5V_HDR_RAW': 7, '3V3_HDR': 26}.get(p.nets['1'], 1))[0])
y_rb = strip_top - 1.6 - RGAP
pr = (UX1 - UX0) / len(rb)
for i, p in enumerate(rb):
    m = fps[p.ref]; w, h = rsize(m, 90); place_c(m, UX0 + pr * (i + 0.5), y_rb - h / 2, 90)
y = y_rb - 3.2 - 1.4 - RGAP

# ---- audio pairs row
aud = sorted(design.AUD, key=lambda n: col_of(n)[0])
pa = (UX1 - UX0) / len(aud)
hmax = 0
for i, n in enumerate(aud):
    ps = grp['Audio path to header pin %d: 2.2k, 1uF 50V coupling capacitor' % n]
    r_ = [p for p in ps if p.value == '2.2k'][0]; c_ = [p for p in ps if p.value.startswith('1uF')][0]
    cx = UX0 + pa * (i + 0.5)
    mc = fps[c_.ref]; wc, hc = rsize(mc, 90); place_c(mc, cx - 1.1, y - hc / 2, 90)
    mr = fps[r_.ref]; wr, hr = rsize(mr, 90); place_c(mr, cx + 1.2, y - hr / 2, 90)
    hmax = max(hmax, hc, hr)
y -= hmax + 1.8 + RGAP

# ---- multiplexers row (readback A, readback B, audio L, audio R) with their support parts beside them
muxes = [p for p in design.D.all_parts if p.value.startswith('CD74HC4067')]
order_m = sorted(muxes, key=lambda p: ['readback A', 'readback B', 'audio L', 'audio R'].index(p.value.split('(')[1][:-1]))
pm = (UX1 - UX0) / 4
hm = 0
for i, p in enumerate(order_m):
    m = fps[p.ref]; w, h = rsize(m, 90); place_c(m, UX0 + pm * (i + 0.5), y - h / 2, 90); hm = max(hm, h)
y_mux_top = y - hm
placed = set(p.ref for p in order_m)
for n in chan:
    for p in grp['Header pin %d' % n]: placed.add(p.ref)
for p in rb: placed.add(p.ref)
for n in aud:
    for p in grp['Audio path to header pin %d: 2.2k, 1uF 50V coupling capacitor' % n]: placed.add(p.ref)
print('mux row top', round(y_mux_top, 1))

# ---- everything else: skyline pack from y_mux_top toward the front, zones B then E/F; P near the socket
rects = []
for z in ['B', 'E', 'F', 'C', 'D']:
    for t, ps in by_zone[z]:
        ps = [p for p in ps if p.ref not in FIXED and p.ref not in placed]
        if not ps: continue
        bigp = [p for p in ps if area(fps[p.ref]) >= 25]
        smallp = [p for p in ps if area(fps[p.ref]) < 25]
        for p in bigp:
            items, w, h = cluster_layout([p], 100); rects.append((z, items, w, h))
        if smallp:
            items, w, h = cluster_layout(smallp, 11 if len(smallp) <= 8 else 22); rects.append((z, items, w, h))

STEP = 0.25
XS = [X_L + 0.4 + i * STEP for i in range(int((X_R - X_L - 0.8) / STEP))]
sky = [y_mux_top - 1.0 - RGAP] * len(XS)
def fit(w, h):
    n = int(w / STEP) + 7; best = None
    for i in range(0, len(XS) - n + 1):
        base = min(sky[i:i + n]); top = base - h
        key = (-top, i)
        if best is None or key < best[0]: best = (key, i, base)
    return best
for z, items, w, h in rects:
    key, i, base = fit(w, h)
    x0 = XS[i] + 0.7; y0 = base - h - 1.3 - KGAP
    for m, dx, dy in items: place(m, x0 + dx, y0 + dy)
    for k in range(i, min(len(sky), i + int(w / STEP) + 7)): sky[k] = y0
# P zone: 5V input parts in a row right of the socket
xp = 37.6
for t, ps in by_zone['P']:
    for p in ps:
        m = fps[p.ref]; r = 90 if 'SMA' in p.fp else 0; w, h = rsize(m, r); place_c(m, xp + w / 2, -4.0, r); xp += w + 0.5
print('P zone ends at x', round(xp, 1))
print('highest used y', round(min(sky), 1), 'front edge', Y_FRONT)

# ---------- GND plane on In1, power-ish pour on In2 left for routing ----------
def pour(layer, net, prio=0):
    z = pcbnew.ZONE(board); z.SetLayer(layer); z.SetNet(netinfo[net]); z.SetAssignedPriority(prio)
    z.SetMinThickness(MM(0.2)); z.SetLocalClearance(MM(0.25)); z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    ol = z.Outline(); ol.NewOutline()
    for (px, py) in OUTLINE: ol.Append(MM(px + OX), MM(py + OY))
    board.Add(z); return z
pour(pcbnew.In1_Cu, 'GND')
pour(pcbnew.In4_Cu, 'GND')

# ---------- net classes ----------
nc = ds.m_NetSettings
default = nc.m_DefaultNetClass
default.SetTrackWidth(MM(0.2)); default.SetClearance(MM(0.18)); default.SetViaDiameter(MM(0.6)); default.SetViaDrill(MM(0.3))
pwr = pcbnew.NETCLASS('Power'); pwr.SetTrackWidth(MM(0.5)); pwr.SetClearance(MM(0.2)); pwr.SetViaDiameter(MM(0.8)); pwr.SetViaDrill(MM(0.4))
nc.m_NetClasses['Power'] = pwr
for n in ['+5V', '+5V_HDR', '5V_HDR_RAW', 'VBUS', '+3V3', 'BUCK_SW', 'GND']:
    nc.m_NetClassPatternAssignments.append((pcbnew.EDA_COMBINED_MATCHER(n, pcbnew.CTX_NETCLASS), 'Power')) if hasattr(pcbnew, 'EDA_COMBINED_MATCHER') else None

board.Save(OUT)
print('saved', OUT, 'footprints', len(board.GetFootprints()))

# ---------- courtyard overlap / outline check ----------
def courtyard_polys():
    out = []
    for m in board.GetFootprints():
        cy = m.GetCourtyard(pcbnew.F_CrtYd)
        if cy.OutlineCount(): out.append((m.GetReference(), cy.BBox()))
    return out
cys = courtyard_polys(); bad = 0
for i in range(len(cys)):
    for j in range(i + 1, len(cys)):
        a, b = cys[i][1], cys[j][1]
        if a.Intersects(b):
            ia = a.Intersect(b)
            if ia.GetWidth() > MM(0.05) and ia.GetHeight() > MM(0.05):
                bad += 1
                if bad < 15: print('overlap', cys[i][0], cys[j][0])
print('courtyard overlaps', bad)
import math
for h, (hx, hy, sl) in HOLES.items():
    for m in board.GetFootprints():
        if m.GetReference() in HOLES: continue
        for pad in m.Pads():
            px = pcbnew.ToMM(pad.GetPosition().x) - OX; py = pcbnew.ToMM(pad.GetPosition().y) - OY
            dy = max(0, abs(py - hy) - sl)
            if math.hypot(px - hx, dy) < HOLE_D / 2 + 1.5:
                print('near hole', h, m.GetReference(), pad.GetNumber()); break
