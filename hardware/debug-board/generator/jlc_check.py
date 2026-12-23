"""Picture of how JLCPCB's placement preview has to look, with the spots to check marked.

    python3 jlc_check.py ../kicad/debugboard.kicad_pcb ../fab/debugboard-revB2-jlc-cpl.csv ../debugboard-revB2-jlc-check.svg

The bare board comes from render.py. On top go the fitted parts (their body from KiCad's assembly layer) with the
marks that JLC's viewer draws in pink: a dot at pin 1, + and - on LEDs and diodes, an arrow where a wire goes in.
This is the target JLC's preview has to meet. Which parts are fitted, and where J2 sits, is read from the placement
file; every direction comes from the KiCad board, so the picture says nothing about the angles in that file.
"""
import csv
import os
import re
import subprocess
import sys
import tempfile

import pcbnew

import design as D

pcb, cpl_file, out = sys.argv[1:4]
mm = pcbnew.ToMM
S = 12.0                             # px per mm, as in render.py
PINK, MARK, FONT = "#ff2bd6", "#ff8c00", "font-family='DejaVu Sans, Arial, sans-serif'"
b = pcbnew.LoadBoard(pcb)
cpl = {r["Designator"]: r for r in csv.DictReader(open(cpl_file))}
svgf = os.path.join(tempfile.mkdtemp(), "board.svg")
subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "render.py"), pcb, "top", svgf],
               check=True, capture_output=True)
base = open(svgf).read()
vx, vy, vw, vh = (float(v) for v in re.search(r'viewBox="([-\d.\s]+)"', base).group(1).split())
inner = base[base.index(">") + 1:base.rindex("</svg>")]
bb = b.ComputeBoundingBox(False)
OX, OY = mm(bb.GetX()), mm(bb.GetY())     # KiCad page position of the picture's origin


def at(v):
    return mm(v.x) - OX, mm(v.y) - OY


art = []


def rect(x0, y0, x1, y1, fill, op=1.0, stroke="#111", w=0.08, rx=0.1):
    art.append(f'<rect x="{x0:.3f}" y="{y0:.3f}" width="{x1 - x0:.3f}" height="{y1 - y0:.3f}" rx="{rx}" '
               f'fill="{fill}" fill-opacity="{op}" stroke="{stroke}" stroke-width="{w}"/>')


def dot(x, y, r=0.42, c=PINK):
    art.append(f'<circle cx="{x:.3f}" cy="{y:.3f}" r="{r}" fill="{c}"/>')


def txt(x, y, s, size, fill, anchor="middle", weight="bold"):
    art.append(f"<text x='{x:.3f}' y='{y:.3f}' {FONT} font-size='{size}' text-anchor='{anchor}' font-weight='{weight}' "
               f"fill='{fill}'>{s}</text>")


def fab_box(m):
    """Extent of the part's body: its lines on the assembly layer."""
    xs, ys = [], []
    for g in m.GraphicalItems():
        if g.GetLayer() == pcbnew.F_Fab and g.GetClass() in ("MGRAPHIC", "FP_SHAPE", "PCB_SHAPE"):
            for p in (g.GetStart(), g.GetEnd()):
                x, y = at(p)
                xs.append(x)
                ys.append(y)
    return (min(xs), min(ys), max(xs), max(ys)) if xs else None


def pads(m):
    return [(p.GetNumber(), *at(p.GetPosition())) for p in m.Pads() if p.GetNumber()]


