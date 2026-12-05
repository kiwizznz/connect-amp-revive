"""Small grid maze router to finish the last few connections KiCad reports as unconnected.

usage: python3 fixroute.py in.kicad_pcb out.kicad_pcb
Reads the unconnected list from a DRC run, routes each pair with A* on a 0.1 mm grid
over F.Cu / In2 / In3 / B.Cu (In1/In4 are GND planes), with vias, then saves.
"""
import sys, os, heapq, math, re
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
import pcbnew

SRC, DST = sys.argv[1], sys.argv[2]
G = 0.05                   # grid mm
TW, CL = 0.15, 0.15
VD, VDR = 0.45, 0.2         # via
EDGE = 0.5
SLOP = 0.035
MARGIN = float(sys.argv[3]) if len(sys.argv) > 3 else 6.0
NM = 1e6

b = pcbnew.LoadBoard(SRC)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import rules; rules.apply(b)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
bb = b.GetBoardEdgesBoundingBox()
X0, Y0 = bb.GetX() / NM, bb.GetY() / NM
W = int(math.ceil(bb.GetWidth() / NM / G)) + 1
H = int(math.ceil(bb.GetHeight() / NM / G)) + 1
RL = [pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu, pcbnew.In4_Cu, pcbnew.B_Cu]       # routing layers
ALL = [pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu, pcbnew.In4_Cu, pcbnew.B_Cu]
print('grid', W, H)

def to_cell(x_nm, y_nm):
    return int(round((x_nm / NM - X0) / G)), int(round((y_nm / NM - Y0) / G))

def to_nm(cx, cy):
    return pcbnew.VECTOR2I(int(round((X0 + cx * G) * NM)), int(round((Y0 + cy * G) * NM)))

def raster_polyset(ps):
    img = Image.new('1', (W, H), 0); dr = ImageDraw.Draw(img)
    for i in range(ps.OutlineCount()):
        ol = ps.Outline(i)
        pts = [((ol.CPoint(k).x / NM - X0) / G, (ol.CPoint(k).y / NM - Y0) / G) for k in range(ol.PointCount())]
        if len(pts) > 2: dr.polygon(pts, fill=1, outline=1)
    return np.array(img, dtype=bool)

def items():
    for m in b.GetFootprints():
        for p in m.Pads(): yield p
    for t in b.GetTracks(): yield t

def copper(item, layer, inflate):
    ps = pcbnew.SHAPE_POLY_SET()
    item.TransformShapeToPolygon(ps, layer, int(inflate * NM), int(0.005 * NM), 0)
    return ps

def on_layer(item, layer):
    if item.GetClass() == 'PCB_VIA': return True
    return item.IsOnLayer(layer)

# board area minus edge clearance
outline = pcbnew.SHAPE_POLY_SET(); b.GetBoardPolygonOutlines(outline)
inside = raster_polyset(outline)
inside = ndimage.binary_erosion(inside, iterations=int(math.ceil((EDGE + TW / 2 + SLOP) / G)))
via_inside = ndimage.binary_erosion(inside, iterations=int(math.ceil((VD / 2 - TW / 2) / G)))
def prim(it):
    """geometry primitive (no inflation) in nm."""
    c = it.GetClass()
    if c == 'PCB_VIA': return ('circ', it.GetPosition(), it.GetWidth() / 2)
    if c == 'PCB_TRACK': return ('seg', it.GetStart(), it.GetEnd(), it.GetWidth() / 2)
    if c == 'PCB_ARC': return ('box', it.GetBoundingBox(), 0)
    return ('box', it.GetBoundingBox(), 0)

def draw(plist, infl=0.0):
    img = Image.new('1', (W, H), 0); dr = ImageDraw.Draw(img)
    for pr in plist:
        extra = pr[-1] if pr[0] == 'box' else 0
        if pr[0] == 'box':
            bx = pr[1]; e = (infl + extra) / G if pr[2] else infl / G
            x0 = (bx.GetX() / NM - X0) / G - e; y0 = (bx.GetY() / NM - Y0) / G - e
            x1 = (bx.GetRight() / NM - X0) / G + e; y1 = (bx.GetBottom() / NM - Y0) / G + e
            dr.rectangle([x0, y0, x1, y1], fill=1)
        elif pr[0] == 'circ':
            p, r = pr[1], pr[2] / NM / G + infl / G
            cx, cy = (p.x / NM - X0) / G, (p.y / NM - Y0) / G
            dr.ellipse([cx - r, cy - r, cx + r, cy + r], fill=1)
        else:
            a, c, r = pr[1], pr[2], pr[3] / NM / G + infl / G
            ax, ay = (a.x / NM - X0) / G, (a.y / NM - Y0) / G
            cx, cy = (c.x / NM - X0) / G, (c.y / NM - Y0) / G
            dr.line([ax, ay, cx, cy], fill=1, width=max(1, int(math.ceil(2 * r))))
            for (x, y) in ((ax, ay), (cx, cy)): dr.ellipse([x - r, y - r, x + r, y + r], fill=1)
    return np.array(img, dtype=bool)

