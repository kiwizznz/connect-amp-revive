"""Draws the DAC wiring figures (SVG) into ../dac/ . Run: python3 dac_figures.py

Board: classic ESP32 DevKitC, 38 pins (WROOM-32 / WROOM-32U), USB at the bottom.
DAC: the common purple PCM5102A module (GY-PCM5102).
"""
import os

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dac")
FONT = "font-family='Helvetica,Arial,sans-serif'"

# 38-pin DevKitC, top view, antenna up, USB down. Top to bottom.
LEFT = ["3V3", "EN", "VP 36", "VN 39", "34", "35", "32", "33", "25", "26", "27", "14", "12",
        "GND", "13", "D2", "D3", "CMD", "5V"]
RIGHT = ["GND", "23", "22", "TX", "RX", "21", "GND", "19", "18", "5", "17", "16", "4", "0", "2",
         "15", "D1", "D0", "CLK"]
PROBE_USED = {"VP 36", "VN 39", "34", "35", "32", "33", "27", "14", "13",
              "23", "21", "19", "18", "17", "16", "4"}

C_PWR, C_GND, C_BCK, C_LCK, C_DIN, C_AUD = "#d32f2f", "#222222", "#1e88e5", "#43a047", "#fb8c00", "#8e24aa"


class Svg:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.s = [f"<svg xmlns='http://www.w3.org/2000/svg' width='{w}' height='{h}' viewBox='0 0 {w} {h}' {FONT}>",
                  f"<rect width='{w}' height='{h}' fill='white'/>"]

    def t(self, x, y, txt, size=16, anchor="start", bold=False, color="#111"):
        b = " font-weight='bold'" if bold else ""
        self.s.append(f"<text x='{x}' y='{y}' font-size='{size}' text-anchor='{anchor}' fill='{color}'{b}>{txt}</text>")

    def rect(self, x, y, w, h, fill, stroke="#888", sw=1, rx=6, extra=""):
        self.s.append(f"<rect x='{x}' y='{y}' width='{w}' height='{h}' rx='{rx}' fill='{fill}' stroke='{stroke}' stroke-width='{sw}' {extra}/>")

    def line(self, pts, color="#111", w=4, dash=None):
        d = " ".join(f"{x},{y}" for x, y in pts)
        da = f" stroke-dasharray='{dash}'" if dash else ""
        self.s.append(f"<polyline points='{d}' fill='none' stroke='{color}' stroke-width='{w}' stroke-linejoin='round' stroke-linecap='round'{da}/>")

    def dot(self, x, y, color, r=7):
        self.s.append(f"<circle cx='{x}' cy='{y}' r='{r}' fill='{color}' stroke='white' stroke-width='2'/>")

    def resistor(self, x, y, label="1k", vertical=False):
        if vertical:
            self.rect(x - 10, y - 26, 20, 52, "#e9d8a6", "#8d6e3f", 2, 5)
            for k, c in enumerate(("#6d4c41", "#111", "#d32f2f")):   # brown black red = 1k
                self.rect(x - 10, y - 16 + k * 10, 20, 5, c, c, 0, 0)
            self.t(x + 18, y + 6, label, 15, bold=True)
        else:
            self.rect(x - 26, y - 10, 52, 20, "#e9d8a6", "#8d6e3f", 2, 5)
            for k, c in enumerate(("#6d4c41", "#111", "#d32f2f")):
                self.rect(x - 16 + k * 10, y - 10, 5, 20, c, c, 0, 0)
            self.t(x, y - 16, label, 15, "middle", True)

    def save(self, name):
        os.makedirs(OUT, exist_ok=True)
        with open(os.path.join(OUT, name), "w") as f:
            f.write("\n".join(self.s + ["</svg>"]))


