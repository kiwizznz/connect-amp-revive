"""Build a 3D-printable fit-check model of the rev 1 board from the kicad_pcb."""
import sys, pcbnew, trimesh, numpy as np
from shapely.geometry import Polygon, Point, box
from shapely import affinity
from shapely.ops import unary_union
SRC, OUT = sys.argv[1], sys.argv[2]
T = 1.6
b = pcbnew.LoadBoard(SRC)
ps = pcbnew.SHAPE_POLY_SET(); b.GetBoardPolygonOutlines(ps)
ol = ps.Outline(0)
pts = [(ol.CPoint(i).x / 1e6, ol.CPoint(i).y / 1e6) for i in range(ol.PointCount())]
xs = [p[0] for p in pts]; ys = [p[1] for p in pts]; X0, Y1 = min(xs), max(ys)
def tx(x, y): return (x - X0, Y1 - y)       # keep the top-view orientation, origin at board corner
board = Polygon([tx(*p) for p in pts])
for hi in range(ps.HoleCount(0)):           # inner cutouts (e.g. the middle-board tab slot)
    h = ps.Hole(0, hi)
    board = board.difference(Polygon([tx(h.CPoint(i).x / 1e6, h.CPoint(i).y / 1e6) for i in range(h.PointCount())]))
# mounting holes (NPTH pads, possibly slotted)
for m in b.GetFootprints():
    for p in m.Pads():
        if p.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH: continue
        c = tx(p.GetPosition().x / 1e6, p.GetPosition().y / 1e6)
        dx, dy = p.GetDrillSize().x / 1e6, p.GetDrillSize().y / 1e6
        r = min(dx, dy) / 2; half = (max(dx, dy) - min(dx, dy)) / 2
        hole = Point(c).buffer(r, 64) if half == 0 else unary_union([Point(c[0], c[1] + half).buffer(r, 64), Point(c[0], c[1] - half).buffer(r, 64), box(c[0] - r, c[1] - half, c[0] + r, c[1] + half)])
        board = board.difference(hole)
def ext(shape, h):
    geoms = getattr(shape, 'geoms', [shape])
    return trimesh.util.concatenate([trimesh.creation.extrude_polygon(g, h) for g in geoms if not g.is_empty])
meshes = [ext(board, T)]
# body blocks: (ref -> (width x, depth y, height) in footprint frame, or None = courtyard-based)
H = {'SOIC-24W': 2.65, 'SSOP-28': 2.0, 'TSSOP': 1.2, 'SOT-23': 1.2, 'SOT-363': 1.0, 'ESP32': 3.2, 'D_SMA': 2.3, 'L_Chang': 3.0,
     'SW_Push': 1.5, 'USB_C': 3.3, 'PinHeader_1x03': 8.5, 'Fuse_1206': 1.0, 'C_0805': 1.3, 'C_0603': 0.9, 'R_': 0.5, 'LED': 0.8,
     'D_SOD': 1.0, 'Molex_PicoBlade': 3.4, 'PinSocket_2x16': 4.3}
BODY = {'PinSocket_2x16_P2.00mm_Vertical_SMD': (4.0, 32.0)}   # 2x16 2mm socket body, footprint frame (x, y)
def height(fp):
    for k, v in H.items():
        if fp.startswith(k) or k in fp: return v
    return 1.0