CACHE = []   # (net, layers(set), prim, is_th, is_pad)
def build_cache():
    CACHE.clear()
    for it in items():
        lays = set(L for L in ALL if on_layer(it, L))
        th = it.GetClass() == 'PCB_VIA' or (it.GetClass() == 'PAD' and it.GetAttribute() == pcbnew.PAD_ATTRIB_PTH)
        CACHE.append((it.GetNetname(), lays, prim(it), th, it.GetClass() == 'PAD'))
build_cache()

keep = {L: np.zeros((H, W), bool) for L in ALL}
for z in b.Zones():
    if z.GetIsRuleArea():
        for L in ALL:
            if z.IsOnLayer(L): keep[L] |= raster_polyset(z.Outline())
# NPTH holes block every layer
for m in b.GetFootprints():
    for p in m.Pads():
        if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
            for L in ALL:
                keep[L] |= draw([('box', p.GetBoundingBox(), CL)])


POWER = {'GND', '+3V3', '+5V', '+5V_HDR', 'VBUS', '5V_HDR_RAW'}
def softable(n, pr): return pr[0] in ('seg', 'circ') and n not in POWER
def build_obstacles(net, rip=True):
    tr, soft = {}, {}
    inf = CL + TW / 2 + SLOP
    for L in RL:
        hard = [pr for (n, ls, pr, th, pad) in CACHE if n != net and L in ls and not (rip and softable(n, pr))]
        sf = [pr for (n, ls, pr, th, pad) in CACHE if n != net and L in ls and rip and softable(n, pr)]
        tr[L] = ~inside | keep[L] | draw(hard, inf)
        soft[L] = draw(sf, inf)
    vl = [pr for (n, ls, pr, th, pad) in CACHE if n != net and (ls - ({pcbnew.In1_Cu, pcbnew.In4_Cu} if n == 'GND' else set()))]
    via = ~via_inside | keep[pcbnew.F_Cu] | keep[pcbnew.B_Cu] | draw([p for (n, ls, p, th, pad) in CACHE if n != net and (ls - ({pcbnew.In1_Cu, pcbnew.In4_Cu} if n == 'GND' else set())) and not (rip and softable(n, p))], CL + VD / 2 + SLOP)
    vsoft = draw([p for (n, ls, p, th, pad) in CACHE if n != net and rip and softable(n, p) and (ls - {pcbnew.In1_Cu, pcbnew.In4_Cu} or True)], CL + VD / 2 + SLOP)
    # power-net tracks always hard for vias
    via |= draw([p for (n, ls, p, th, pad) in CACHE if n != net and n in POWER and p[0] == 'seg' and (ls & set(RL + [pcbnew.In1_Cu]))], CL + VD / 2 + SLOP)
    return tr, via, soft, vsoft

def same_net(net):
    cu = {L: draw([pr for (n, ls, pr, th, pad) in CACHE if n == net and L in ls]) for L in RL}
    vias = draw([pr for (n, ls, pr, th, pad) in CACHE if n == net and th])
    smd = draw([pr for (n, ls, pr, th, pad) in CACHE if n == net and pad and not th])
    return cu, vias, smd

def island(cu, vias, seed_layer, seed):
    """3D flood of same-net copper starting at seed cell."""
    stack = np.stack([cu[L] for L in RL])
    # connect layers through via cells
    lab, n = ndimage.label(stack | (np.broadcast_to(vias, stack.shape) & stack.any(0)),
                           structure=np.array([[[0,0,0],[0,1,0],[0,0,0]],[[0,1,0],[1,1,1],[0,1,0]],[[0,0,0],[0,1,0],[0,0,0]]]))
    li = RL.index(seed_layer) if seed_layer in RL else 0
    x, y = seed
    # nearest labelled cell to seed
    for rr in range(0, 8):
        sl = lab[:, max(0, y-rr):y+rr+1, max(0, x-rr):x+rr+1]
        ids = [v for v in np.unique(sl[li] if (sl[li] > 0).any() else sl) if v > 0]
        if ids: return lab == ids[0]
    return None

