"""Draws the breadboard rig figures (SVG) into ../ . Run: python3 figures.py"""
import os

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
FONT = "font-family='Helvetica,Arial,sans-serif'"

ROLE = {}
for p in (23, 24, 25): ROLE[p] = "gnd"
for p in (4, 5, 29, 31): ROLE[p] = "ctl"
for p in (1, 2, 3, 6, 11, 13, 17, 18, 21, 22, 30, 32): ROLE[p] = "in"
for p in (12, 14): ROLE[p] = "audio"
for p in (7, 8, 19, 26, 27, 28): ROLE[p] = "power"
for p in (9, 10, 15, 16, 20): ROLE[p] = "skip"

STYLE = {  # fill, text colour, legend
    "gnd":   ("#222222", "#ffffff", "Ground: wire to the breadboard GND rail (3 wires)"),
    "ctl":   ("#e8742a", "#ffffff", "Control: to a transistor collector (4 wires)"),
    "in":    ("#2f6fd6", "#ffffff", "Unknown / status: 22k resistor to an ESP32 input (12 wires)"),
    "audio": ("#8a3fc4", "#ffffff", "Audio: 1k from the DAC module, later (2 wires)"),
    "power": ("#ffffff", "#c62828", "Power rail: DO NOT CONNECT"),
    "skip":  ("#e6e6e6", "#777777", "Not needed: leave empty"),
}
NAME = {7: "5V", 8: "5V", 19: "+14V", 26: "3.3V", 27: "3.3V", 28: "3.3V",
        23: "GND", 24: "GND", 25: "GND", 12: "AUD", 14: "AUD"}


def header_map():
    cw, ch, x0, y0 = 58, 58, 150, 90
    w = x0 + 16 * cw + 40
    s = [f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {w} 560' {FONT}>",
         f"<rect width='{w}' height='560' fill='white'/>",
         f"<text x='20' y='34' font-size='22' font-weight='bold'>The 32-pin header on the MIDDLE board (old CPU board removed)</text>",
         f"<text x='20' y='60' font-size='15' fill='#444'>Columns are counted from the pin 1 end. Each column holds an odd pin and the even pin next to it.</text>"]
    for c in range(16):
        x = x0 + c * cw
        s.append(f"<text x='{x + cw/2}' y='{y0 - 8}' font-size='12' fill='#666' text-anchor='middle'>col {c + 1}</text>")
        for r, pin in enumerate((2 * c + 1, 2 * c + 2)):
            y = y0 + r * ch
            fill, tc, _ = STYLE[ROLE[pin]]
            stroke = "#c62828" if ROLE[pin] == "power" else "#999"
            sw = 3 if ROLE[pin] == "power" else 1
            s.append(f"<rect x='{x+3}' y='{y+3}' width='{cw-6}' height='{ch-6}' rx='6' fill='{fill}' stroke='{stroke}' stroke-width='{sw}'/>")
            s.append(f"<text x='{x + cw/2}' y='{y + 30}' font-size='20' font-weight='bold' fill='{tc}' text-anchor='middle'>{pin}</text>")
            if pin in NAME:
                s.append(f"<text x='{x + cw/2}' y='{y + 47}' font-size='11' fill='{tc}' text-anchor='middle'>{NAME[pin]}</text>")
            if ROLE[pin] == "power":
                s.append(f"<line x1='{x+8}' y1='{y+8}' x2='{x+cw-8}' y2='{y+ch-8}' stroke='#c62828' stroke-width='2' opacity='0.35'/>")
    s.append(f"<text x='{x0-12}' y='{y0+35}' font-size='14' text-anchor='end'>odd row</text>")
    s.append(f"<text x='{x0-12}' y='{y0+ch+35}' font-size='14' text-anchor='end'>even row</text>")
    s.append(f"<text x='{x0}' y='{y0+2*ch+26}' font-size='14' font-weight='bold'>&#8592; pin 1 end</text>")
    s.append(f"<text x='{x0+16*cw}' y='{y0+2*ch+26}' font-size='14' font-weight='bold' text-anchor='end'>pins 31/32 end &#8594;</text>")
    # orientation check highlight: columns 12 and 13
    hx = x0 + 11 * cw
    s.append(f"<rect x='{hx-2}' y='{y0-2}' width='{2*cw+4}' height='{2*ch+4}' fill='none' stroke='#14a35a' stroke-width='3' stroke-dasharray='7 4' rx='8'/>")
    s.append(f"<text x='{hx+cw}' y='{y0+2*ch+46}' font-size='13' fill='#14a35a' text-anchor='middle'>orientation check (step 2)</text>")
    ly = y0 + 2 * ch + 84
    for i, k in enumerate(["gnd", "ctl", "in", "audio", "power", "skip"]):
        fill, tc, label = STYLE[k]
        yy = ly + i * 34
        stroke = "#c62828" if k == "power" else "#999"
        s.append(f"<rect x='40' y='{yy-18}' width='26' height='26' rx='5' fill='{fill}' stroke='{stroke}' stroke-width='{3 if k == 'power' else 1}'/>")
        s.append(f"<text x='80' y='{yy}' font-size='16'>{label}</text>")
    s.append(f"<text x='{w-30}' y='{ly+150}' font-size='13' fill='#666' text-anchor='end'>Same numbers as the old CPU board's socket J15503 and docs/pin-map.md.</text>")
    s.append("</svg>")
    return "\n".join(s)


