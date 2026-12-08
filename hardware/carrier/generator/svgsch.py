"""Tiny SVG schematic drawing helpers (no dependencies).

Everything sits on a 10 px grid. Symbols follow common IEC/IEEE shapes:
rectangle resistors, plate capacitors, triangle diodes, standard N-MOSFET.
"""

FONT = "font-family='DejaVu Sans, Arial, sans-serif'"
INK = "#1a1a1a"
NET = "#0b5394"      # net labels
NOTE = "#7f6000"     # notes
DNP = "#999999"


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


class Sheet:
    def __init__(self, w=1700, h=1150, title="", sheet="", rev="A"):
        self.w, self.h = w, h
        self.items = []
        self.title, self.sheet, self.rev = title, sheet, rev

    # ---------- primitives ----------
    def add(self, s):
        self.items.append(s)

    def wire(self, *pts, color=INK, w=2, dash=None):
        d = " ".join(f"{x},{y}" for x, y in pts)
        da = f" stroke-dasharray='{dash}'" if dash else ""
        self.add(f"<polyline points='{d}' fill='none' stroke='{color}' stroke-width='{w}'{da}/>")

    def dot(self, x, y):
        self.add(f"<circle cx='{x}' cy='{y}' r='4.5' fill='{INK}'/>")

    def text(self, x, y, s, size=14, anchor="start", weight="normal", color=INK, italic=False):
        st = " font-style='italic'" if italic else ""
        self.add(f"<text x='{x}' y='{y}' {FONT} font-size='{size}' text-anchor='{anchor}' "
                 f"font-weight='{weight}' fill='{color}'{st}>{esc(s)}</text>")

    def lines(self, x, y, rows, size=14, color=INK, gap=None, anchor="start", weight="normal"):
        gap = gap or int(size * 1.35)
        for i, r in enumerate(rows):
            self.text(x, y + i * gap, r, size=size, color=color, anchor=anchor, weight=weight)

    def box(self, x, y, w, h, color=INK, fill="none", dash=None, sw=2, rx=0):
        da = f" stroke-dasharray='{dash}'" if dash else ""
        self.add(f"<rect x='{x}' y='{y}' width='{w}' height='{h}' rx='{rx}' fill='{fill}' "
                 f"stroke='{color}' stroke-width='{sw}'{da}/>")

    def note(self, x, y, rows, w=None, size=13):
        gap = int(size * 1.4)
        w = w or max(len(r) for r in rows) * size * 0.58 + 20
        h = len(rows) * gap + 12
        self.box(x, y, w, h, color=NOTE, fill="#fff8e1", sw=1.2, rx=4)
        self.lines(x + 10, y + gap - 2, rows, size=size, color=NOTE, gap=gap)

    # ---------- symbols ----------
    def resistor(self, x, y, orient="h", ref="", val="", dnp=False, lead=30):
        """Centre (x,y). Returns the two lead ends."""
        c = DNP if dnp else INK
        if orient == "h":
            self.wire((x - lead, y), (x - 20, y), color=c)
            self.wire((x + 20, y), (x + lead, y), color=c)
            self.box(x - 20, y - 7, 40, 14, color=c)
            self.text(x, y - 13, ref, 12, "middle", color=c)
            self.text(x, y + 25, val + (" DNP" if dnp else ""), 12, "middle", color=c)
            return (x - lead, y), (x + lead, y)
        self.wire((x, y - lead), (x, y - 20), color=c)
        self.wire((x, y + 20), (x, y + lead), color=c)
        self.box(x - 7, y - 20, 14, 40, color=c)
        self.text(x + 12, y - 3, ref, 12, color=c)
        self.text(x + 12, y + 13, val + (" DNP" if dnp else ""), 12, color=c)
        return (x, y - lead), (x, y + lead)

    def cap(self, x, y, ref="", val="", polar=False, lead=30):
        """Vertical capacitor centred at (x,y)."""
        self.wire((x, y - lead), (x, y - 5))
        self.wire((x, y + 5), (x, y + lead))
        self.wire((x - 14, y - 5), (x + 14, y - 5), w=3)
        if polar:
            self.add(f"<path d='M{x-14},{y+9} Q{x},{y+1} {x+14},{y+9}' fill='none' stroke='{INK}' stroke-width='3'/>")
            self.text(x - 22, y - 8, "+", 13)
        else:
            self.wire((x - 14, y + 5), (x + 14, y + 5), w=3)
        self.text(x + 18, y - 3, ref, 12)
        self.text(x + 18, y + 13, val, 12)
        return (x, y - lead), (x, y + lead)

    def gnd(self, x, y):
        self.wire((x, y), (x, y + 10))
        self.wire((x - 12, y + 10), (x + 12, y + 10))
        self.wire((x - 7, y + 15), (x + 7, y + 15))
        self.wire((x - 3, y + 20), (x + 3, y + 20))

    def pwr(self, x, y, name):
        self.wire((x, y), (x, y - 12))
        self.wire((x - 10, y - 12), (x + 10, y - 12), w=2.5)
        self.text(x, y - 18, name, 12, "middle", weight="bold")

    def netlabel(self, x, y, name, side="right", color=NET):
        """Label attached at wire end (x,y), body extends to `side`."""
        w = len(name) * 8.7 + 20
        if side == "right":
            pts = f"{x},{y} {x+8},{y-10} {x+w},{y-10} {x+w},{y+10} {x+8},{y+10}"
            tx = x + 12
            anc = "start"
        else:
            pts = f"{x},{y} {x-8},{y-10} {x-w},{y-10} {x-w},{y+10} {x-8},{y+10}"
            tx = x - 12
            anc = "end"
        self.add(f"<polygon points='{pts}' fill='#eef4fb' stroke='{color}' stroke-width='1.5'/>")
        self.text(tx, y + 5, name, 12, anc, color=color, weight="bold")

    def nc(self, x, y):
        self.wire((x - 6, y - 6), (x + 6, y + 6), color="#c00000")
        self.wire((x - 6, y + 6), (x + 6, y - 6), color="#c00000")

    def diode(self, x, y, ref="", val="", kind="std", orient="h", lead=30):
        """Horizontal: anode left, cathode right. Vertical: anode bottom, cathode top."""
        if orient == "h":
            self.wire((x - lead, y), (x - 10, y))
            self.wire((x + 10, y), (x + lead, y))
            self.add(f"<polygon points='{x-10},{y-11} {x-10},{y+11} {x+10},{y}' fill='{INK}'/>")
            self.wire((x + 10, y - 11), (x + 10, y + 11), w=2.5)
            if kind == "schottky":
                self.wire((x + 10, y - 11), (x + 15, y - 11), (x + 15, y - 7))
                self.wire((x + 10, y + 11), (x + 5, y + 11), (x + 5, y + 7))
            self.text(x, y - 18, ref, 12, "middle")
            self.text(x, y + 28, val, 12, "middle")
            return (x - lead, y), (x + lead, y)
        self.wire((x, y + lead), (x, y + 10))
        self.wire((x, y - 10), (x, y - lead))
        self.add(f"<polygon points='{x-11},{y+10} {x+11},{y+10} {x},{y-10}' fill='{INK}'/>")
        self.wire((x - 11, y - 10), (x + 11, y - 10), w=2.5)
        if kind == "tvs":
            self.wire((x - 11, y - 10), (x - 11, y - 15))
            self.wire((x + 11, y - 10), (x + 11, y - 5))
        self.text(x + 18, y - 2, ref, 12)
        self.text(x + 18, y + 14, val, 12)
        return (x, y + lead), (x, y - lead)

    def fuse(self, x, y, ref="", val="", lead=30):
        self.wire((x - lead, y), (x + lead, y))
        self.box(x - 20, y - 8, 40, 16, fill="white")
        self.wire((x - 20, y), (x + 20, y))
        self.text(x, y - 14, ref, 12, "middle")
        self.text(x, y + 26, val, 12, "middle")
        return (x - lead, y), (x + lead, y)

    def nmos(self, x, y, ref="", val=""):
        """N-MOSFET, channel line at x. Gate pin at (x-40,y), drain (x+20,y-40), source (x+20,y+40)."""
        self.wire((x - 40, y), (x - 10, y))                     # gate lead
        self.wire((x - 10, y - 18), (x - 10, y + 18), w=2.5)    # gate plate
        for dy in (-15, 0, 15):
            self.wire((x, y + dy - 6), (x, y + dy + 6), w=2.5)  # channel segments
        self.wire((x, y - 15), (x + 20, y - 15), (x + 20, y - 40))   # drain
        self.wire((x, y + 15), (x + 20, y + 15), (x + 20, y + 40))   # source
        self.wire((x, y), (x + 20, y), (x + 20, y + 15))             # body to source
        self.add(f"<polygon points='{x},{y} {x+9},{y-5} {x+9},{y+5}' fill='{INK}'/>")  # arrow in
        self.text(x + 28, y - 4, ref, 12)
        self.text(x + 28, y + 12, val, 12)
        return (x - 40, y), (x + 20, y - 40), (x + 20, y + 40)

    def block(self, x, y, w, title, left=(), right=(), pitch=20, top=30, sub="", fill="#fafafa"):
        """Rectangular part. left/right: lists of (name, pinnum) or None for a gap.
        Returns {name: (x, y)} of pin stub ends (stub length 20)."""
        n = max(len(left), len(right))
        h = top + n * pitch + 10
        self.box(x, y, w, h, fill=fill, sw=2.2)
        self.text(x + w / 2, y - 10 if not sub else y - 26, title, 14, "middle", "bold")
        if sub:
            self.text(x + w / 2, y - 9, sub, 12, "middle")
        pins = {}
        for i, p in enumerate(left):
            if not p:
                continue
            name, num = p
            py = y + top + i * pitch
            self.wire((x - 20, py), (x, py))
            self.text(x + 6, py + 4, name, 12)
            self.text(x - 4, py - 4, num, 10, "end", color="#555")
            pins[name] = (x - 20, py)
        for i, p in enumerate(right):
            if not p:
                continue
            name, num = p
            py = y + top + i * pitch
            self.wire((x + w, py), (x + w + 20, py))
            self.text(x + w - 6, py + 4, name, 12, "end")
            self.text(x + w + 4, py - 4, num, 10, color="#555")
            pins[name] = (x + w + 20, py)
        return pins

    # ---------- page ----------
    def frame(self):
        W, H = self.w, self.h
        self.box(10, 10, W - 20, H - 20, sw=1.5)
        bx, by = W - 560, H - 100
        self.box(bx, by, 550, 90, sw=1.5, fill="white")
        self.wire((bx, by + 30), (bx + 550, by + 30), w=1)
        self.wire((bx, by + 60), (bx + 550, by + 60), w=1)
        self.text(bx + 10, by + 21, "connect-amp-revive  ·  ESP32 carrier board", 14, weight="bold")
        self.text(bx + 10, by + 51, self.title, 14)
        self.text(bx + 540, by + 51, f"Sheet {self.sheet}", 13, "end")
        self.text(bx + 10, by + 81, f"Rev {self.rev}  ·  2026-12-08  ·  DRAFT for review  ·  CERN-OHL-S-2.0", 12)

    def svg(self):
        self.frame()
        body = "\n".join(self.items)
        return (f"<svg xmlns='http://www.w3.org/2000/svg' width='{self.w}' height='{self.h}' "
                f"viewBox='0 0 {self.w} {self.h}'><rect width='100%' height='100%' fill='white'/>\n{body}\n</svg>")