MOVES = [(1,0,1.0),(-1,0,1.0),(0,1,1.0),(0,-1,1.0),(1,1,1.414),(1,-1,1.414),(-1,1,1.414),(-1,-1,1.414)]
VIA_COST = 24.0

SOFT_COST = 15.0
def astar(tr, via, src, dst, soft=None, vsoft=None):
    nl = len(RL)
    free = np.stack([~tr[L] for L in RL])
    sof = np.stack([soft[L] for L in RL]) if soft else np.zeros_like(free)
    if vsoft is None: vsoft = np.zeros(free.shape[1:], bool)
    # diagonal moves need both orthogonal neighbours free (no corner cutting through obstacles)
    sy, sx = np.nonzero(src.any(0)); tys, txs = np.nonzero(dst.any(0))
    M = int(MARGIN / G)
    bx0, bx1 = min(sx.min(), txs.min()) - M, max(sx.max(), txs.max()) + M
    by0, by1 = min(sy.min(), tys.min()) - M, max(sy.max(), tys.max()) + M
    tcx, tcy = txs.mean(), tys.mean()
    def h(x, y): return math.hypot(x - tcx, y - tcy) * 0.9
    openh = []; g = {}; prev = {}
    for l, y, x in zip(*np.nonzero(src & (free | src))):
        if not free[l, y, x] and not src[l, y, x]: continue
        k = (l, x, y); g[k] = 0.0; heapq.heappush(openh, (h(x, y), 0.0, k))
    seen = set(); n = 0
    while openh:
        f, gc, k = heapq.heappop(openh)
        if k in seen: continue
        seen.add(k); n += 1
        if n > 6_000_000: break
        l, x, y = k
        if dst[l, y, x] and not src[l, y, x]:
            path = [k]
            while path[-1] in prev: path.append(prev[path[-1]])
            return path[::-1], n
        for dx, dy, c in MOVES:
            nx, ny = x + dx, y + dy
            if not (bx0 <= nx <= bx1 and by0 <= ny <= by1 and 0 <= nx < W and 0 <= ny < H): continue
            if not (free[l, ny, nx] or dst[l, ny, nx] or src[l, ny, nx]): continue
            if dx and dy and not ((free[l, y, nx] or src[l, y, nx] or dst[l, y, nx]) and (free[l, ny, x] or src[l, ny, x] or dst[l, ny, x])): continue
            nk = (l, nx, ny); ng = gc + c + (SOFT_COST if sof[l, ny, nx] else 0)
            if ng < g.get(nk, 1e18):
                g[nk] = ng; prev[nk] = k; heapq.heappush(openh, (ng + h(nx, ny), ng, nk))
        if not via[y, x]:
            for nl2 in range(nl):
                if nl2 == l: continue
                if not (free[nl2, y, x] or dst[nl2, y, x] or src[nl2, y, x]): continue
                nk = (nl2, x, y); ng = gc + VIA_COST + (SOFT_COST * 4 if vsoft[y, x] else 0)
                if ng < g.get(nk, 1e18):
                    g[nk] = ng; prev[nk] = k; heapq.heappush(openh, (ng + h(x, y), ng, nk))
    return None, n

def commit(net, path, srcmask, dstmask):
    netinfo = b.FindNet(net)
    # trim path portions inside source/destination copper (keep one cell of overlap)
    i0 = 0
    for i, (l, x, y) in enumerate(path):
        if srcmask[l, y, x]: i0 = i
    i1 = len(path) - 1
    for i in range(len(path) - 1, -1, -1):
        l, x, y = path[i]
        if dstmask[l, y, x]: i1 = i
    path = path[i0:i1 + 1]
    added = 0
    seg = [path[0]]
    def flush(seg):
        nonlocal added
        if len(seg) < 2: return
        # merge collinear
        pts = [seg[0]]
        for p in seg[1:]:
            if len(pts) >= 2:
                a, c = pts[-2], pts[-1]
                if (c[1]-a[1])*(p[2]-c[2]) == (c[2]-a[2])*(p[1]-c[1]): pts[-1] = p; continue
            pts.append(p)
        for a, c in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(b); t.SetStart(to_nm(a[1], a[2])); t.SetEnd(to_nm(c[1], c[2]))
            t.SetWidth(int(TW * NM)); t.SetLayer(RL[a[0]]); t.SetNet(netinfo); b.Add(t); added += 1
    for p in path[1:]:
        if p[0] != seg[-1][0]:
            flush(seg)
            v = pcbnew.PCB_VIA(b); v.SetPosition(to_nm(p[1], p[2])); v.SetWidth(int(VD * NM)); v.SetDrill(int(VDR * NM))
            v.SetNet(netinfo); b.Add(v)
            seg = [p]
        else:
            seg.append(p)
    flush(seg)
    return added

