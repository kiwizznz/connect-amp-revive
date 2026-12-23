"""A small grid router for the few connections Freerouting leaves open on the debug board.

After the SES import, every net whose copper is still in more than one piece gets a maze route:
A* on a 0.05 mm grid over both layers, vias allowed, from its smallest piece to the rest. It keeps
the board's rules: 0.2 mm clearance (0.5 mm next to the speaker-sense nets), the edge and antenna
keep-outs, hole-to-hole spacing, no via inside a pad. The grid path is then straightened into the
longest clear straight runs. If a piece is boxed in, a second try may cross the router's own GND
tracks (not the fan-out stubs): those are cut where the new track passes, since the GND pours on
both layers carry the ground there; the import's final check confirms that GND stays whole.
Deterministic: the same board in gives the same copper out.

    import maze
    maze.finish(board)        # returns the number of connections it made
"""
import heapq
import math
from array import array

import numpy as np
import pcbnew

from design import NET_CLASSES

G = 0.05                      # grid pitch, mm
M = 0.05                      # margin for the grid's rounding (half a cell diagonal + a bit), mm
CLR, CLR_HV = 0.2, 0.5        # clearances, mm (design.NET_CLASSES)
HV = set(NET_CLASSES["HV"][2])
WIDTH = {n: w for (w, _, nets) in NET_CLASSES.values() for n in nets}
VIA_D, VIA_DRILL = 0.6, 0.3
HOLE_GAP = 0.25               # hole to hole, mm
VIA_COST = 1.5                # a via costs as much as this much track, mm
SOFT_COST = 6.0               # extra cost per grid step through a router GND track's space
STUB_W = 0.3                  # GND tracks this wide or wider are pad fan-out stubs: never cut
WINDOW = 5.0                  # search area: the net's extent plus this, mm
F, B = pcbnew.F_Cu, pcbnew.B_Cu


def mm(v):
    return v / 1e6


def nm(v):
    return int(round(v * 1e6))


