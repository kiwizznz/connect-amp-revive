"""Imports a Freerouting SES into the debug board without the KiCad GUI, routes the few
connections Freerouting left open (maze.py), then adds GND stitching vias, fills the pours and
writes the DRC report (copied from carrier rev A).

    python3 ses_import.py ../kicad/debugboard.kicad_pcb routed.ses
"""
import math
import os
import re
import sys

import pcbnew
from sexp import parse, find, find1
import maze


def load_ses(board, path):
    x = parse(open(path).read())[0]
    routes = find1(x, "routes")
    res = find1(routes, "resolution")
    scale = {"um": 1000.0, "mm": 1e6, "mil": 25400.0}[str(res[1])] / float(res[2])   # nm per SES unit
    nets = board.GetNetsByName()
    nt = nv = 0
    for net in find(find1(routes, "network_out"), "net"):
        name = str(net[1])
        ni = nets[name] if nets.has_key(name) else None
        for w in find(net, "wire"):
            p = find1(w, "path")
            layer = board.GetLayerID(str(p[1]))
            width = int(float(p[2]) * scale)
            pts = [float(v) for v in p[3:] if not isinstance(v, list)]
            xy = [(int(pts[i] * scale), int(-pts[i + 1] * scale)) for i in range(0, len(pts) - 1, 2)]
            for a, b in zip(xy, xy[1:]):
                t = pcbnew.PCB_TRACK(board)
                t.SetStart(pcbnew.VECTOR2I(*a)); t.SetEnd(pcbnew.VECTOR2I(*b))
                t.SetWidth(width); t.SetLayer(layer)
                if ni:
                    t.SetNet(ni)
                board.Add(t); nt += 1
        for v in find(net, "via"):
            pad = str(v[1])
            vx, vy = float(v[2]), float(v[3])
            via = pcbnew.PCB_VIA(board)
            via.SetPosition(pcbnew.VECTOR2I(int(vx * scale), int(-vy * scale)))
            m = re.search(r"_(\d+):(\d+)_um", pad)
            dia, drill = (int(m.group(1)), int(m.group(2))) if m else (600, 300)
            via.SetWidth(dia * 1000); via.SetDrill(drill * 1000); via.SetViaType(pcbnew.VIATYPE_THROUGH)
            via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
            if ni:
                via.SetNet(ni)
            board.Add(via); nv += 1
    return nt, nv


def stitch(board, pitch=5.0):
    """GND vias wherever both pours have room for one: a 5 mm grid over open areas, then one
    per leftover pour fragment that has no via yet, so every scrap of copper reaches the plane."""
    gnd = board.GetNetsByName()["GND"]
    zones = {z.GetLayer(): z for z in board.Zones() if z.GetNetname() == "GND"}
    R = pcbnew.FromMM(0.36)
    ring = [(int(R * math.cos(k * math.pi / 4)), int(R * math.sin(k * math.pi / 4))) for k in range(8)] + [(0, 0)]

    def fills():
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        return {lay: z.GetFilledPolysList(lay) for lay, z in zones.items()}

    holes = [t.GetPosition() for t in board.GetTracks() if t.GetClass() == "PCB_VIA"]
    holes += [p.GetPosition() for m in board.GetFootprints() for p in m.Pads() if p.GetDrillSize().x > 0]
    gap = pcbnew.FromMM(1.0)

    def room(f, x, y):
        if any(abs(h.x - x) < gap and abs(h.y - y) < gap and math.hypot(h.x - x, h.y - y) < gap for h in holes):
            return False
        return all(f[lay].Contains(pcbnew.VECTOR2I(x + dx, y + dy)) for lay in f for dx, dy in ring)

    def add(x, y):
        v = pcbnew.PCB_VIA(board); v.SetPosition(pcbnew.VECTOR2I(x, y)); v.SetWidth(pcbnew.FromMM(0.6))
        v.SetDrill(pcbnew.FromMM(0.3)); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetNet(gnd); board.Add(v)
        holes.append(pcbnew.VECTOR2I(x, y))

    f = fills()
    bb = board.GetBoardEdgesBoundingBox()
    step = pcbnew.FromMM(pitch)
    n = 0
    for y in range(bb.GetY() + step // 2, bb.GetBottom(), step):
        for x in range(bb.GetX() + step // 2, bb.GetRight(), step):
            if room(f, x, y):
                add(x, y); n += 1
    for _ in range(3):
        f = fills()
        anchors = [t.GetPosition() for t in board.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetname() == "GND"]
        anchors += [p.GetPosition() for m in board.GetFootprints() for p in m.Pads()
                    if p.GetNetname() == "GND" and p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH]
        added = 0
        for lay, ps in f.items():
            for i in range(ps.OutlineCount()):
                ol = ps.Outline(i)
                if any(ol.PointInside(a) for a in anchors):
                    continue
                obb = ol.BBox()
                s = pcbnew.FromMM(0.25)
                done = False
                for y in range(obb.GetY(), obb.GetBottom(), s):
                    for x in range(obb.GetX(), obb.GetRight(), s):
                        if ol.PointInside(pcbnew.VECTOR2I(x, y)) and room(f, x, y):
                            add(x, y); n += 1; added += 1; done = True
                            anchors.append(pcbnew.VECTOR2I(x, y))
                            break
                    if done:
                        break
        if not added:
            break
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    return n


if __name__ == "__main__":
    pcb, ses = sys.argv[1], sys.argv[2]
    b = pcbnew.LoadBoard(pcb)
    print("tracks, vias:", load_ses(b, ses))   # the board's own GND fan-out stays; SES omits fixed wiring
    print("left open by the router, now routed:", maze.finish(b))
    print("stitching vias:", stitch(b))
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.BuildConnectivity()
    print("unrouted:", b.GetConnectivity().GetUnconnectedCount(True))
    pcbnew.SaveBoard(pcb, b)
    rep = os.path.join(os.path.dirname(os.path.abspath(pcb)), "drc-report.txt")
    pcbnew.WriteDRCReport(pcbnew.LoadBoard(pcb), rep, pcbnew.EDA_UNITS_MILLIMETRES, True)
    txt = open(rep).read()
    print("DRC errors:", txt.count("Severity: error"), " warnings:", txt.count("Severity: warning"))