def esp32(g, x, y, highlight):
    """Draw the dev board. Returns {label: (px, py)} for the pin centres (left side first)."""
    pitch, w = 34, 250
    h = pitch * 19 + 150
    g.rect(x, y, w, h, "#1b1b1b", "#000", 2, 10)
    g.rect(x + 55, y + 10, w - 110, 60, "#9e9e9e", "#666", 1, 4)          # antenna end / U.FL
    g.t(x + w / 2, y + 46, "ESP32-WROOM-32U", 14, "middle", True, "#222")
    g.rect(x + w / 2 - 35, y + h - 34, 70, 40, "#cfd8dc", "#607d8b", 2, 4)  # USB
    g.t(x + w / 2, y + h + 24, "USB", 15, "middle", True, "#555")
    g.t(x + w / 2, y - 12, "ESP32 DevKit, top view, USB at the bottom", 15, "middle", True, "#555")
    pos = {}
    for side, labels in (("L", LEFT), ("R", RIGHT)):
        for i, lab in enumerate(labels):
            py = y + 95 + i * pitch
            px = x + 22 if side == "L" else x + w - 22
            key = lab if lab not in pos else f"{lab}#{side}{i}"
            pos.setdefault(lab, (px, py))
            pos[f"{side}:{lab}:{i}"] = (px, py)
            col = highlight.get(lab, None)
            if col:
                g.s.append(f"<circle cx='{px}' cy='{py}' r='11' fill='{col}' stroke='white' stroke-width='2'/>")
            elif lab in PROBE_USED:
                g.s.append(f"<circle cx='{px}' cy='{py}' r='8' fill='#616161' stroke='#9e9e9e'/>")
            else:
                g.s.append(f"<circle cx='{px}' cy='{py}' r='8' fill='#d4af37' stroke='#8a6d00'/>")
            anchor, tx = ("start", px + 18) if side == "L" else ("end", px - 18)
            g.t(tx, py + 5, lab, 14, anchor, bool(col), "#fff" if col else "#bbb")
    return pos


def dac_module(g, x, y, show_out=True):
    """PCM5102A purple module, top view. Returns pin positions."""
    w, h = 300, 330
    g.rect(x, y, w, h, "#6a1b9a", "#4a148c", 2, 10)
    g.t(x + w / 2, y + 40, "PCM5102A module", 18, "middle", True, "#fff")
    g.t(x + w / 2, y + 62, "(purple board, top side)", 13, "middle", False, "#e1bee7")
    g.rect(x + 95, y + 110, 110, 70, "#222", "#000", 1, 3)
    g.t(x + w / 2, y + 150, "PCM5102A", 13, "middle", True, "#ccc")
    if not show_out:
        g.rect(x + w - 10, y + 210, 60, 70, "#111", "#000", 2, 6)      # 3.5 mm jack
        g.t(x + w + 20, y + 300, "3.5 mm jack", 13, "middle", False, "#555")
    pos = {}
    hdr = ["VIN", "GND", "LCK", "DIN", "BCK", "SCK"]
    for i, lab in enumerate(hdr):
        py = y + 100 + i * 36
        px = x + 24
        g.s.append(f"<rect x='{px-9}' y='{py-9}' width='18' height='18' fill='#d4af37' stroke='#8a6d00'/>")
        g.t(px + 18, py + 5, lab, 15, "start", True, "#fff")
        pos[lab] = (px, py)
    if show_out:
        for i, lab in enumerate(["L", "G", "R"]):
            px, py = x + w - 24, y + 120 + i * 90
            g.s.append(f"<circle cx='{px}' cy='{py}' r='9' fill='#d4af37' stroke='#8a6d00'/>")
            g.t(px - 18, py + 6, {"L": "L out", "G": "G (AGND)", "R": "R out"}[lab], 15, "end", True, "#fff")
            pos["OUT_" + lab] = (px, py)
    return pos


def legend(g, x, y, items):
    for i, (c, txt) in enumerate(items):
        g.line([(x, y + i * 30), (x + 40, y + i * 30)], c, 6)
        g.t(x + 52, y + i * 30 + 6, txt, 16)