def seg_dist(X, Y, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    if l2 == 0:
        return np.hypot(X - ax, Y - ay)
    t = np.clip(((X - ax) * dx + (Y - ay) * dy) / l2, 0.0, 1.0)
    return np.hypot(X - (ax + t * dx), Y - (ay + t * dy))


def poly_dist(X, Y, pts):
    """Distance from each grid point to a polygon, 0 inside."""
    d = np.full(X.shape, np.inf)
    inside = np.zeros(X.shape, bool)
    n = len(pts)
    for k in range(n):
        (x1, y1), (x2, y2) = pts[k], pts[(k + 1) % n]
        d = np.minimum(d, seg_dist(X, Y, x1, y1, x2, y2))
        if y1 != y2:
            inside ^= ((y1 > Y) != (y2 > Y)) & (X < (x2 - x1) * (Y - y1) / (y2 - y1) + x1)
    d[inside] = 0.0
    return d


def outline(shape_poly_set):
    o = shape_poly_set.Outline(0)
    return [(mm(o.CPoint(i).x), mm(o.CPoint(i).y)) for i in range(o.PointCount())]


class Grid:
    def __init__(self, x0, y0, x1, y1):
        self.x0, self.y0 = x0, y0
        self.nx = int(math.ceil((x1 - x0) / G)) + 1
        self.ny = int(math.ceil((y1 - y0) / G)) + 1
        self.X = x0 + np.arange(self.nx) * G
        self.Y = y0 + np.arange(self.ny) * G

    def sub(self, bx0, by0, bx1, by1):
        i0 = max(0, int(math.floor((bx0 - self.x0) / G)))
        i1 = min(self.nx, int(math.ceil((bx1 - self.x0) / G)) + 1)
        j0 = max(0, int(math.floor((by0 - self.y0) / G)))
        j1 = min(self.ny, int(math.ceil((by1 - self.y0) / G)) + 1)
        if i0 >= i1 or j0 >= j1:
            return None
        X, Y = np.meshgrid(self.X[i0:i1], self.Y[j0:j1])
        return (slice(j0, j1), slice(i0, i1)), X, Y

    def cell(self, x, y):
        return int(round((x - self.x0) / G)), int(round((y - self.y0) / G))

    def xy(self, i, j):
        return self.x0 + i * G, self.y0 + j * G

    def seg(self, mask, ax, ay, bx, by, r):
        s = self.sub(min(ax, bx) - r, min(ay, by) - r, max(ax, bx) + r, max(ay, by) + r)
        if s:
            sl, X, Y = s
            mask[sl] |= seg_dist(X, Y, ax, ay, bx, by) < r

    def poly(self, mask, pts, r):
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        s = self.sub(min(xs) - r, min(ys) - r, max(xs) + r, max(ys) + r)
        if s:
            sl, X, Y = s
            mask[sl] |= poly_dist(X, Y, pts) < r


def is_via(t):
    return t.GetClass() == "PCB_VIA"


def ends(t):
    return mm(t.GetStart().x), mm(t.GetStart().y), mm(t.GetEnd().x), mm(t.GetEnd().y)


def net_items(board, net):
    items = [t for t in board.GetTracks() if t.GetNetname() == net]
    items += [p for m in board.GetFootprints() for p in m.Pads() if p.GetNetname() == net]
    return items


def islands(board, net):
    """The net's copper, split into the pieces KiCad sees as connected."""
    c = board.GetConnectivity()
    items = net_items(board, net)
    key = {it.m_Uuid.AsString(): it for it in items}
    seen, groups = set(), []
    for it in items:
        k = it.m_Uuid.AsString()
        if k in seen:
            continue
        seen.add(k)
        grp, todo = [], [it]
        while todo:
            x = todo.pop()
            grp.append(x)
            for y in list(c.GetConnectedTracks(x)) + list(c.GetConnectedPads(x)):
                ky = y.m_Uuid.AsString()
                if ky in key and ky not in seen:
                    seen.add(ky)
                    todo.append(key[ky])
        groups.append(grp)
    return groups


def masks(board, g, net, w, soft=False):
    """Where a track centreline (per layer) and a via centre may not go. With soft=True the
    router's own GND tracks go into separate masks: passable at a cost, cut afterwards."""
    tb = {F: np.zeros((g.ny, g.nx), bool), B: np.zeros((g.ny, g.nx), bool)}
    vb = np.zeros((g.ny, g.nx), bool)
    ts = {F: np.zeros((g.ny, g.nx), bool), B: np.zeros((g.ny, g.nx), bool)}
    vs = np.zeros((g.ny, g.nx), bool)
    hv = net in HV

    def clr(other):
        return CLR_HV if hv or other in HV else CLR

    for t in board.GetTracks():
        n = t.GetNetname()
        if is_via(t):
            x, y = mm(t.GetPosition().x), mm(t.GetPosition().y)
            g.seg(vb, x, y, x, y, mm(t.GetDrillValue()) / 2 + VIA_DRILL / 2 + HOLE_GAP + M)
            if n == net:
                continue
            d = mm(t.GetWidth())
            for L in (F, B):
                g.seg(tb[L], x, y, x, y, d / 2 + w / 2 + clr(n) + M)
            g.seg(vb, x, y, x, y, d / 2 + VIA_D / 2 + clr(n) + M)
        elif n != net:
            ax, ay, bx, by = ends(t)
            tw = mm(t.GetWidth())
            cut = soft and n == "GND" and tw < STUB_W
            tm, vm = (ts, vs) if cut else (tb, vb)
            if t.GetLayer() in tm:
                g.seg(tm[t.GetLayer()], ax, ay, bx, by, tw / 2 + w / 2 + clr(n) + M)
            g.seg(vm, ax, ay, bx, by, tw / 2 + VIA_D / 2 + clr(n) + M)
    for m in board.GetFootprints():
        for p in m.Pads():
            n = p.GetNetname()
            pts = outline(p.GetEffectivePolygon())
            if p.GetDrillSize().x > 0:
                x, y = mm(p.GetPosition().x), mm(p.GetPosition().y)
                hr = mm(max(p.GetDrillSize().x, p.GetDrillSize().y)) / 2
                g.seg(vb, x, y, x, y, hr + VIA_DRILL / 2 + HOLE_GAP + M)
            if n == net:
                g.poly(vb, pts, VIA_D / 2 + M)          # no via in (or touching) our own pads
                continue
            for L in (F, B):
                if p.IsOnLayer(L):
                    g.poly(tb[L], pts, w / 2 + clr(n) + M)
            g.poly(vb, pts, VIA_D / 2 + clr(n) + M)
    for z in board.Zones():
        if not z.GetIsRuleArea():
            continue
        pts = outline(z.Outline())
        for L in (F, B):
            if z.GetDoNotAllowTracks() and z.IsOnLayer(L):
                g.poly(tb[L], pts, w / 2 + M)
        if z.GetDoNotAllowVias():
            g.poly(vb, pts, VIA_D / 2 + M)
    for L in (F, B):
        ts[L] &= ~tb[L]
    vs &= ~vb
    return tb, vb, ts, vs


def cells_of(g, items, tb):
    """Grid cells (layer, i, j) where a new track end touches these items."""
    out = set()
    for it in items:
        if is_via(it):
            x, y = mm(it.GetPosition().x), mm(it.GetPosition().y)
            s = g.sub(x - 0.3, y - 0.3, x + 0.3, y + 0.3)
            if s:
                sl, X, Y = s
                ok = np.hypot(X - x, Y - y) < mm(it.GetWidth()) / 2 - 0.02
                for L in (F, B):
                    add(out, L, sl, ok & ~tb[L][sl])
        elif it.GetClass() == "PCB_TRACK":
            ax, ay, bx, by = ends(it)
            r = mm(it.GetWidth()) / 2
            L = it.GetLayer()
            if L not in tb:
                continue
            s = g.sub(min(ax, bx) - r, min(ay, by) - r, max(ax, bx) + r, max(ay, by) + r)
            if s:
                sl, X, Y = s
                add(out, L, sl, (seg_dist(X, Y, ax, ay, bx, by) < r - 0.02) & ~tb[L][sl])
        else:                                       # pad
            pts = outline(it.GetEffectivePolygon())
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            s = g.sub(min(xs), min(ys), max(xs), max(ys))
            if s:
                sl, X, Y = s
                inside = poly_dist(X, Y, pts) == 0
                for L in (F, B):
                    if it.IsOnLayer(L):
                        add(out, L, sl, inside & ~tb[L][sl])
    return out


def add(out, L, sl, ok):
    js, is_ = np.nonzero(ok)
    for j, i in zip(js + sl[0].start, is_ + sl[1].start):
        out.add((L, int(i), int(j)))


MOVES = [(1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
         (1, 1, math.sqrt(2)), (1, -1, math.sqrt(2)), (-1, 1, math.sqrt(2)), (-1, -1, math.sqrt(2))]


def astar(g, tb, vb, seeds, targets, ts=None, vs=None):
    nx, ny = g.nx, g.ny
    N = nx * ny
    LAY = (F, B)
    blk = [tb[F].ravel().tobytes(), tb[B].ravel().tobytes()]
    vblk = vb.ravel().tobytes()
    if ts is None:
        sft = [bytes(N), bytes(N)]
        vsft = bytes(N)
    else:
        sft = [ts[F].ravel().tobytes(), ts[B].ravel().tobytes()]
        vsft = vs.ravel().tobytes()
    tset = {LAY.index(L) * N + j * nx + i for (L, i, j) in targets}
    ti = [i for (_, i, _) in targets]
    tj = [j for (_, _, j) in targets]
    bi0, bi1, bj0, bj1 = min(ti), max(ti), min(tj), max(tj)
    R2 = math.sqrt(2) - 2

    def h(i, j):
        dx = bi0 - i if i < bi0 else (i - bi1 if i > bi1 else 0)
        dy = bj0 - j if j < bj0 else (j - bj1 if j > bj1 else 0)
        return dx + dy + R2 * min(dx, dy)

    INF = float("inf")
    gs = array("d", [INF]) * (2 * N)
    came = array("l", [-1]) * (2 * N)
    heap = []
    for (L, i, j) in sorted(seeds):
        s = LAY.index(L) * N + j * nx + i
        gs[s] = 0.0
        heap.append((h(i, j), 0.0, s))
    heapq.heapify(heap)
    vc = VIA_COST / G
    while heap:
        f, gc, s = heapq.heappop(heap)
        if gc > gs[s]:
            continue
        if s in tset:
            path = [s]
            while came[s] != -1:
                s = came[s]
                path.append(s)
            path.reverse()
            return [(LAY[p // N], (p % N) % nx, (p % N) // nx) for p in path]
        li, r = divmod(s, N)
        j, i = divmod(r, nx)
        bl, sl = blk[li], sft[li]
        for di, dj, cost in MOVES:
            ii, jj = i + di, j + dj
            if 0 <= ii < nx and 0 <= jj < ny:
                r2 = jj * nx + ii
                if bl[r2]:
                    continue
                s2 = li * N + r2
                ng = gc + cost + (SOFT_COST if sl[r2] else 0.0)
                if ng < gs[s2]:
                    gs[s2] = ng
                    came[s2] = s
                    heapq.heappush(heap, (ng + h(ii, jj), ng, s2))
        if not vblk[r]:
            s2 = (1 - li) * N + r
            ng = gc + vc + (10 * SOFT_COST if vsft[r] else 0.0)
            if ng < gs[s2]:
                gs[s2] = ng
                came[s2] = s
                heapq.heappush(heap, (ng + h(i, j), ng, s2))
    return None


def clear(g, mask, p, q):
    d = math.hypot(q[0] - p[0], q[1] - p[1])
    n = max(1, int(math.ceil(d / (G / 4))))
    for k in range(n + 1):
        x = p[0] + (q[0] - p[0]) * k / n
        y = p[1] + (q[1] - p[1]) * k / n
        i, j = g.cell(x, y)
        if not (0 <= i < g.nx and 0 <= j < g.ny) or mask[j, i]:
            return False
    return True


def straighten(g, mask, pts):
    """Corner points of a grid path, then the longest clear straight runs between them."""
    if len(pts) <= 2:
        return pts
    corners = [pts[0]]
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        if (b[0] - a[0], b[1] - a[1]) != (c[0] - b[0], c[1] - b[1]):
            corners.append(b)
    corners.append(pts[-1])
    out, k = [corners[0]], 0
    while k < len(corners) - 1:
        nxt = k + 1
        for m in range(len(corners) - 1, k + 1, -1):
            if clear(g, mask, g.xy(*corners[k]), g.xy(*corners[m])):
                nxt = m
                break
        out.append(corners[nxt])
        k = nxt
    return out


def seg_seg(a, b, c, d):
    """Distance between segments ab and cd (mm tuples)."""
    def pd(p, q, r):
        return float(seg_dist(np.array(p[0]), np.array(p[1]), q[0], q[1], r[0], r[1]))

    def cross(o, p, q):
        return (p[0] - o[0]) * (q[1] - o[1]) - (p[1] - o[1]) * (q[0] - o[0])
    d1, d2, d3, d4 = cross(c, d, a), cross(c, d, b), cross(a, b, c), cross(a, b, d)
    if ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)) and d1 and d2 and d3 and d4:
        return 0.0
    return min(pd(a, c, d), pd(b, c, d), pd(c, a, b), pd(d, a, b))


def cut_gnd(board, new):
    """Remove the router's GND tracks (not fan-out stubs) that the new copper would touch."""
    gone = 0
    for t in list(board.GetTracks()):
        if is_via(t) or t.GetNetname() != "GND" or mm(t.GetWidth()) >= STUB_W:
            continue
        ax, ay, bx, by = ends(t)
        tw = mm(t.GetWidth())
        for kind, L, p, q, wid in new:
            if kind == "t" and L != t.GetLayer():
                continue
            if seg_seg((ax, ay), (bx, by), p, q) < tw / 2 + wid / 2 + CLR + 0.01:
                board.Remove(t)
                gone += 1
                break
    return gone


def route(board, net, src, dst, w, grow=0.0, soft=False):
    items = src + dst
    xs, ys = [], []
    for it in items:
        bb = it.GetBoundingBox()
        xs += [mm(bb.GetX()), mm(bb.GetRight())]
        ys += [mm(bb.GetY()), mm(bb.GetBottom())]
    eb = board.GetBoardEdgesBoundingBox()
    win = WINDOW + grow
    g = Grid(max(mm(eb.GetX()), min(xs) - win), max(mm(eb.GetY()), min(ys) - win),
             min(mm(eb.GetRight()), max(xs) + win), min(mm(eb.GetBottom()), max(ys) + win))
    tb, vb, ts, vs = masks(board, g, net, w, soft)
    seeds, targets = cells_of(g, src, tb), cells_of(g, dst, tb)
    if not seeds or not targets:
        return None
    path = astar(g, tb, vb, seeds, targets, ts, vs) if soft else astar(g, tb, vb, seeds, targets)
    if not path:
        return None
    new = []
    ni = board.GetNetsByName()[net]
    runs, cur = [], [path[0]]
    for a, b in zip(path, path[1:]):
        if a[0] != b[0]:
            runs.append(cur)
            cur = [b]
        else:
            cur.append(b)
    runs.append(cur)
    length, vias = 0.0, 0
    for k, run in enumerate(runs):
        L = run[0][0]
        pts = straighten(g, tb[L] | ts[L], [(i, j) for (_, i, j) in run])
        for a, b in zip(pts, pts[1:]):
            (ax, ay), (bx, by) = g.xy(*a), g.xy(*b)
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(pcbnew.VECTOR2I(nm(ax), nm(ay)))
            t.SetEnd(pcbnew.VECTOR2I(nm(bx), nm(by)))
            t.SetWidth(nm(w))
            t.SetLayer(L)
            t.SetNet(ni)
            board.Add(t)
            new.append(("t", L, (ax, ay), (bx, by), w))
            length += math.hypot(bx - ax, by - ay)
        if k < len(runs) - 1:
            x, y = g.xy(*pts[-1][:2])
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(pcbnew.VECTOR2I(nm(x), nm(y)))
            v.SetWidth(nm(VIA_D))
            v.SetDrill(nm(VIA_DRILL))
            v.SetLayerPair(F, B)
            v.SetNet(ni)
            board.Add(v)
            new.append(("v", None, (x, y), (x, y), VIA_D))
            vias += 1
    cut = cut_gnd(board, new) if soft else 0
    return length, vias, cut


def finish(board, verbose=True):
    """Join every net that is still in pieces. Returns how many connections were made."""
    made = 0
    names = sorted(str(n) for n in board.GetNetsByName().keys() if str(n) and str(n) != "GND")
    for net in names:
        net = str(net)
        for _ in range(4):
            board.BuildConnectivity()
            groups = islands(board, net)
            if len(groups) < 2:
                break
            groups.sort(key=lambda grp: (len(grp), min((it.GetPosition().x, it.GetPosition().y) for it in grp)))
            src = groups[0]
            dst = [it for grp in groups[1:] for it in grp]
            w0 = WIDTH.get(net, 0.25)
            res = None
            tries = []
            for opt in ((w0, 0.0, False), (0.25, 0.0, False), (0.25, 20.0, False),
                        (w0, 0.0, True), (0.25, 0.0, True), (0.25, 20.0, True)):
                if opt[0] <= w0 and opt not in tries:
                    tries.append(opt)
            for w, grow, soft in tries:
                res = route(board, net, src, dst, w, grow, soft)
                if res:
                    break
            if not res:
                if verbose:
                    print("maze: no route for", net)
                break
            made += 1
            if verbose:
                print(f"maze: {net}: {res[0]:.1f} mm, {res[1]} via(s), {w} mm wide"
                      + (f", {res[2]} router GND segment(s) cut" if res[2] else ""))
    board.BuildConnectivity()
    return made