def circuits():
    W, H = 1100, 760
    s = [f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {W} {H}' {FONT}>",
         f"<rect width='{W}' height='{H}' fill='white'/>"]

    def t(x, y, txt, size=15, anchor="start", bold=False, color="#111"):
        s.append(f"<text x='{x}' y='{y}' font-size='{size}' text-anchor='{anchor}' fill='{color}'"
                 f"{' font-weight=\"bold\"' if bold else ''}>{txt}</text>")

    def line(*pts, color="#111", w=2, dash=None):
        d = " ".join(f"{x},{y}" for x, y in pts)
        s.append(f"<polyline points='{d}' fill='none' stroke='{color}' stroke-width='{w}'"
                 f"{f' stroke-dasharray=\"{dash}\"' if dash else ''}/>")

    def res(x, y, horiz=True, label="", color="#111"):  # 60 px long, centred on (x, y)
        if horiz:
            s.append(f"<rect x='{x-30}' y='{y-9}' width='60' height='18' fill='white' stroke='{color}' stroke-width='2'/>")
            t(x, y - 15, label, 14, "middle", True)
        else:
            s.append(f"<rect x='{x-9}' y='{y-30}' width='18' height='60' fill='white' stroke='{color}' stroke-width='2'/>")
            t(x + 16, y + 5, label, 14, "start", True)

    def gnd(x, y):
        line((x, y), (x, y + 10)); line((x - 14, y + 10), (x + 14, y + 10))
        line((x - 9, y + 15), (x + 9, y + 15)); line((x - 4, y + 20), (x + 4, y + 20))

    def pin(x, y, label, color, anchor="start"):
        s.append(f"<circle cx='{x}' cy='{y}' r='6' fill='{color}'/>")
        t(x + (12 if anchor == "start" else -12), y + 5, label, 15, anchor, True, color)

    def box(x, y, w, h, title):
        s.append(f"<rect x='{x}' y='{y}' width='{w}' height='{h}' rx='10' fill='#fafafa' stroke='#bbb'/>")
        t(x + 14, y + 26, title, 17, bold=True)

    # A: control output
    box(10, 10, 530, 360, "A. Control output, build 4 (J1 pins 4, 5, 29, 31)")
    pin(130, 150, "ESP32 GPIO", "#2f6fd6", "end")
    line((136, 150), (140, 150)); res(170, 150, label="4.7k")
    line((200, 150), (300, 150))
    line((250, 150), (250, 185)); res(250, 215, False, "10k"); line((250, 245), (250, 270)); gnd(250, 270)
    # NPN symbol
    s.append("<circle cx='330' cy='150' r='34' fill='none' stroke='#111' stroke-width='2'/>")
    line((300, 150), (318, 150), w=2); line((318, 128), (318, 172), w=3)
    line((318, 138), (345, 118)); line((345, 118), (345, 80))
    line((318, 162), (345, 182)); line((345, 182), (345, 270)); gnd(345, 270)
    s.append("<polygon points='345,182 333,180 339,171' fill='#111'/>")
    t(374, 150, "BC547", 15, bold=True); t(374, 170, "NPN", 13)
    t(355, 112, "C", 12, color="#666"); t(302, 140, "B", 12, color="#666"); t(355, 200, "E", 12, color="#666")
    line((345, 80), (450, 80)); pin(456, 80, "J1 pin", "#e8742a")
    t(345, 66, "", 12)
    line((420, 80), (420, 58), color="#999", dash="5 4"); t(420, 52, "(amp's own pull-up to 5V)", 12, "middle", color="#888")
    t(30, 322, "GPIO low or not driven = transistor OFF = J1 pin floats high", 13, color="#444")
    t(30, 340, "(safe, the same as having no board plugged in).", 13, color="#444")
    t(30, 358, "GPIO high = transistor ON = J1 pin pulled to ground. The 10k keeps it off at boot.", 13, color="#444")

    # B: input
    box(560, 10, 530, 200, "B. Input, build 12")
    t(574, 50, "J1 pins 1, 2, 3, 6, 11, 13, 17, 18, 21, 22, 30, 32", 14, color="#2f6fd6", bold=True)
    pin(660, 110, "J1 pin", "#2f6fd6", "end"); line((666, 110), (780, 110)); res(810, 110, label="22k"); line((840, 110), (940, 110))
    pin(946, 110, "ESP32 GPIO", "#2f6fd6")
    t(580, 160, "The 22k limits the current if a pin turns out to sit at 5V or 14V,", 13, color="#444")
    t(580, 180, "so the ESP32 can't be damaged. No other parts needed.", 13, color="#444")

    # C: ground
    box(560, 220, 530, 150, "C. Ground, 3 wires")
    pin(740, 290, "J1 pins 23, 24, 25", "#222", "end"); line((746, 290), (850, 290)); pin(856, 290, "GND rail", "#222")
    t(580, 340, "Also wire the ESP32's GND pin to the same rail.", 13, color="#444")
    t(580, 360, "Never connect 7, 8, 19 or 26 to 28: those are power rails.", 13, color="#c62828")

    # D: DAC
    box(10, 390, 1080, 360, "D. Audio, later and optional: PCM5102A module")
    s.append("<rect x='380' y='440' width='240' height='270' rx='6' fill='#5b2a86' opacity='0.12' stroke='#5b2a86' stroke-width='2'/>")
    t(500, 465, "PCM5102A module", 16, "middle", True, "#5b2a86")
    labels_l = [("VIN", "ESP32 5V pin"), ("GND", "GND rail"), ("LCK", "ESP32 LRCK"), ("DIN", "ESP32 DIN"),
                ("BCK", "ESP32 BCK"), ("SCK", "GND rail")]
    for i, (pn, to) in enumerate(labels_l):
        y = 495 + i * 36
        t(392, y + 5, pn, 14, bold=True)
        line((380, y), (230, y)); pin(224, y, to, "#2f6fd6", "end")
    labels_r = [("L out", "1k", "J1 pin 12"), ("AGND", None, "GND rail"), ("R out", "1k", "J1 pin 14")]
    for i, (pn, r, to) in enumerate(labels_r):
        y = 515 + i * 60
        t(608, y + 5, pn, 14, "end", True)
        if r:
            line((620, y), (680, y)); res(710, y, label=r); line((740, y), (820, y))
        else:
            line((620, y), (820, y))
        pin(826, y, to, "#8a3fc4" if r else "#222")
    t(30, 735, "GPIO numbers for BCK / LRCK / DIN: ESP32-S3 = 15 / 16 / 17, classic ESP32 = 26 / 25 / 22. "
      "Check the 4 solder jumpers on the module's back: 1, 2, 4 to L and 3 to H.", 13, color="#444")
    s.append("</svg>")
    return "\n".join(s)


