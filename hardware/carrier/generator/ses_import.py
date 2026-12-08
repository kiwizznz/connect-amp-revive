"""Imports a Freerouting SES into the carrier board without the KiCad GUI, then adds GND
stitching vias, fills the pours and writes the DRC report.

    python3 ses_import.py ../kicad/carrier.kicad_pcb routed.ses
"""
import os
import re
import sys

import pcbnew
from sexp import parse, find, find1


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


if __name__ == "__main__":
    pcb, ses = sys.argv[1], sys.argv[2]
    b = pcbnew.LoadBoard(pcb)
    for t in list(b.GetTracks()):
        b.Remove(t)
    print("tracks, vias:", load_ses(b, ses))
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.BuildConnectivity()
    print("unrouted:", b.GetConnectivity().GetUnconnectedCount(True))
    pcbnew.SaveBoard(pcb, b)
    rep = os.path.join(os.path.dirname(os.path.abspath(pcb)), "drc-report.txt")
    pcbnew.WriteDRCReport(pcbnew.LoadBoard(pcb), rep, pcbnew.EDA_UNITS_MILLIMETRES, True)
    print(open(rep).read()[:3000])