def unconnected():
    pcbnew.WriteDRCReport(b, '/tmp/fixroute.rpt', pcbnew.EDA_UNITS_MILLIMETRES, True)
    txt = open('/tmp/fixroute.rpt').read()
    out = []
    for blk in re.findall(r'\[unconnected_items\][^\n]*\n[^\n]*\n([^\n]*)\n([^\n]*)', txt):
        ends = []
        for line in blk:
            m = re.search(r'@\(([-\d.]+) mm, ([-\d.]+) mm\): .*?\[([^\]]+)\].* on (\S+)', line)
            if m: ends.append((float(m.group(1)), float(m.group(2)), m.group(3), m.group(4)))
        if len(ends) == 2: out.append(ends)
    return out

LMAP = {'F.Cu': pcbnew.F_Cu, 'In1.Cu': pcbnew.In1_Cu, 'In2.Cu': pcbnew.In2_Cu, 'In3.Cu': pcbnew.In3_Cu, 'In4.Cu': pcbnew.In4_Cu, 'B.Cu': pcbnew.B_Cu}
from scipy.spatial import cKDTree
def rip_conflicts(net, path):
    """remove other-net signal tracks that clash with the committed path."""
    pts = {}
    vias = []
    for i, (l, x, y) in enumerate(path):
        pts.setdefault(RL[l], []).append((X0 + x * G, Y0 + y * G))
        if i and path[i - 1][0] != l: vias.append((X0 + x * G, Y0 + y * G))
    trees = {L: cKDTree(np.array(p)) for L, p in pts.items()}
    vt = cKDTree(np.array(vias)) if vias else None
    ripped = set()
    for t in list(b.GetTracks()):
        if t.GetNetname() in POWER or t.GetNetname() == net: continue
        if t.GetClass() == 'PCB_VIA':
            p = t.GetPosition(); q = np.array([[p.x / NM, p.y / NM]]); r = t.GetWidth() / 2 / NM
            hit = any((tr_.query(q, distance_upper_bound=CL + TW / 2 + r + G)[0] < 1e9).any() for tr_ in trees.values())
            if vt is not None and (vt.query(q, distance_upper_bound=CL + VD / 2 + r + G)[0] < 1e9).any(): hit = True
            if hit: ripped.add(t.GetNetname()); b.Delete(t)
            continue
        if t.GetClass() != 'PCB_TRACK': continue
        a_, c_ = t.GetStart(), t.GetEnd(); w = t.GetWidth() / NM
        L = t.GetLayer()
        n = max(2, int(math.hypot(c_.x - a_.x, c_.y - a_.y) / NM / 0.05) + 1)
        sp = np.array([(a_.x / NM + (c_.x - a_.x) / NM * k / (n - 1), a_.y / NM + (c_.y - a_.y) / NM * k / (n - 1)) for k in range(n)])
        hit = False
        if L in trees and (trees[L].query(sp, distance_upper_bound=CL + TW / 2 + w / 2 + G)[0] < 1e9).any(): hit = True
        if vt is not None and (vt.query(sp, distance_upper_bound=CL + VD / 2 + w / 2 + G)[0] < 1e9).any(): hit = True
        if hit: ripped.add(t.GetNetname()); b.Delete(t)
    return ripped

def strict(cu):
    return {L: ndimage.binary_erosion(cu[L], iterations=1) | (cu[L] & ~ndimage.binary_dilation(ndimage.binary_erosion(cu[L], iterations=1), iterations=3)) for L in RL}

def clean_dangling():
    k = 0
    for _ in range(20):
        b.BuildConnectivity(); con = b.GetConnectivity(); rm = []
        for t in b.GetTracks():
            if t.GetClass() == 'PCB_TRACK' and t.GetNetname() not in POWER and con.TestTrackEndpointDangling(t, False): rm.append(t)
        if not rm: break
        for t in rm: b.Delete(t); k += 1
    return k