# ---------------------------------------------------------------- figure 1: jumpers on the back
def fig_jumpers():
    g = Svg(1000, 640)
    g.t(30, 44, "Step 1. Check the 4 solder jumpers on the BACK of the DAC module", 26, bold=True)
    g.t(30, 76, "Do this before wiring anything. If jumper 3 (XSMT) isn't set to H, the DAC stays silent.", 17, color="#444")
    x0, y0 = 60, 120
    g.rect(x0, y0, 580, 440, "#6a1b9a", "#4a148c", 2, 12)
    g.t(x0 + 290, y0 + 40, "Module turned over (back side)", 18, "middle", True, "#fff")
    rows = [("1", "FLT", "L"), ("2", "DEMP", "L"), ("3", "XSMT", "H"), ("4", "FMT", "L")]
    for i, (n, name, want) in enumerate(rows):
        y = y0 + 110 + i * 82
        g.t(x0 + 40, y + 8, f"{n}", 24, "middle", True, "#fff")
        g.t(x0 + 70, y + 8, name, 17, "start", True, "#e1bee7")
        # three pads: H  centre  L
        for k, lab in enumerate(("H", "", "L")):
            px = x0 + 230 + k * 70
            g.rect(px - 22, y - 18, 44, 36, "#d4af37", "#8a6d00", 2, 4)
            if lab:
                g.t(px, y - 26, lab, 15, "middle", True, "#fff")
        a = x0 + 230 + 70
        b = x0 + 230 + (0 if want == "H" else 140)
        g.rect(min(a, b) - 14, y - 9, abs(a - b) + 28, 18, "#cfd8dc", "#78909c", 1, 9)   # solder blob
        g.t(x0 + 440, y + 8, f"bridge to {want}", 17, "start", True, "#ffeb3b" if want == "H" else "#fff")
    tx = 660
    g.t(tx, 150, "What you want:", 20, bold=True)
    for i, line in enumerate([
        "1  FLT   to L",
        "2  DEMP  to L",
        "3  XSMT  to H   (un-mute)",
        "4  FMT   to L   (I2S format)"]):
        g.t(tx, 190 + i * 32, line, 18, color="#d32f2f" if "XSMT" in line else "#111", bold="XSMT" in line)
    for i, line in enumerate([
        "Each jumper is 3 small pads: H, middle, L.",
        "The middle pad is joined to H or L",
        "by a blob of solder.",
        "",
        "Many modules come with these already",
        "bridged. Some come with none bridged:",
        "then add a small blob of solder from",
        "the middle pad to the side shown.",
        "",
        "Pad layout and labels can differ a",
        "little between sellers: go by the",
        "printed H / L marks on your board."]):
        g.t(tx, 350 + i * 22, line, 15, color="#444")
    g.save("dac-1-jumpers.svg")