def overview():
    W, H = 1100, 300
    s = [f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {W} {H}' {FONT}>", f"<rect width='{W}' height='{H}' fill='white'/>",
         "<defs><marker id='a' markerWidth='10' markerHeight='10' refX='8' refY='5' orient='auto'>"
         "<path d='M0,0 L10,5 L0,10 z' fill='#555'/></marker></defs>"]

    def blk(x, y, w, h, title, sub, fill):
        s.append(f"<rect x='{x}' y='{y}' width='{w}' height='{h}' rx='12' fill='{fill}' stroke='#888'/>")
        s.append(f"<text x='{x+w/2}' y='{y+32}' font-size='17' font-weight='bold' text-anchor='middle'>{title}</text>")
        for i, l in enumerate(sub):
            s.append(f"<text x='{x+w/2}' y='{y+56+i*20}' font-size='13' text-anchor='middle' fill='#444'>{l}</text>")

    def arrow(x1, y1, x2, y2, label=""):
        s.append(f"<line x1='{x1}' y1='{y1}' x2='{x2}' y2='{y2}' stroke='#555' stroke-width='2.5' marker-end='url(#a)'/>")
        if label:
            s.append(f"<text x='{(x1+x2)/2}' y='{min(y1,y2)-14}' font-size='12' text-anchor='middle' fill='#555'>{label}</text>")

    blk(10, 40, 220, 150, "Amp (in its case)", ["middle board's", "32-pin header, 2.0 mm", "CPU board removed"], "#fff4e5")
    blk(300, 40, 220, 150, "21 jumper wires", ["2.0 mm female on the header", "2.54 mm female on a", "male pin strip"], "#eef3fb")
    blk(590, 40, 220, 150, "Breadboard", ["4 x BC547 + 8 resistors", "12 x 22k", "(PCM5102 later)"], "#eef8ef")
    blk(880, 40, 210, 150, "ESP32 dev board", ["your existing one", "USB to the laptop", "(power + serial log)"], "#f3eefb")
    arrow(232, 115, 296, 115, "header"); arrow(522, 115, 586, 115, "pin strip"); arrow(812, 115, 876, 115, "jumpers")
    s.append("<text x='20' y='240' font-size='14' fill='#c62828' font-weight='bold'>Mains is inside the amp case: plug and unplug every wire with the amp's mains lead pulled out.</text>")
    s.append("<text x='20' y='265' font-size='14' fill='#444'>Speakers off for the mapping run. The breadboard sits outside the case; the jumper wires (17 cm) reach out through the open lid.</text>")
    s.append("</svg>")
    return "\n".join(s)


for name, fn in [("header-map.svg", header_map), ("circuits.svg", circuits), ("overview.svg", overview)]:
    with open(os.path.join(OUT, name), "w") as f:
        f.write(fn())
    print("wrote", name)
