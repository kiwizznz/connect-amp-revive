"""Writes a board's tracks and vias to a SES routing snapshot that ses_import.py reads back.

The snapshot holds what the board has on top of the placed, unrouted one that build_pcb.py makes (its
pre-routes and GND fan-out are left out, as a router's own SES does). Run it on the board before the
stitching vias go in. It is how changes made by hand to a few tracks get back into
kicad/debugboard-routed.ses, so that a rebuild gives the same copper again.

    python3 ses_export.py unrouted.kicad_pcb routed.kicad_pcb debugboard-routed.ses
"""
import sys
from collections import Counter, defaultdict

import pcbnew

UNIT = 100                    # nm per SES unit ("resolution um 10")


def key(t):
    a, b = t.GetStart(), t.GetEnd()
    if t.GetClass() == "PCB_VIA":
        return ("via", t.GetNetname(), (a.x, a.y), t.GetWidth(), t.GetDrillValue())
    p, q = sorted([(a.x, a.y), (b.x, b.y)])
    return ("trk", t.GetNetname(), t.GetLayer(), t.GetWidth(), p, q)


def chains(segs):
    """Joins track segments that meet end to end into longer paths."""
    at = defaultdict(list)
    for s in segs:
        at[s[0]].append(s); at[s[1]].append(s)
    left, out = set(segs), []

    def walk(path):
        while True:
            nxt = [s for s in at[path[-1]] if s in left]
            if len(at[path[-1]]) != 2 or not nxt:
                return path
            s = nxt[0]; left.remove(s)
            path.append(s[1] if s[0] == path[-1] else s[0])

    for s in sorted(segs):
        if s in left:
            left.remove(s)
            out.append(walk(walk([s[0], s[1]])[::-1]))      # to one end, then on from the other
    return out


def write(keys, path):
    def xy(p):
        return f"{round(p[0] / UNIT)} {-round(p[1] / UNIT)}"

    vias = sorted({(k[3], k[4]) for k in keys if k[0] == "via"})
    pad = {v: f"Via[0-1]_{v[0] // 1000}:{v[1] // 1000}_um" for v in vias}
    L = ["(session routed", "  (base_design routed)", "  (routes", "    (resolution um 10)", "    (library_out"]
    for v in vias:
        L += [f'      (padstack "{pad[v]}"'] + [f"        (shape (circle {lay} {v[0] // UNIT} 0 0))" for lay in ("F.Cu", "B.Cu")]
        L += ["        (attach off)", "      )"]
    L += ["    )", "    (network_out"]
    for net in sorted({k[1] for k in keys}):
        L.append(f'      (net "{net}"')
        groups = defaultdict(list)
        for k in keys:
            if k[0] == "trk" and k[1] == net:
                groups[(k[2], k[3])].append((k[4], k[5]))
        for (lay, w), segs in sorted(groups.items()):
            for pts in chains(segs):
                L.append(f"        (wire (path {'F.Cu' if lay == pcbnew.F_Cu else 'B.Cu'} {w // UNIT} "
                         + "  ".join(xy(p) for p in pts) + "))")
        for k in sorted(k for k in keys if k[0] == "via" and k[1] == net):
            L.append(f'        (via "{pad[(k[3], k[4])]}" {xy(k[2])})')
        L.append("      )")
    L += ["    )", "  )", ")", ""]
    open(path, "w").write("\n".join(L))


if __name__ == "__main__":
    placed, routed, out = sys.argv[1:4]
    have = Counter(key(t) for t in pcbnew.LoadBoard(placed).GetTracks())
    new = Counter(key(t) for t in pcbnew.LoadBoard(routed).GetTracks()) - have
    write(sorted(new), out)               # a track that is there twice is written once
    print("tracks and vias written:", len(new))