# ---------------------------------------------------------------- figure 2: ESP32 to DAC
def fig_esp32():
    g = Svg(1300, 1060)
    g.t(30, 44, "Step 2. ESP32 to DAC module: 6 wires", 26, bold=True)
    g.t(30, 76, "Mains unplugged, ESP32 unpowered while you wire. Each coloured pin gets one wire. Go by the printed labels.", 17, color="#444")
    hl = {"5V": C_PWR, "25": C_LCK, "26": C_BCK, "22": C_DIN}
    ep = esp32(g, 330, 120, hl)

    def tag(x, y, txt, color, side):
        w = 9 * len(txt) + 30
        bx = x - w - 30 if side == "L" else x + 30
        g.line([(x, y), (bx + (w if side == "L" else 0), y)], color, 4)
        g.rect(bx, y - 17, w, 34, color, color, 1, 17)
        g.t(bx + w / 2, y + 6, txt, 16, "middle", True, "#fff")

    L = {k.split(":")[1]: v for k, v in ep.items() if k.startswith("L:")}
    R = {k.split(":")[1]: v for k, v in ep.items() if k.startswith("R:")}
    tag(*L["26"], "to DAC  BCK", C_BCK, "L")
    tag(*L["25"], "to DAC  LCK", C_LCK, "L")
    tag(*L["5V"], "to DAC  VIN", C_PWR, "L")
    tag(*R["22"], "to DAC  DIN", C_DIN, "R")
    gpos = [v for k, v in ep.items() if k.startswith("R:GND")][0]
    g.s.append(f"<circle cx='{gpos[0]}' cy='{gpos[1]}' r='11' fill='{C_GND}' stroke='white' stroke-width='2'/>")
    tag(*gpos, "to GND rail", C_GND, "R")
    # DAC module with its own tags
    dp = dac_module(g, 900, 330, show_out=False)
    for lab, txt, c in (("VIN", "ESP32 5V", C_PWR), ("GND", "GND rail", C_GND), ("LCK", "ESP32 25", C_LCK),
                        ("DIN", "ESP32 22", C_DIN), ("BCK", "ESP32 26", C_BCK), ("SCK", "GND rail", C_GND)):
        x, y = dp[lab]
        g.s.append(f"<rect x='{x-10}' y='{y-10}' width='20' height='20' fill='{c}' stroke='white' stroke-width='2'/>")
        w = 9 * len(txt) + 30
        g.line([(x - 10, y), (x - 40, y)], c, 4)
        g.rect(x - 40 - w, y - 15, w, 30, c, c, 1, 15)
        g.t(x - 40 - w / 2, y + 6, txt, 15, "middle", True, "#fff")
    # table
    tx, ty = 900, 760
    g.rect(tx - 20, ty - 40, 360, 270, "#fafafa", "#ccc", 1, 8)
    g.t(tx, ty - 10, "ESP32 pin       DAC pin", 18, bold=True)
    for i, (a_, b_, c) in enumerate([("5V", "VIN", C_PWR), ("GND", "GND", C_GND), ("GND", "SCK", C_GND),
                                      ("26", "BCK", C_BCK), ("25", "LCK", C_LCK), ("22", "DIN", C_DIN)]):
        y = ty + 26 + i * 34
        g.line([(tx, y - 6), (tx + 26, y - 6)], c, 7)
        g.t(tx + 40, y, a_, 18, bold=True)
        g.t(tx + 160, y, b_, 18, bold=True)
    g.t(tx, ty + 250, "GND and SCK both go to the GND rail.", 14, color="#555")
    g.t(30, 1030, "Grey pins are already used by the probe wiring; gold pins are free. "
        "The GND rail is the same one J1 pins 23, 24 and 25 land on.", 15, color="#555")
    g.save("dac-2-esp32-to-dac.svg")


# ---------------------------------------------------------------- figure 3: DAC to the amp header
def fig_amp():
    g = Svg(1200, 780)
    g.t(30, 44, "Step 3. DAC audio out to the amp's 32-pin header (J1): 3 wires, 2 resistors", 26, bold=True)
    g.t(30, 76, "Mains unplugged. Pins 12 and 14 go to the amp's audio inputs, each through a 1k resistor.", 17, color="#444")
    dp = dac_module(g, 60, 120, show_out=True)
    lx = 820
    L, G, R = dp["OUT_L"], dp["OUT_G"], dp["OUT_R"]
    rows = [(L, "J1 pin 12  (audio A, left)", C_AUD, True), (G, "GND rail  (J1 pins 23, 24, 25)", C_GND, False),
            (R, "J1 pin 14  (audio B, right)", C_AUD, True)]
    g.t(lx - 20, L[1] - 40, "Landing strip / GND rail on your breadboard", 15, "start", True, "#555")
    for (p, lab, c, res) in rows:
        y = p[1]
        g.rect(lx - 14, y - 14, 28, 28, "#d4af37", "#8a6d00", 2, 3)
        g.t(lx + 26, y + 6, lab, 17, bold=True)
        if res:
            g.line([p, (560, y)], c, 5); g.resistor(590, y); g.line([(616, y), (lx, y)], c, 5)
        else:
            g.line([p, (lx, y)], c, 5)
        g.dot(*p, c); g.dot(lx, y, c)
    g.t(60, 640, "The L / G / R pads sit next to the jack on most of these modules. If yours has no pads,", 16, color="#444")
    g.t(60, 664, "use a 3.5 mm plug lead instead: tip = L, ring = R, sleeve = G (ground).", 16, color="#444")
    g.t(60, 700, "Which of 12 / 14 is really left gets confirmed by the tone test (tl / tr).", 16, color="#444")
    g.t(60, 724, "Keep the middle board's film capacitors: they block DC, so no capacitor is needed here.", 16, color="#444")
    # mini header map
    hx, hy, cw = 760, 560, 26
    g.t(hx, hy - 12, "Where 12 and 14 are on the header (pin 1 end on the left):", 14, bold=True)
    for c in range(16):
        for r, pin in enumerate((2 * c + 1, 2 * c + 2)):
            x, y = hx + c * cw, hy + r * cw
            fill = C_AUD if pin in (12, 14) else (C_GND if pin in (23, 24, 25) else "#eee")
            g.rect(x, y, cw - 3, cw - 3, fill, "#aaa", 1, 3)
            g.t(x + (cw - 3) / 2, y + 17, pin, 10, "middle", pin in (12, 14, 23, 24, 25),
                "#fff" if pin in (12, 14, 23, 24, 25) else "#777")
    g.t(hx, hy + 2 * cw + 22, "12 = column 6, even row.   14 = column 7, even row.", 14, color="#444")
    g.save("dac-3-dac-to-amp.svg")