where = {}
fitted = set(cpl) | {"U1"}
for m in sorted(b.GetFootprints(), key=lambda m: m.GetReference()):
    ref = m.GetReference()
    if ref not in fitted:
        continue
    box, pp = fab_box(m), pads(m)
    x, y = at(m.GetPosition())
    where[ref] = (x, y)
    if ref == "U1":                          # the two sockets, not the DevKit's outline
        for lo, hi in ((1, 22), (23, 44)):
            q = [(a, c) for n, a, c in pp if lo <= int(n) <= hi]
            rect(min(a for a, _ in q) - 1.27, q[0][1] - 1.27, max(a for a, _ in q) + 1.27, q[0][1] + 1.27, "#262626")
            for a, c in q:
                rect(a - 0.45, c - 0.45, a + 0.45, c + 0.45, "#6b6b6b", w=0.05)
        continue
    if ref == "J8":                          # the screw terminal: wires go in from the left board edge
        rect(*box, "#5fd08f", 0.95)
        for _, a, c in pp:
            art.append(f'<circle cx="{a}" cy="{c}" r="1.75" fill="#d8d8d8" stroke="#111" stroke-width="0.1"/>')
            art.append(f'<path d="M{a - 1.3},{c + 1.2} L{a + 1.3},{c - 1.2}" stroke="#111" stroke-width="0.3"/>')
            x0 = box[0] - 1.6
            art.append(f'<path d="M{x0},{c - 0.4} h2.6 v-0.8 l1.6,1.2 l-1.6,1.2 v-0.8 h-2.6 z" fill="{PINK}"/>')
        where[ref] = ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)
        continue
    if ref == "J2":                          # JLC's part is centred on its pad centres (see fab.py)
        cx = float(cpl[ref]["Mid X"].rstrip("m")) - OX
        dx = cx - 0.5 * (min(a for _, a, _ in pp) + max(a for _, a, _ in pp))
        assert abs(dx) < 0.05, dx
        rect(*box, "#a9a59a", 0.95)
        tails = sorted((c, a) for n, a, c in pp if n.isdigit())
        for c, a in tails:
            rect(a - 0.55, c - 0.16, box[0] + 0.1, c + 0.16, "#e6e6e6", w=0.03)
        x1 = box[2] - 0.35
        art.append(f'<path d="M{x1 + 0.9},{tails[0][0]} H{x1} V{tails[-1][0]} H{x1 + 0.9}" fill="none" stroke="{PINK}" stroke-width="0.35"/>')
        where[ref] = ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)
        continue
    if m.GetAttributes() & pcbnew.FP_THROUGH_HOLE:
        xs, ys = [a for _, a, _ in pp], [c for _, _, c in pp]
        g = 1.0 if ref == "J1" else 1.27
        rect(min(xs) - g, min(ys) - g, max(xs) + g, max(ys) + g, "#262626")
        for a, c in zip(xs, ys):
            rect(a - 0.3, c - 0.3, a + 0.3, c + 0.3, "#e3b84d", w=0.03)
        where[ref] = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
        continue
    kind = re.match(r"[A-Z]+", ref).group()
    fill = {"C": "#b98a4e", "R": "#1d1d1d", "F": "#2b2b2b", "FB": "#4a4a4a", "D": "#2b2b2b"}.get(kind, "#2b2b2b")
    led = "LED" in m.GetFPIDAsString()
    if box:
        rect(*box, "#e9e4d4" if led else fill, 0.95)
    if kind in ("U", "Q") or m.GetFPIDAsString().endswith("SOT-23"):
        n, a, c = next(p for p in pp if p[0] == "1")
        cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        # the dot sits at the outer end of pad 1
        if abs(a - cx) * (box[3] - box[1]) > abs(c - cy) * (box[2] - box[0]):
            dot(a + (0.75 if a > cx else -0.75), c)
        else:
            dot(a, c + (0.75 if c > cy else -0.75))
    elif kind == "D":
        k = next(p for p in pp if p[0] == "1")
        an = next(p for p in pp if p[0] == "2")
        off = 0.45 if led else 0.75
        for (_, a, c), sign in ((k, "\u2212"), (an, "+")):
            ux, uy = a - (k[1] + an[1]) / 2, c - (k[2] + an[2]) / 2
            n_ = (ux * ux + uy * uy) ** 0.5
            txt(x + ux / n_ * off, y + uy / n_ * off + 0.42, sign, 1.25, PINK)

