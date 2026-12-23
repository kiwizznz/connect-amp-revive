"""Picture of the 32-way amp cable: which hole gets a wire, and how the two plugs are laid out to fill them.

    python3 cable_diagram.py ../debugboard-revB2-cable.svg

Plain SVG, no dependencies. The holes come from design.J1: a pin that is "nc" there stays empty in the cable.

Geometry: both headers, seen with their pins pointing at you and the key slot (amp) or the printed key (J1) at the
bottom, have pin 1 at the bottom left, 2 above it, 31 at the bottom right. A plug seen from its wire side with the
key at the bottom is that same view, so hole n sits where pin n is, on both plugs. Tip the plug over (left stays
left) and you look at its front, the side that goes on the pins, with the key on top: 1 is then at the top left.
That is the side a meter probe reaches, so it gets its own drawing.
"""
import sys

import design as D
import svgsch

RED, GREEN, BLUE, BLACK, GREY = "#c00000", "#1e8e3e", "#0b5394", "#222222", "#7a7a7a"
KIND = {"pwr": (RED, "amp 5 V"), "gnd": (BLACK, "ground"), "agnd": (GREY, "amp ground"), "sig": (BLUE, "signals")}
AUDIO = {n for n, (_, name, _) in D.J1.items() if name.startswith("AUDIO")}
EMPTY = sorted(n for n, (kind, *_) in D.J1.items() if kind == "nc")
WIRED = sorted(set(D.J1) - set(EMPTY))
P, HOLE, ROW = 48, 38, 50            # column pitch, hole size and row pitch on the picture
PW, PH = 16 * P + 24, 2 * ROW + 24   # the plug


def colour(n):
    kind, name, _ = D.J1[n]
    if n in AUDIO:
        return GREEN
    if kind == "pol":
        kind = "pwr" if name == "+5V" else "gnd"
    return KIND[kind][0]


def hole_xy(x, y, n):
    """Centre of hole n in a plug whose top left corner is (x, y): odd numbers along the bottom (key side)."""
    col = (n - 1) // 2
    return x + 12 + P * col + P / 2, y + 12 + ROW / 2 + (ROW if n % 2 else 0)


def hole_xy_front(x, y, n):
    """The same plug from the front with its key on top: odd numbers along the top (key side)."""
    cx, _ = hole_xy(x, y, n)
    return cx, y + 12 + ROW / 2 + (0 if n % 2 else ROW)


def holes(s, x, y, where):
    for n in range(1, 33):
        cx, cy = where(x, y, n)
        if n in EMPTY:
            s.box(cx - HOLE / 2, cy - HOLE / 2, HOLE, HOLE, color="#999", fill="white", dash="4,3", sw=1.5, rx=4)
            s.wire((cx - 13, cy - 13), (cx + 13, cy + 13), color="#ccc", w=2)
            s.wire((cx - 13, cy + 13), (cx + 13, cy - 13), color="#ccc", w=2)
            s.text(cx, cy + 6, n, 16, "middle", color="#777")
        else:
            s.box(cx - HOLE / 2, cy - HOLE / 2, HOLE, HOLE, color=colour(n), fill=colour(n), sw=1.5, rx=4)
            s.text(cx, cy + 6, n, 17, "middle", "bold", color="white")


def plug(s, x, y, title, sub):
    s.text(x + PW / 2, y - 46, title, 19, "middle", "bold")
    s.text(x + PW / 2, y - 20, sub, 14, "middle", color="#555")
    kx = x + PW / 2 - 43
    s.box(x, y, PW, PH, fill="#efe7d6", sw=3, rx=4)
    s.box(kx, y + PH - 1.5, 86, 24, fill="#efe7d6", sw=3)
    s.text(x + PW / 2, y + PH + 17, "KEY", 14, "middle", "bold")
    holes(s, x, y, hole_xy)


