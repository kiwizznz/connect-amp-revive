"""Board renders for the README and the project page, in JLC-like colours (green mask, gold pads,
white silkscreen), from the routed board.

    python3 render.py ../kicad/debugboard.kicad_pcb top ../debugboard-revB2-top.png
    python3 render.py ../kicad/debugboard.kicad_pcb bottom ../debugboard-revB2-bottom.png

Each layer is plotted by kicad-cli as a black SVG, recoloured and stacked, then holes are drawn on
top. The PNG needs an SVG rasteriser: rsvg-convert or inkscape if installed, or any command given
in $SVG2PNG with {svg} {png} {w} {h} placeholders (for example a headless browser).
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

import pcbnew

pcb, side, out = sys.argv[1:4]
S = float(sys.argv[4]) if len(sys.argv) > 4 else 12.0       # px per mm
MARGIN = 1.5                                                  # mm around the board edge
top = side == "top"
tmp = tempfile.mkdtemp()
b = pcbnew.LoadBoard(pcb)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
filled = os.path.join(tmp, "filled.kicad_pcb")
pcbnew.SaveBoard(filled, b)
mm = pcbnew.ToMM
COL = {"Cu": "#2e7d4a", "Mask": "#d9b25b", "SilkS": "#f5f5ef"}
bodies, vb = [], None
for kind in ("Cu", "Mask", "SilkS"):
    lay = ("F." if top else "B.") + kind
    f = os.path.join(tmp, kind + ".svg")
    subprocess.run(["kicad-cli", "pcb", "export", "svg", "-o", f, "--layers", lay + ",Edge.Cuts",
                    "--black-and-white", "--page-size-mode", "2", "--exclude-drawing-sheet",
                    "--drill-shape-opt", "0"] + ([] if top else ["--mirror"]) + [filled],
                   check=True, capture_output=True)
    s = open(f).read()
    vb = vb or [float(v) for v in re.search(r'viewBox="([\d.\s]+)"', s).group(1).split()]
    body = s[s.index("</desc>") + 7:s.rindex("</svg>")]
    bodies.append(body.replace("#000000", COL[kind]))
_, _, W, H = vb
pb = b.ComputeBoundingBox(False)              # kicad-cli sizes the page to the whole board's bounding box
px, py = mm(pb.GetX()), mm(pb.GetY())
eb = b.GetBoardEdgesBoundingBox()
ex, ey, ew, eh = mm(eb.GetX()) - px, mm(eb.GetY()) - py, mm(eb.GetWidth()), mm(eb.GetHeight())
if not top:
    ex = W - ex - ew
holes = [(mm(p.GetPosition().x) - px, mm(p.GetPosition().y) - py, mm(min(p.GetDrillSize().x, p.GetDrillSize().y)) / 2)
         for m in b.GetFootprints() for p in m.Pads() if p.GetDrillSize().x > 0]
holes += [(mm(t.GetPosition().x) - px, mm(t.GetPosition().y) - py, mm(t.GetDrillValue()) / 2)
          for t in b.GetTracks() if t.GetClass() == "PCB_VIA"]
circ = "".join(f'<circle cx="{(hx if top else W - hx):.3f}" cy="{hy:.3f}" r="{r:.3f}" fill="#101410"/>'
               for hx, hy, r in holes)
x0, y0, w, h = ex - MARGIN, ey - MARGIN, ew + 2 * MARGIN, eh + 2 * MARGIN
svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0:.3f} {y0:.3f} {w:.3f} {h:.3f}" '
       f'width="{w * S:.0f}" height="{h * S:.0f}">'
       f'<rect x="{x0:.3f}" y="{y0:.3f}" width="{w:.3f}" height="{h:.3f}" fill="#ffffff"/>'
       f'<rect x="{ex:.3f}" y="{ey:.3f}" width="{ew:.3f}" height="{eh:.3f}" rx="0.4" fill="#1d5535"/>'
       + "".join(bodies) + circ + "</svg>")
svgf = os.path.splitext(out)[0] + ".svg" if out.endswith(".svg") else os.path.join(tmp, "board.svg")
open(svgf, "w").write(svg)
if out.endswith(".png"):
    W_, H_ = str(int(w * S)), str(int(h * S))
    if os.environ.get("SVG2PNG"):
        cmd = os.environ["SVG2PNG"].format(svg=svgf, png=out, w=W_, h=H_).split()
    elif shutil.which("rsvg-convert"):
        cmd = ["rsvg-convert", "-w", W_, "-h", H_, "-o", out, svgf]
    elif shutil.which("inkscape"):
        cmd = ["inkscape", svgf, "--export-type=png", f"--export-filename={out}", "-w", W_]
    else:
        raise SystemExit("no SVG rasteriser: install rsvg-convert or inkscape, or set $SVG2PNG")
    subprocess.run(cmd, check=True)
print("wrote", out)