# numbered rings
NOTES = [
    ("J2", 0, (3.6, 10.2), "J2, front-panel socket",
     ["Ten legs in the middle of their ten pads. Opening", "to the right, its front just short of the edge."]),
    ("J8", 7.2, (8.4, -6.6), "J8, screw terminal",
     ["Its arrows come in from the LEFT board edge.", "It seems to stick out there, even more than here."]),
    ("J1", 0, (-23.4, -4.2), "J1, amp cable",
     ["Two rows of 16 pins inside the printed box, either", "way round. Or only a small chequered square: JLC", "has no drawing of it then. Also fine."]),
    ("U3", 3.6, (-5.0, 0.4), "All chips (U3, U5 to U9)",
     ["The dot next to the small triangle printed on the", "board. U3 and U9: five legs on five pads."]),
    ("U9", 3.6, (4.9, -2.6), None, None),
    ("D1", 0, (-3.2, -3.0), "D1, D2, D6: + on the right",
     ["D3-D5 and D9-D16: + on top. If a LED shows a dot", "instead, the dot must be where the + is here."]),
    ("D17", 0, (-5.0, 0.0), "D7, D8, D17-D28, Q1-Q4: three legs each",
     ["One leg on each pad, the single leg on the", "single pad."]),
]
num, legend, seen = 0, [], {}
for ref, r, (dx, dy), head, rows in NOTES:
    x, y = where[ref]
    if head:
        num += 1
        legend.append((num, head, rows))
    n = num
    if r:
        art.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r}" fill="none" stroke="{MARK}" stroke-width="0.6"/>')
    elif ref == "J1":
        art.append(f'<rect x="{x - 20.6:.2f}" y="{y - 4.4:.2f}" width="41.2" height="9.0" rx="1.5" fill="none" stroke="{MARK}" stroke-width="0.6"/>')
    elif ref == "J2":
        art.append(f'<rect x="{x - 4.6:.2f}" y="{y - 10.2:.2f}" width="8.2" height="20.4" rx="1.5" fill="none" stroke="{MARK}" stroke-width="0.6"/>')
    elif ref == "D1":
        art.append(f'<rect x="{x - 2.2:.2f}" y="{y - 1.9:.2f}" width="10" height="3.8" rx="1.2" fill="none" stroke="{MARK}" stroke-width="0.6"/>')
    elif ref == "D17":
        x0, x1 = where["D27"][0], where["D26"][0]
        art.append(f'<rect x="{x0 - 2.6:.2f}" y="{y - 2.6:.2f}" width="{x1 - x0 + 5.2:.2f}" height="5.2" rx="1.2" fill="none" stroke="{MARK}" stroke-width="0.6"/>')
        x = x0
    cx, cy = x + dx, y + dy
    dot(cx, cy, 1.9, MARK)
    txt(cx, cy + 0.95, n, 2.7, "white")

PANEL = 67.0                               # mm added on the right for the list
px = vx + vw + 4.5
rows_svg = []


def ptext(x, y, s, size, fill="#1a1a1a", weight="normal"):
    s = str(s).replace("&", "&amp;").replace("<", "&lt;")
    rows_svg.append(f"<text x='{x:.2f}' y='{y:.2f}' {FONT} font-size='{size}' font-weight='{weight}' fill='{fill}'>{s}</text>")


y = vy + 5.6
ptext(px, y, "JLC's preview has to look like this", 2.9, weight="bold")
ptext(px, y + 4.4, "Compare part by part. Never move a part by hand.", 1.95, "#444")
ptext(px, y + 7.2, "Something different? Don't pay, send Claude a screenshot.", 1.95, "#444")
y += 13.2
for n, head, rows in legend:
    rows_svg.append(f'<circle cx="{px + 2:.2f}" cy="{y - 0.8:.2f}" r="1.9" fill="{MARK}"/>')
    rows_svg.append(f"<text x='{px + 2:.2f}' y='{y + 0.15:.2f}' {FONT} font-size='2.7' text-anchor='middle' font-weight='bold' fill='white'>{n}</text>")
    ptext(px + 5.4, y, head, 2.15, weight="bold")
    for i, t in enumerate(rows):
        ptext(px + 5.4, y + 3.1 + 2.75 * i, t, 1.95, "#333")
    y += 4.8 + 2.75 * len(rows)
dnp_r = [m.GetReference() for m in b.GetFootprints() if m.GetReference().startswith("R") and m.GetReference() not in cpl]
ptext(px, y + 0.4, "Also right:", 2.15, weight="bold")
for i, t in enumerate(("Tall parts (pin headers, the two long sockets, J8) look",
                       "pushed outwards. That is only the camera's angle.",
                       f"The print on the board says REV {D.REV}.", "JP2 may be drawn as a double block.",
                       f"J11 and {len(dnp_r)} resistor places stay empty.", "2 or 3 small extra holes: JLC's tooling holes.")):
    ptext(px, y + 3.5 + 2.75 * i, t, 1.95, "#333")
W, H = vw + PANEL, vh
svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vx} {vy} {W} {H}" width="{W * S:.0f}" height="{H * S:.0f}">'
       f'<rect x="{vx}" y="{vy}" width="{W}" height="{H}" fill="white"/>' + inner + "".join(art) + "".join(rows_svg) + "</svg>")
open(out, "w").write(svg)
assert len(dnp_r) == 5, dnp_r
print("wrote", out, f"({len(cpl)} placed parts)")