LMAP = {'F.Cu': pcbnew.F_Cu, 'In1.Cu': pcbnew.In1_Cu, 'In2.Cu': pcbnew.In2_Cu, 'In3.Cu': pcbnew.In3_Cu, 'In4.Cu': pcbnew.In4_Cu, 'B.Cu': pcbnew.B_Cu}
if os.environ.get('MODE') == 'fanout':
    net = 'GND'
    cu, vias, smd = same_net(net)
    stack = np.stack([cu[L] for L in RL])
    lab, nlab = ndimage.label(stack | (np.broadcast_to(vias, stack.shape) & stack.any(0)),
                           structure=np.array([[[0,0,0],[0,1,0],[0,0,0]],[[0,1,0],[1,1,1],[0,1,0]],[[0,0,0],[0,1,0],[0,0,0]]]))
    good = set(np.unique(lab[np.broadcast_to(vias, stack.shape) & (lab > 0)]))
    pads = [p for m in b.GetFootprints() for p in m.Pads() if p.GetNetname() == net and p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD]
    FR = os.environ.get('FANRIP') == '1'
    tr, via, soft, vsoft = build_obstacles(net, FR)
    via = via | smd
    netinfo = b.FindNet(net); added = 0; fails = []
    for p in pads:
        L = pcbnew.F_Cu if p.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu
        li = RL.index(L)
        cx, cy = to_cell(p.GetPosition().x, p.GetPosition().y)
        if lab[li, cy, cx] in good: continue
        isl = lab == lab[li, cy, cx]
        src = isl
        dst = np.zeros_like(isl); dst[li] = ~via & ~tr[L]
        R = int(4 / G)
        win = np.zeros_like(dst); win[:, max(0, cy-R):cy+R, max(0, cx-R):cx+R] = True
        dst &= win; dst &= ~src
        if not dst.any(): fails.append(p.GetParentAsString() if hasattr(p,'GetParentAsString') else str(cx)); continue
        path, n = astar(tr, np.ones_like(via), src, dst, soft if FR else None, None)   # no layer changes
        if path is not None and FR: print('ripped', rip_conflicts(net, path + [((path[-1][0] + 1) % len(RL), path[-1][1], path[-1][2])]))
        if path is None: fails.append((cx, cy)); continue
        commit(net, path, src, dst)
        # tie the start firmly into the pad centre
        i0 = max(i for i, (l_, x_, y_) in enumerate(path) if src[l_, y_, x_])
        t = pcbnew.PCB_TRACK(b); t.SetStart(p.GetPosition()); t.SetEnd(to_nm(path[i0][1], path[i0][2]))
        t.SetWidth(int(TW * NM)); t.SetLayer(L); t.SetNet(netinfo); b.Add(t)
        l, x, y = path[-1]
        v = pcbnew.PCB_VIA(b); v.SetPosition(to_nm(x, y)); v.SetWidth(int(VD * NM)); v.SetDrill(int(VDR * NM)); v.SetNet(netinfo); b.Add(v)
        added += 1
        # update obstacles locally: new via blocks other vias and tracks of other nets (GND only here, so just via map)
        yy, xx = np.ogrid[:H, :W]
        rr = (VD + CL) / G
        via |= (xx - x) ** 2 + (yy - y) ** 2 <= rr * rr
        good.add(lab[li, cy, cx])
    print('fanout vias', added, 'fails', len(fails), fails[:10])
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(DST)
    print('left', len(unconnected()))
    sys.exit(0)
ROUNDS = int(sys.argv[4]) if len(sys.argv) > 4 else 6
for rnd in range(ROUNDS):
    todo = unconnected()
    print('round', rnd, 'unconnected', len(todo), [t[0][2] for t in todo], flush=True)
    if not todo: break
    for a, c in todo:
        net = a[2]
        cu, vias, smd = same_net(net)
        s = island(cu, vias, LMAP.get(a[3]), to_cell(a[0] * NM, a[1] * NM))
        d = island(cu, vias, LMAP.get(c[3]), to_cell(c[0] * NM, c[1] * NM))
        if s is None or d is None or (s & d).any():
            print(net, 'island lookup failed / already joined'); continue
        st = np.stack([v for v in strict(cu).values()])
        s2, d2 = s & st, d & st
        if not s2.any(): s2 = s
        if not d2.any(): d2 = d
        rip = os.environ.get('RIP', '1') == '1'
        tr, via, soft, vsoft = build_obstacles(net, rip)
        via = via | smd
        path, n = astar(tr, via, s2, d2, soft, vsoft)
        if path is None:
            print(net, 'NO PATH', n, flush=True); continue
        k = commit(net, path, s2, d2)
        r = rip_conflicts(net, path) if rip else set()
        build_cache()
        print(net, 'routed', len(path), 'cells', k, 'segs; ripped', sorted(r), flush=True)
    if os.environ.get('CLEAN', '1') == '1': print('dangling removed', clean_dangling()); build_cache()
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.Save(DST)
print('left', len(unconnected()))
