"""Import a Specctra SES (from Freerouting) into a KiCad board without the GUI, then report unrouted links."""
import sys
sys.path.insert(0, '/tmp/hw/gen')
import pcbnew
from sexp import parse, find, find1

def load_ses(board, path):
    x = parse(open(path).read())[0]
    routes = find1(x, 'routes')
    res = find1(routes, 'resolution'); scale = 1000.0 / float(res[2])  # nm per unit (um/10 -> 100 nm)
    nets = board.GetNetsByName()
    nt = nv = 0
    for net in find(find1(routes, 'network_out'), 'net'):
        name = str(net[1]); ni = nets[name] if nets.has_key(name) else None
        for w in find(net, 'wire'):
            p = find1(w, 'path'); layer = board.GetLayerID(str(p[1])); width = int(float(p[2]) * scale)
            pts = [float(v) for v in p[3:] if not isinstance(v, list)]
            xy = [(int(pts[i] * scale), int(-pts[i + 1] * scale)) for i in range(0, len(pts) - 1, 2)]
            for a, b in zip(xy, xy[1:]):
                t = pcbnew.PCB_TRACK(board); t.SetStart(pcbnew.VECTOR2I(*a)); t.SetEnd(pcbnew.VECTOR2I(*b))
                t.SetWidth(width); t.SetLayer(layer)
                if ni: t.SetNet(ni)
                board.Add(t); nt += 1
        for v in find(net, 'via'):
            pad = str(v[1]); vx, vy = float(v[2]), float(v[3])
            via = pcbnew.PCB_VIA(board); via.SetPosition(pcbnew.VECTOR2I(int(vx * scale), int(-vy * scale)))
            # padstack name like Via[0-5]_600:300_um
            import re
            m = re.search(r'_(\d+):(\d+)_um', pad)
            dia, drill = (int(m.group(1)), int(m.group(2))) if m else (600, 300)
            via.SetWidth(dia * 1000); via.SetDrill(drill * 1000); via.SetViaType(pcbnew.VIATYPE_THROUGH)
            via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
            if ni: via.SetNet(ni)
            board.Add(via); nv += 1
    return nt, nv

def report(board, top=40):
    filler = pcbnew.ZONE_FILLER(board); filler.Fill(board.Zones())
    board.BuildConnectivity()
    c = board.GetConnectivity()
    print('unconnected links', c.GetUnconnectedCount(True))
    out = []
    for code, ni in board.GetNetsByNetcode().items():
        if code == 0: continue
        n = c.GetUnconnectedCount(False) if False else None
    return c

if __name__ == '__main__':
    b = pcbnew.LoadBoard(sys.argv[1])
    print('added tracks/vias', load_ses(b, sys.argv[2]))
    report(b)
    if len(sys.argv) > 3: b.Save(sys.argv[3])

def per_net(board):
    board.BuildConnectivity(); c = board.GetConnectivity()
    res = {}
    for code, ni in board.GetNetsByNetcode().items():
        if code == 0: continue
        rn = c.GetRatsnestForNet(code)
        if rn is None: continue
        edges = rn.GetEdges() if hasattr(rn, 'GetEdges') else []
        un = [e for e in edges if e.IsVisible()] if edges else []
        try:
            cnt = rn.GetUnconnectedCount() if hasattr(rn, 'GetUnconnectedCount') else len(un)
        except Exception:
            cnt = len(un)
        if cnt: res[ni.GetNetname()] = cnt
    return res

def net_islands(board, names=None):
    """For each net, number of separate copper islands among its pads (1 = fully routed)."""
    board.BuildConnectivity(); c = board.GetConnectivity()
    pads_by_net = {}
    for m in board.GetFootprints():
        for p in m.Pads():
            if p.GetNetCode() > 0: pads_by_net.setdefault(p.GetNetname(), []).append(p)
    out = {}
    for name, pads in pads_by_net.items():
        if names and name not in names: continue
        seen = set(); islands = 0
        key = lambda p: (p.GetParent().GetReference(), p.GetNumber(), p.GetPosition().x, p.GetPosition().y)
        for p in pads:
            if key(p) in seen: continue
            islands += 1; stack = [p]; seen.add(key(p))
            while stack:
                q = stack.pop()
                for r in c.GetConnectedPads(q):
                    if key(r) not in seen: seen.add(key(r)); stack.append(r)
        if islands > 1: out[name] = islands - 1
    return out

def islands_geo(board, names=None):
    """Union-find by geometry: pads, track ends, vias. Returns {net: missing links}."""
    import collections
    items = collections.defaultdict(list)  # net -> list of (kind, obj)
    for m in board.GetFootprints():
        for p in m.Pads():
            if p.GetNetCode() > 0: items[p.GetNetname()].append(('pad', p))
    for t in board.GetTracks():
        if t.GetNetCode() > 0: items[t.GetNetname()].append(('via' if t.GetClass() == 'PCB_VIA' else 'trk', t))
    zones = collections.defaultdict(list)
    for z in board.Zones():
        if z.GetNetCode() > 0 and not z.GetIsRuleArea(): zones[z.GetNetname()].append(z)
    out = {}
    for net, its in items.items():
        if names and net not in names: continue
        n = len(its); par = list(range(n))
        def f(i):
            while par[i] != i: par[i] = par[par[i]]; i = par[i]
            return i
        def u(i, j): par[f(i)] = f(j)
        def pts(kind, o):
            if kind == 'trk': return [o.GetStart(), o.GetEnd()]
            return [o.GetPosition()]
        def onlayer(kind, o, layer):
            if kind == 'via': return True
            if kind == 'pad': return o.IsOnLayer(layer)
            return o.GetLayer() == layer
        for i in range(n):
            ki, oi = its[i]
            for j in range(i + 1, n):
                kj, oj = its[j]
                if ki == 'pad' and kj == 'pad': continue
                # find a shared layer and touching point
                for (ka, oa, kb, ob) in ((ki, oi, kj, oj), (kj, oj, ki, oi)):
                    hit = False
                    for p in pts(ka, oa):
                        if kb == 'pad':
                            lay = oa.GetLayer() if ka == 'trk' else None
                            if (lay is None or ob.IsOnLayer(lay)) and ob.HitTest(p): hit = True
                        elif kb == 'via':
                            if ka == 'pad' and not ob.HitTest(oa.GetPosition()): continue
                            if ob.HitTest(p): hit = True
                        else:
                            if (ka == 'via' or ob.GetLayer() == oa.GetLayer()) and ob.HitTest(p, ob.GetWidth() // 4): hit = True
                        if hit: break
                    if hit: u(i, j); break
        # zone connectivity: pads/vias inside a same-net filled zone on their layer
        zs = zones.get(net, [])
        if zs:
            first = None
            for i, (k, o) in enumerate(its):
                if k == 'trk': continue
                for z in zs:
                    lay = z.GetLayer()
                    if (k == 'via' or o.IsOnLayer(lay)) and z.HitTestFilledArea(lay, o.GetPosition()):
                        if first is None: first = i
                        else: u(i, first)
                        break
        roots = set(f(i) for i, (k, o) in enumerate(its) if k == 'pad')
        if len(roots) > 1: out[net] = len(roots) - 1
    return out