def plug_front(s, x, y, title, sub):
    s.text(x, y - 66, title, 19, weight="bold")
    s.text(x, y - 40, sub, 15, color="#555")
    s.box(x, y, PW, PH, fill="#efe7d6", sw=3, rx=4)
    s.box(x + PW / 2 - 43, y - 22.5, 86, 24, fill="#efe7d6", sw=3)
    s.text(x + PW / 2, y - 4, "KEY", 14, "middle", "bold")
    holes(s, x, y, hole_xy_front)


class Picture(svgsch.Sheet):
    def frame(self):                 # a border only: this is a how-to picture, not a schematic sheet
        self.box(10, 10, self.w - 20, self.h - 20, color="#999", sw=1.5)


def curve(s, a, b, dip, color):
    (x1, y1), (x2, y2) = a, b
    s.add(f"<path d='M{x1},{y1} C{x1},{y1 + dip} {x2},{y2 + dip} {x2},{y2}' fill='none' stroke='{color}' "
          "stroke-width='5' stroke-linecap='round' opacity='0.75'/>")


def build():
    s = Picture(w=1800, h=1390)
    s.text(40, 52, f"Amp cable for the debug board: {len(WIRED)} wires, the same hole number in both plugs", 26, weight="bold")
    s.text(40, 84, "Lay the two plugs side by side, wire side towards you, key at the bottom. "
                   "That is how they are drawn here.", 17, color="#555")
    ya, xa, xb = 190, 60, 1800 - 60 - PW
    plug(s, xa, ya, "Plug A: goes on the amp's header", "middle board, 32 pins; the key goes into the slot")
    plug(s, xb, ya, "Plug B: goes on J1", "debug board; the key points to the board edge")
    # two example wires
    for n, dip in ((1, 250), (31, 150)):
        (x1, y1), (x2, y2) = hole_xy(xa, ya, n), hole_xy(xb, ya, n)
        curve(s, (x1, y1 + HOLE / 2), (x2, y2 + HOLE / 2), dip, colour(n))
    s.text(540, ya + PH + 198, "hole 1 to hole 1", 16, "middle", "bold", color=BLUE)
    s.text(1260, ya + PH + 122, "hole 31 to hole 31", 16, "middle", "bold", color=BLUE)
    s.text(1260, ya + PH + 160, "And so on for every wire: the same place in both plugs, never mirrored.", 16, "middle", color="#333")

    y = 545
    s.box(60, y, 820, 132, color="#c00000", fill="#fff5f5", sw=2, rx=8)
    s.text(80, y + 34, f"Leave these {len(EMPTY)} holes empty in both plugs", 19, weight="bold", color="#c00000")
    s.text(80, y + 70, "   ".join(str(n) for n in EMPTY), 24, weight="bold")
    s.lines(80, y + 98, ["The amp's 14 V (19) and 3.3 V (26-28) are there. The board doesn't need them,",
                         "and a wire in one of these holes could short them if the plug ever sits wrong."], 15, gap=20)
    for i, (c, t) in enumerate(((RED, "amp 5 V: 7, 8"), (BLACK, "ground: 23, 24, 25"), (GREY, "amp ground: 15, 16"),
                                (GREEN, "audio: 12 right, 14 left"), (BLUE, "signals: the other 16"))):
        yy = y + 170 + i * 30
        s.box(80, yy - 17, 24, 24, color=c, fill=c, rx=4)
        s.text(118, yy + 2, t, 16)

    s.box(60, 865, 820, 190, color="#888", sw=1.5, rx=8)
    s.text(80, 895, "Parts", 18, weight="bold")
    s.lines(80, 924, [f"{len(WIRED)} leads: Molex 79758-1096 (0797581096), 300 mm, a crimped contact on both ends",
                      "2 plugs: Molex 51110-3251 (0511103251), 32-way housing with centre key",
                      "Buy 35 leads and 3 plugs, so a slip doesn't stop you. No crimping, no soldering.",
                      "Before you buy: check the amp's header with a 4.8 mm wide strip of plastic (see the README).",
                      "Before you fill a plug: push it empty into the amp's header. It has to go all the way in."], 15, gap=26)

    # how plug B sits on the board
    bx, by, bw, bh, k = 930, 545, 810, 260, 16.0      # k = px per mm
    s.box(bx, by, bw, bh, color="#1d5535", fill="#2e7d4a", sw=2, rx=6)
    s.text(bx + 20, by + 34, "Plug B on the debug board, seen from above", 18, weight="bold", color="white")
    cx, cy = bx + bw / 2, by + 135
    w2, h2 = 32.7 * k / 2, 5.3 * k / 2
    kw, kh = 1.8 * k, 0.8 * k
    pts = [(-w2, -h2), (w2, -h2), (w2, h2), (kw, h2), (kw, h2 + kh), (-kw, h2 + kh), (-kw, h2), (-w2, h2), (-w2, -h2)]
    s.wire(*[(cx + a, cy + b) for a, b in pts], color="white", w=3)
    for c in range(16):
        for r in range(2):
            s.box(cx + (2 * c - 15) * k - 5, cy + (1 if r else -1) * k - 5, 10, 10, color="#7a5c14", fill="#d9b25b", sw=1.5)
    for (a, b, t, anc) in ((-w2 - 12, 1.0, "1", "end"), (-w2 - 12, -1.0, "2", "end"), (w2 + 12, 1.0, "31", "start"),
                           (w2 + 12, -1.0, "32", "start")):
        s.text(cx + a, cy + b * k + 6, t, 17, anc, "bold", color="white")
    s.text(cx, cy + h2 + kh + 24, "KEY", 15, "middle", "bold", color="white")
    s.text(cx, by + bh - 14, "board edge", 14, "middle", color="white")
    s.wire((bx + 6, by + bh - 5), (bx + bw - 6, by + bh - 5), color="white", w=2, dash="10,8")
    s.lines(930, 836, ["The plug sits inside the printed box with its key over the printed tab, and no pin is left outside it.",
                       "J1 has no walls to guide it: check it, then fix it with hot glue and leave it on.",
                       "From then on unplug only plug A, at the amp."], 15, gap=24)
    s.box(930, 905, 810, 150, color="#888", sw=1.5, rx=8)
    s.text(950, 935, "Filling the plugs", 18, weight="bold")
    s.lines(950, 963, ["All leads are black, so do one lead at a time: hole 1 of plug A, hole 1 of plug B, then the next number.",
                       "Push each contact in from the wire side until it clicks, then tug it. Expect the upper row to want it",
                       "turned half a turn from the lower row. Ignore any 1 moulded on the plug: go by this picture.",
                       "Wrong hole? Press the contact's small metal tongue in with a needle and pull the lead out."], 15, gap=23)

    # the test view: the side that a probe can reach
    s.wire((40, 1090), (1760, 1090), color="#bbb", w=1.5)
    plug_front(s, 60, 1216, "To test the cable, look at the FRONT of plug A, key on top",
               "The front is the side that goes on the pins. Seen from there, hole 1 is at the top left.")
    s.text(930, 1150, "Test before the cable goes near the amp", 18, weight="bold")
    s.lines(930, 1178, ["Plug B on J1, nothing powered, no jumpers, meter on beep. To reach into a hole of plug A, push a",
                        "resistor's leg (about 0.5 mm) into it and touch the leg with one probe. The other probe goes on:",
                        "1-6, 11-14, 17, 18, 21, 22, 29-32: the J4 pin with the same number (printed above it).",
                        "7: the round pad AMP5V.  23 and 24: a GND pad.  15 and 16: JP2's left pin.",
                        "No beep between a hole and its neighbours, except 15 with 16 and 23 with 24.",
                        "8 and 25: only on diode (on beep the UT61E lights the wrong LED). Red probe in 8, black in 25:",
                        "the white OK LED glows faintly. Swapped, the red REV LED does."], 15, gap=26)
    s.text(1740, 1371, f"connect-amp-revive, debug board rev {D.REV}, {D.DATE}", 12, "end", color="#777")
    return s


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else f"../{D.FILES}-cable.svg"
    open(out, "w").write(build().svg())
    print("wrote", out, f"({len(WIRED)} wires, empty: {EMPTY})")