for m in b.GetFootprints():
    fp = m.GetFPID().GetLibItemName().wx_str()
    if not fp or m.GetReference().startswith(('H', 'JP')) or m.GetReference() == 'J3': continue
    h = height(fp)
    if fp in BODY:
        w, d = BODY[fp]
        c = tx(m.GetPosition().x / 1e6, m.GetPosition().y / 1e6)
        shp = affinity.rotate(box(-w / 2, -d / 2, w / 2, d / 2), m.GetOrientationDegrees(), origin=(0, 0))
        shp = affinity.translate(shp, *c)
    else:
        cy = m.GetCourtyard(pcbnew.F_CrtYd)
        if cy.OutlineCount() == 0: continue
        o = cy.Outline(0)
        poly = Polygon([tx(o.CPoint(i).x / 1e6, o.CPoint(i).y / 1e6) for i in range(o.PointCount())])
        shp = poly.buffer(-0.25, join_style=2)
        if shp.is_empty: shp = poly
    mesh = ext(shp, h); mesh.apply_translation((0, 0, T)); meshes.append(mesh)
    if fp in BODY:
        # pin-1 marker: 1.5 mm post on the socket body over pad 1
        p1 = [p for p in m.Pads() if p.GetNumber() == '1'][0]
        c1 = tx(p1.GetPosition().x / 1e6, p1.GetPosition().y / 1e6)
        cc = tx(m.GetPosition().x / 1e6, m.GetPosition().y / 1e6)
        # pull marker onto the body centre line
        if abs(np.sin(np.radians(m.GetOrientationDegrees()))) > 0.5: c1 = (c1[0], cc[1])
        else: c1 = (cc[0], c1[1])
        post = trimesh.creation.cylinder(radius=0.9, height=1.5, sections=32); post.apply_translation((c1[0], c1[1], T + h + 0.75)); meshes.append(post)
# "TOP" raised letters (0.6 mm) on the component side, in a clear area near the front edge
def letter_blocks(ch, x, y, s=1.0):
    W, Hh, t = 3 * s, 5 * s, 0.8 * s
    R = {'T': [(0, Hh - t, W, Hh), (W / 2 - t / 2, 0, W / 2 + t / 2, Hh)],
         'O': [(0, 0, W, t), (0, Hh - t, W, Hh), (0, 0, t, Hh), (W - t, 0, W, Hh)],
         'P': [(0, 0, t, Hh), (0, Hh - t, W, Hh), (0, Hh / 2 - t / 2, W, Hh / 2 + t / 2), (W - t, Hh / 2, W, Hh)]}[ch]
    return [box(x + a, y + bb, x + c, y + d) for a, bb, c, d in R]
tx0, ty0 = float(sys.argv[3]), float(sys.argv[4])
lt = unary_union(sum([letter_blocks(ch, tx0 + i * 4.0, ty0) for i, ch in enumerate('TOP')], []))
m_ = ext(lt, 0.6); m_.apply_translation((0, 0, T)); meshes.append(m_)
out = trimesh.boolean.union(meshes, engine='manifold')
# socket pin holes: 1.3 mm holes on the 2.0 mm grid through the J1 block, so it can sit on the real header pins
holes = []
for m in b.GetFootprints():
    if m.GetFPID().GetLibItemName().wx_str() in BODY:
        for p in m.Pads():
            c = tx(p.GetPosition().x / 1e6, p.GetPosition().y / 1e6)
            # SMD pads sit outboard of the pin; pull each to the body centre line row (pin rows are 1 mm either side)
            cc = tx(m.GetPosition().x / 1e6, m.GetPosition().y / 1e6)
            if abs(np.sin(np.radians(m.GetOrientationDegrees()))) > 0.5:
                c = (c[0], cc[1] + (1.0 if c[1] > cc[1] else -1.0))
            else:
                c = (cc[0] + (1.0 if c[0] > cc[0] else -1.0), c[1])
            cyl = trimesh.creation.cylinder(radius=0.65, height=4.3 + 0.2, sections=24); cyl.apply_translation((c[0], c[1], T + 4.3 / 2 + 0.15)); holes.append(cyl)
if holes: out = trimesh.boolean.difference([out, trimesh.boolean.union(holes, engine='manifold')], engine='manifold')
out.export(OUT + '.stl'); out.export(OUT + '.3mf')
print('board', round(board.bounds[2], 2), 'x', round(board.bounds[3], 2), 'mm; parts', len(meshes) - 2, 'max z', round(out.bounds[1][2], 2))