# ---------------------------------------------------------------- figure 4: whole picture + checks
def fig_overview():
    g = Svg(1200, 700)
    g.t(30, 44, "Step 4. The whole DAC hookup, and checks before power", 26, bold=True)

    def blk(x, y, w, h, title, sub, fill):
        g.rect(x, y, w, h, fill, "#888", 1, 12)
        g.t(x + w / 2, y + 34, title, 19, "middle", True)
        for i, l in enumerate(sub):
            g.t(x + w / 2, y + 60 + i * 22, l, 14, "middle", False, "#444")

    blk(40, 90, 280, 170, "ESP32 DevKit", ["power: USB (laptop or power bank)", "GPIO26 BCK, 25 LCK, 22 DIN", "5V out to the DAC"], "#e3f2fd")
    blk(460, 90, 280, 170, "PCM5102A module", ["VIN 5V, GND, SCK to GND", "jumpers 1,2,4 = L, 3 = H", "L / G / R line out"], "#f3e5f5")
    blk(880, 90, 280, 170, "Amp: middle board J1", ["pin 12 (via 1k) audio A", "pin 14 (via 1k) audio B", "23/24/25 ground"], "#fff3e0")
    g.line([(320, 150), (460, 150)], C_BCK, 5); g.line([(320, 175), (460, 175)], C_LCK, 5); g.line([(320, 200), (460, 200)], C_DIN, 5)
    g.line([(320, 225), (460, 225)], C_PWR, 5)
    g.t(390, 138, "I2S + 5V", 14, "middle", True, "#555")
    g.line([(740, 160), (880, 160)], C_AUD, 5); g.line([(740, 190), (880, 190)], C_AUD, 5); g.line([(740, 220), (880, 220)], C_GND, 5)
    g.t(810, 148, "audio + ground", 14, "middle", True, "#555")
    checks = [
        ("Before power", [
            "Amp mains lead OUT while wiring. Hands out of the case once it's plugged in.",
            "Back of the DAC: jumpers 1, 2, 4 on L and 3 on H.",
            "Nothing on J1 pins 7, 8 (5V), 19 (+14V) or 26, 27, 28 (3.3V).",
            "DAC VIN goes to the ESP32's 5V pin, NOT to anything on the amp.",
            "Both 1k resistors are in line: never wire the DAC straight onto 12 or 14.",
            "One cheap speaker only, volume expectations low: the test tone is quiet on purpose."]),
        ("Power-up and test (I'll run the commands)", [
            "1. ESP32 on (power bank), then plug in the amp's mains.",
            "2. I check the probe answers and everything is in the safe state.",
            "3. I unmute using what the pin tests showed, then play tl, tr, tb (a quiet 440 Hz tone).",
            "4. You tell me which speaker side you hear. t0 stops it, r releases everything."]),
    ]
    y = 320
    for title, lines in checks:
        g.t(40, y, title, 20, bold=True)
        for i, l in enumerate(lines):
            g.t(60, y + 32 + i * 28, "&#9744;  " + l if title == "Before power" else l, 17, color="#222")
        y += 40 + len(lines) * 28 + 20
    g.save("dac-4-overview-checks.svg")


if __name__ == "__main__":
    fig_jumpers(); fig_esp32(); fig_amp(); fig_overview()
    print("wrote", sorted(os.listdir(OUT)))
