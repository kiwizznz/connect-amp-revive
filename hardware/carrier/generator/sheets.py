"""Draws the carrier schematic (5 sheets) and the block diagram as SVG.

Run:  python3 sheets.py <outdir>
"""
import os
import sys

from svgsch import Sheet, NOTE
from design import (J1, PULLUP_3V3, OUTPUTS, INPUTS, PANEL,
                    LVC244, gpio_nets, check)
DEVKIT_J1 = DEVKIT_J3 = []   # the old per-sheet drawings below are no longer written (see main)

check()
NETS = gpio_nets()


# ------------------------------------------------------------------ sheet 1
def sheet_power():
    s = Sheet(title="Interconnect J1 and 5V input", sheet="1 / 5")
    s.text(40, 50, "1. Interconnect J1 (to middle board) and 5V input", 22, weight="bold")
    right = []
    for p in range(1, 33):
        kind, _ = J1[p]
        nm = {"pwr": "+5V", "gnd": "GND", "nc": "n.c.", "audio": "audio",
              "out": "control out", "in": "status in"}[kind]
        right.append((nm, str(p)))
    pins = s.block(160, 110, 150, "J1", right=right, pitch=27, top=25,
                   sub="2x16 2.0 mm socket, bottom side")
    for p in range(1, 33):
        kind, desc = J1[p]
        x, y = pins_y(pins, right, p)
        if kind == "pwr":
            s.wire((x, y), (x + 20, y)); s.netlabel(x + 20, y, "+5V_HDR")
        elif kind == "gnd":
            s.wire((x, y), (x + 20, y)); s.netlabel(x + 20, y, "GND")
        elif kind == "nc":
            s.nc(x, y)
            s.text(x + 16, y + 4, desc, 11, color="#c00000")
            continue
        elif kind == "audio":
            s.wire((x, y), (x + 20, y)); s.netlabel(x + 20, y, "AUDIO_A" if p == 12 else "AUDIO_B")
        elif kind == "out":
            s.wire((x, y), (x + 20, y)); s.netlabel(x + 20, y, f"OUT_P{p}")
        else:
            s.wire((x, y), (x + 20, y)); s.netlabel(x + 20, y, f"IN_P{p}")
        s.text(x + 135, y + 4, desc, 11, color="#444")

    # 5V input path
    X0, Y0 = 900, 200
    s.text(X0 - 20, Y0 - 70, "5V input path", 16, weight="bold")
    s.netlabel(X0, Y0, "+5V_HDR", side="left")
    a, b = s.fuse(X0 + 50, Y0, "F1", "PTC 1.1A hold")
    s.wire((X0, Y0), a)
    nodeA = (b[0] + 40, Y0)
    s.wire(b, nodeA); s.dot(*nodeA)
    # TVS from node A to GND
    s.wire(nodeA, (nodeA[0], Y0 + 30))
    an, ca = s.diode(nodeA[0], Y0 + 60, "D2", "SMAJ5.0A", kind="tvs")
    s.gnd(nodeA[0], Y0 + 90)
    # Schottky
    d1a, d1k = s.diode(nodeA[0] + 70, Y0, "D1", "SS34 Schottky", kind="schottky")
    s.wire(nodeA, d1a)
    nodeB = (d1k[0] + 50, Y0)
    s.wire(d1k, nodeB); s.dot(*nodeB)
    # bulk + ceramic
    s.wire(nodeB, (nodeB[0], Y0 + 30))
    s.cap(nodeB[0], Y0 + 60, "C1", "100uF 10V", polar=True); s.gnd(nodeB[0], Y0 + 90)
    s.wire(nodeB, (nodeB[0] + 90, Y0)); s.dot(nodeB[0] + 90, Y0)
    s.wire((nodeB[0] + 90, Y0), (nodeB[0] + 90, Y0 + 30))
    s.cap(nodeB[0] + 90, Y0 + 60, "C2", "100nF"); s.gnd(nodeB[0] + 90, Y0 + 90)
    s.wire((nodeB[0] + 90, Y0), (nodeB[0] + 160, Y0))
    s.netlabel(nodeB[0] + 160, Y0, "+5V")
    s.note(X0 - 20, Y0 + 150, [
        "+5V feeds U1 (DevKit 5V pin -> its own 3.3V LDO) and U2 (DAC VIN).",
        "+3V3 comes out of U1's 3V3 pin and feeds U3/U4 and the pull-ups.",
        "D1 stops USB power on the DevKit back-feeding the amp's 5V rail",
        "when the carrier is on the bench. Drop is ~0.4 V; the DevKit LDO",
        "still has headroom at ~4.5 V in.",
        "F1 + D2: a short or a spike on the carrier can't take down the",
        "amp's 5V rail, and vice versa.",
    ], w=560)

    s.text(X0 - 20, 580, "Ground", 16, weight="bold")
    s.note(X0 - 20, 595, [
        "All eight ground pins (9, 10, 15, 16, 20, 23, 24, 25) join one GND",
        "pour. The old CPU board ties them together (0.1 ohm, check 22).",
        "Audio ground (DAC AGND) joins the same pour right at J1 pins 23-25.",
    ], w=560)
    s.text(X0 - 20, 720, "Do not connect", 16, weight="bold", color="#c00000")
    s.note(X0 - 20, 735, [
        "19: +14VA rail for the old board's op-amps. Not needed.",
        "26-28: the amp board's own 3.3V rail. U1 makes its own 3.3V;",
        "tying two regulators together is asking for trouble.",
        "Pads stay on the board so a bodge wire is possible later.",
    ], w=560)
    return s


def pins_y(pins, lst, p):
    name = lst[p - 1][0]
    # names repeat, so compute directly from geometry stored by block()
    return pins_by_index[p]


pins_by_index = {}


def _patch_block():
    """Wrap Sheet.block so we can look up stubs by row index (pin names repeat on J1)."""
    orig = Sheet.block

    def block(self, x, y, w, title, left=(), right=(), pitch=20, top=30, sub="", fill="#fafafa"):
        res = orig(self, x, y, w, title, left, right, pitch, top, sub, fill)
        pins_by_index.clear()
        for i, p in enumerate(right):
            if p:
                pins_by_index[i + 1] = (x + w + 20, y + top + i * pitch)
        for i, p in enumerate(left):
            if p:
                pins_by_index[-(i + 1)] = (x - 20, y + top + i * pitch)
        return res
    Sheet.block = block


_patch_block()


# ------------------------------------------------------------------ sheet 2
def sheet_mcu():
    s = Sheet(title="ESP32-S3 module and audio DAC", sheet="2 / 5")
    s.text(40, 50, "2. ESP32-S3 DevKitC-1 (U1) and PCM5102A DAC module (U2)", 22, weight="bold")

    def label_for(name):
        if name == "3V3":
            return "+3V3"
        if name == "5V":
            return "+5V"
        if name == "GND":
            return "GND"
        if name.startswith("GPIO"):
            return NETS.get(int(name[4:]))
        return None

    left = [(n, f"J1-{i+1}") for i, n in enumerate(DEVKIT_J1)]
    right = [(n, f"J3-{i+1}") for i, n in enumerate(DEVKIT_J3)]
    s.block(330, 140, 230, "U1  ESP32-S3-DevKitC-1U-N8R2", left=left, right=right, pitch=32,
            top=26, sub="module on 2x22 female headers, top side")
    idx = dict(pins_by_index)
    for i, n in enumerate(DEVKIT_J1):
        x, y = idx[-(i + 1)]
        lab = label_for(n)
        if lab:
            s.wire((x, y), (x - 20, y)); s.netlabel(x - 20, y, lab, side="left")
        else:
            s.nc(x, y)
    for i, n in enumerate(DEVKIT_J3):
        x, y = idx[i + 1]
        lab = label_for(n)
        if lab:
            s.wire((x, y), (x + 20, y)); s.netlabel(x + 20, y, lab)
        else:
            s.nc(x, y)
            extra = {"GPIO43": "UART0 TX (console)", "GPIO44": "UART0 RX (console)",
                     "GPIO0": "BOOT strap", "GPIO45": "strap (VDD_SPI)",
                     "GPIO19": "native USB D-", "GPIO20": "native USB D+"}.get(n)
            if extra:
                s.text(x + 14, y + 4, extra, 11, color="#888")
    s.text(130, 935, "GPIO46: spare.  RST: DevKit EN button only.", 12, color="#888")

    s.note(40, 960, [
        "Use a DevKitC-1 with N8R2 or N8 (quad or no PSRAM). Octal-PSRAM boards (R8, R16)",
        "take GPIO35-37, which the front panel uses. The -1U version has a u.FL antenna",
        "socket, which a metal case needs. Header pinout is from Espressif's v1.1 board:",
        "check it against the silkscreen before layout. The RGB LED sits on GPIO38 (v1.1)",
        "or GPIO48 (v1.0); both are front-panel lines here, so it may flicker. Harmless.",
    ], w=760)

    # DAC module
    X, Y = 1120, 200
    left = [("VIN", "1"), ("GND", "2"), ("LCK", "3"), ("DIN", "4"), ("BCK", "5"), ("SCK", "6")]
    right = [("L", ""), ("AGND", ""), ("R", "")]
    s.block(X, Y, 150, "U2  PCM5102A module", left=left, right=right, pitch=30, top=26,
            sub="GY-PCM5102 style breakout")
    idx = dict(pins_by_index)
    for i, lab in enumerate(["+5V", "GND", "I2S_LRCK", "I2S_DIN", "I2S_BCK", None]):
        x, y = idx[-(i + 1)]
        if lab:
            s.wire((x, y), (x - 20, y)); s.netlabel(x - 20, y, lab, side="left")
        else:
            s.wire((x, y), (x - 30, y)); s.text(x - 34, y + 4, "GND (no MCLK)", 11, "end")
    # outputs
    for row, (ref, refpd, net, jpin) in ((1, ("R1", "R3", "AUDIO_A", 12)), (3, ("R2", "R4", "AUDIO_B", 14))):
        x, y = idx[row]
        yy = y if row == 1 else y + 100
        if row == 3:
            s.wire((x, y), (x + 10, y), (x + 10, yy), (x + 20, yy))
            x = x + 20
        a, b = s.resistor(x + 40, yy, "h", ref, "1k")
        s.wire((x, yy), a)
        n = (b[0] + 30, yy)
        s.wire(b, n); s.dot(*n)
        s.wire(n, (n[0], yy + 20))
        s.resistor(n[0], yy + 50, "v", refpd, "1k", dnp=True)
        s.gnd(n[0], yy + 80)
        s.wire(n, (n[0] + 40, yy))
        s.netlabel(n[0] + 40, yy, f"{net}")
        s.text(n[0] + 40, yy + 26, f"to J1 pin {jpin}", 11, color="#555")
    x, y = idx[2]
    s.wire((x, y), (x + 10, y)); s.text(x + 14, y + 4, "GND", 11)

    s.note(1000, 600, [
        "Module solder jumpers: FLT=L, DEMP=L, XSMT=H (unmuted),",
        "FMT=L (I2S). Its on-board LDOs make the DAC's 3.3V and 1.8V,",
        "so VIN takes the 5V rail.",
        "PCM5102A full scale is 2.1 Vrms, about 6 dB hotter than the",
        "old AK4626A. Firmware caps volume at -6 dB. Fitting R3/R4 (1k)",
        "as well makes a fixed -6 dB pad (load stays 2k, within spec).",
        "AGND joins the ground pour right at J1 pins 23-25.",
        "The middle board's film caps block DC, and the TC2001 biases",
        "its own inputs (~2.4 V), so no coupling caps here.",
        "Which of 12/14 is left vs right isn't known: swap in firmware.",
    ], w=560)
    return s


# ------------------------------------------------------------------ sheet 3
def sheet_outputs():
    s = Sheet(title="Control outputs (open-drain)", sheet="3 / 5")
    s.text(40, 50, "3. Control outputs: four identical open-drain drivers", 22, weight="bold")
    for i, (pin, g, q, rg, rpd, rpu) in enumerate(OUTPUTS):
        X = 150 + i * 390
        Y = 420
        s.netlabel(X, Y, f"CTL_P{pin}", side="left")
        s.text(X - 70, Y + 30, f"GPIO{g}", 12, "middle", color="#555")
        a, b = s.resistor(X + 50, Y, "h", rg, "100R")
        s.wire((X, Y), a)
        node = (b[0] + 30, Y)
        s.wire(b, node); s.dot(*node)
        s.wire(node, (node[0], Y + 30))
        s.resistor(node[0], Y + 60, "v", rpd, "100k"); s.gnd(node[0], Y + 90)
        g_, d, src = s.nmos(node[0] + 80, Y, q, "2N7002")
        s.wire(node, g_)
        s.gnd(src[0], src[1])
        # drain node
        dn = (d[0], d[1] - 40)
        s.wire(d, dn); s.dot(*dn)
        # DNP pull-up
        s.wire(dn, (dn[0], dn[1] - 30))
        s.resistor(dn[0], dn[1] - 60, "v", rpu, "10k", dnp=True)
        s.pwr(dn[0], dn[1] - 90, "+5V")
        s.wire(dn, (dn[0] + 40, dn[1]))
        s.netlabel(dn[0] + 40, dn[1], f"OUT_P{pin}")
        s.text(dn[0] + 40, dn[1] + 28, f"to J1 pin {pin}", 11, color="#555")
    guesses = {4: "amp mute or amp power", 5: "amp power or amp mute",
               29: "36V enable or PSU reset", 31: "PSU reset or 36V enable"}
    for i, (pin, *_r) in enumerate(OUTPUTS):
        s.text(150 + i * 390 - 80, 620, f"J1-{pin}: {guesses[pin]}", 13, weight="bold")

    s.note(60, 690, [
        "Why open-drain: the old board drove pins 4 and 5 from a 74LVC06 (open-drain), and the",
        "amp side has its own pull-ups to 5V (5.83k on 4, 11.4k on 5). A 2N7002 behaves the",
        "same way, so the amp sees exactly the interface it was built for, and no 5V ever",
        "reaches the ESP32. Pins 29 and 31 measure ~111k to 5V, so they look pulled up too.",
        "",
        "Default state: the 100k pull-down holds every gate low while the ESP32 boots or",
        "resets, so all four FETs are OFF and each line sits wherever the amp's own pull-up",
        "puts it. That is the same state the amp saw when the old CPU was held in reset.",
        "The GPIOs avoid strapping and JTAG pins, which have internal pulls at reset.",
        "",
        "R13-R16 are pads for a 10k pull-up, left empty. Fit one only if a line turns out",
        "to have no pull-up of its own (the first powered test shows that).",
        "Polarity (which level mutes, which turns on 36V) is set in firmware after test 1.",
    ], w=780)
    return s


# ------------------------------------------------------------------ sheet 4
def sheet_inputs():
    s = Sheet(h=1400, title="Status inputs (5V-tolerant buffers)", sheet="4 / 5")
    s.text(40, 50, "4. Status inputs: 1k + 100k into a 5V-tolerant 74LVC244 (3.3V powered)", 22, weight="bold")
    rnum = 17
    pdnum = 29
    for col, ref in enumerate(("U3", "U4")):
        rows = [r for r in INPUTS if r[1] == ref]
        X = 120 + col * 800
        Y0 = 150
        P = 90
        chans = ["1A1", "1A2", "1A3", "1A4", "2A1", "2A2", "2A3", "2A4"]
        left = [(c, str(LVC244[c])) for c in chans] + [("1OE", "1"), ("2OE", "19")]
        right = [(c.replace("A", "Y"), str(LVC244[c.replace("A", "Y")])) for c in chans] + \
                [("VCC", "20"), ("GND", "10")]
        BX = X + 300
        s.block(BX, Y0 - 25, 120, f"{ref}  SN74LVC244A", left=left, right=right, pitch=P, top=25,
                sub="SOIC-20, VCC = 3.3V")
        idx = dict(pins_by_index)
        for i, ch in enumerate(chans):
            px, py = idx[-(i + 1)]
            ox, oy = idx[i + 1]
            row = next((r for r in rows if r[2] == ch), None)
            if not row:
                s.wire((px, py), (px - 30, py)); s.text(px - 34, py + 4, "GND (unused)", 11, "end")
                s.wire((ox, oy), (ox + 15, oy)); s.text(ox + 19, oy + 4, "n.c.", 11, color="#888")
                continue
            pin, _, _, g = row
            s.netlabel(X, py, f"IN_P{pin}", side="left")
            a, b = s.resistor(X + 70, py, "h", f"R{rnum}", "1k"); rnum += 1
            s.wire((X, py), a)
            n = (b[0] + 50, py)
            s.wire(b, n); s.dot(*n)
            s.wire(n, (px, py))
            s.resistor(n[0], py + 24, "v", f"R{pdnum}", "100k", lead=22); pdnum += 1
            s.gnd(n[0], py + 46)
            s.wire((ox, oy), (ox + 15, oy))
            s.netlabel(ox + 15, oy, f"STAT_P{pin}")
            s.text(ox + 15, oy + 26, f"GPIO{g}", 11, color="#555")
        for k in (8, 9):
            px, py = idx[-(k + 1)]
            s.wire((px, py), (px - 30, py)); s.text(px - 34, py + 4, "GND (always on)", 11, "end")
        vx, vy = idx[9]
        s.wire((vx, vy), (vx + 15, vy)); s.netlabel(vx + 15, vy, "+3V3")
        gx, gy = idx[10]
        s.wire((gx, gy), (gx + 15, gy)); s.netlabel(gx + 15, gy, "GND")
        c = "C3" if ref == "U3" else "C4"
        s.text(BX + 180, gy + 40, f"{c} 100nF from VCC to GND, at pin 20", 11)

    # pull-ups
    X, Y = 1000, 1130
    s.text(X - 20, Y - 20, "Pull-ups for open-collector PSU status lines", 15, weight="bold")
    for i, pin in enumerate(PULLUP_3V3):
        x = X + 40 + i * 150
        s.pwr(x, Y + 10, "+3V3")
        s.resistor(x, Y + 40, "v", f"R{41+i}", "10k")
        s.wire((x, Y + 70), (x, Y + 85))
        s.netlabel(x, Y + 85, f"IN_P{pin}", side="right")
    s.note(40, 1100, [
        "LVC inputs take up to 5.5 V even at 3.3 V supply (and when unpowered), so the amp's",
        "5V-level status lines can't reach the ESP32. This is what the old board did: its 74LVC06",
        "inputs sit on pins 1 and 6. The 1k limits current from a hot-plug or ESD spike; the 100k",
        "keeps an unused or floating line at a clean 0 instead of letting the input float.",
        "Pins 3, 30, 32 run to the PSU's LM339 comparators (open-collector), so they get a 10k pull-up.",
        "The unknown lines (2, 11, 13, 17, 18, 21, 22) are read-only here: safe whatever they are.",
        "If 11/13 prove to be the I2C temperature sensors, that's a small rev B change.",
    ], w=880)
    return s


# ------------------------------------------------------------------ sheet 5
def sheet_panel():
    s = Sheet(title="Front panel J2", sheet="5 / 5")
    s.text(40, 50, "5. Front-panel ribbon J2 (buttons and status LED)", 22, weight="bold")
    right = [(f"FP{p}", str(p)) for p in range(1, 11)]
    s.block(200, 150, 140, "J2", right=right, pitch=60, top=30,
            sub="Molex PicoBlade 53261-1071 (1.25 mm, 10 pin)")
    idx = dict(pins_by_index)
    for p in range(1, 11):
        x, y = idx[p]
        a, b = s.resistor(x + 80, y, "h", f"R{43+p}", "330R")
        s.wire((x, y), a)
        s.wire(b, (b[0] + 40, y))
        s.netlabel(b[0] + 40, y, f"FP{p}")
        s.text(b[0] + 130, y + 4, f"GPIO{PANEL[p]}", 12, color="#555")
    s.note(900, 150, [
        "The ribbon's pinout isn't mapped yet. It carries three buttons",
        "(play/mute, volume up, volume down), the status LED and its",
        "supply/ground. Rather than guess, every wire gets its own GPIO",
        "through 330R:",
        "",
        "- a button pin reads with an internal pull-up and shows a 0",
        "  when pressed;",
        "- a ground pin reads 0 all the time; a supply pin is driven",
        "  high (or low) by firmware;",
        "- an LED pin lights when driven; 330R keeps it under 10 mA.",
        "",
        "Firmware has a 'panel learn' mode that walks the ten lines and",
        "reports what it finds. Once mapped, rev B can wire ground and",
        "supply straight and drop the spare resistors.",
        "",
        "If the LED needs more than ~10 mA or a 5V supply (the old board",
        "has four PNP drivers next to this connector), rev B adds drivers.",
        "",
        "Optional 1-minute check with the meter (old CPU board, unplugged):",
        "beep each J15007 pin to J15503 pin 23. Any that beep are ground.",
    ], w=600)
    return s


# ------------------------------------------------------------------ block diagram
def block_diagram():
    s = Sheet(w=1700, h=1000, title="Block diagram", sheet="0 / 5")
    s.text(40, 50, "Carrier rev A: block diagram", 24, weight="bold")
    s.text(40, 78, "ESP32 module, DAC chip and common parts, all soldered on a 2-layer board. Arrows show signal direction.", 14, color="#555")

    def blk(x, y, w, h, title, rows, fill):
        s.box(x, y, w, h, fill=fill, sw=2, rx=8)
        s.text(x + w / 2, y + 26, title, 16, "middle", "bold")
        s.lines(x + 14, y + 52, rows, 13)

    def arrow(x1, y1, x2, y2, label="", color="#333", both=False, lx=None, ly=None):
        s.wire((x1, y1), (x2, y2), color=color, w=2.5)
        import math
        a = math.atan2(y2 - y1, x2 - x1)

        def head(x, y, a):
            p1 = (x - 12 * math.cos(a - 0.4), y - 12 * math.sin(a - 0.4))
            p2 = (x - 12 * math.cos(a + 0.4), y - 12 * math.sin(a + 0.4))
            s.add(f"<polygon points='{x},{y} {p1[0]:.1f},{p1[1]:.1f} {p2[0]:.1f},{p2[1]:.1f}' fill='{color}'/>")
        head(x2, y2, a)
        if both:
            head(x1, y1, a + math.pi)
        if label:
            s.text(lx if lx is not None else (x1 + x2) / 2, ly if ly is not None else (y1 + y2) / 2 - 8,
                   label, 12, "middle", color=color)

    # amp side
    s.box(30, 110, 330, 750, color="#666", dash="8,6", sw=1.5, rx=10)
    s.text(195, 140, "Existing Sonos hardware (kept)", 15, "middle", "bold", color="#555")
    blk(55, 170, 280, 150, "Middle board 32-pin header", [
        "Power: 5V on 7, 8", "Ground: 9 10 15 16 20 23 24 25", "Left open: 19 (+14VA),",
        "  26-28 (amp 3.3V)"], "#f2f2f2")
    blk(55, 350, 280, 130, "Amplifier (TC2001 + STA508)", [
        "Audio in: pins 12, 14", "Control: pins 4, 5", "Status: pins 1, 2, 6, 17, 18,",
        "  21, 22 (some unknown)"], "#f2f2f2")
    blk(55, 510, 280, 130, "Power supply (MC34067)", [
        "Control: pins 29, 31", "  (36V enable, PSU reset)", "Status: pins 3, 30, 32",
        "Maybe I2C temp: 11, 13"], "#f2f2f2")
    blk(55, 700, 280, 110, "Front-panel board", ["3 buttons + status LED", "10-pin ribbon (J15007)"], "#f2f2f2")

    # carrier
    s.box(420, 110, 1250, 750, color="#0b5394", sw=2, rx=10)
    s.text(1045, 140, "New carrier board (this design)", 15, "middle", "bold", color="#0b5394")

    blk(460, 170, 270, 130, "5V input + 3.3V", ["PTC fuse F1, TVS D2", "Schottky D1 / D3: amp 5V or USB",
                                          "AP2112K-3.3 regulator U5", "22uF + 10uF + 100nF"], "#fdecea")
    blk(830, 330, 330, 300, "U1  ESP32-S3-WROOM-1U", [
        "Wi-Fi 2.4 GHz, u.FL antenna", "Runs from U5's 3.3V",
        "USB-C J3 for flashing + console", "BOOT / RESET buttons", "I2S out: 3 GPIO", "Control out: 4 GPIO",
        "Status in: 12 GPIO", "Front panel: 10 GPIO", "DAC mute: GPIO46"], "#e8f0fe")
    blk(1300, 170, 330, 140, "U2  PCM5102A DAC chip", [
        "I2S in, line out 2.1 Vrms", "TI reference circuit", "Volume capped at -6 dB",
        "470R + 2.2nF out (+ -6 dB pad)"], "#e6f4ea")
    blk(460, 360, 270, 130, "Q1-Q4  open-drain drivers", [
        "2N7002 + 100R + 100k", "Off at boot and reset", "Same as old 74LVC06 outputs",
        "No 5V reaches the ESP32"], "#fff4e5")
    blk(460, 520, 270, 140, "U3, U4  74LVC244 buffers", [
        "3.3V powered, 5V-tolerant in", "1k series + 100k pull-down", "10k pull-ups on 3, 30, 32",
        "12 lines, read-only"], "#fff4e5")
    blk(460, 720, 270, 100, "J2  front-panel ribbon", ["10 x 330R to GPIO", "Mapped in firmware"], "#fff4e5")

    # arrows: amp -> carrier
    arrow(335, 230, 460, 230, "5V", "#c00000")
    arrow(730, 230, 830, 380, "+3.3V", "#c00000", lx=800, ly=290)
    arrow(730, 200, 1300, 200, "+3.3V", "#c00000")
    arrow(1160, 400, 1300, 290, "", "#0b5394")
    s.text(1240, 370, "I2S (3 wires)", 12, color="#0b5394")
    # audio back to amp: route along top
    s.wire((1630, 240), (1650, 240), (1650, 100), (380, 100), (380, 380), color="#1e8e3e", w=2.5)
    arrow(380, 380, 335, 380, "", "#1e8e3e")
    s.text(1000, 94, "Audio A/B to pins 12, 14 (through the middle board's film caps)", 13, "middle",
           color="#1e8e3e", weight="bold")
    # control
    arrow(830, 450, 730, 430, "4 GPIO", "#7f6000")
    arrow(460, 420, 335, 420, "4, 5", "#7f6000")
    s.wire((440, 450), (440, 560), color="#7f6000", w=2.5)
    s.wire((460, 450), (440, 450), color="#7f6000", w=2.5)
    arrow(440, 560, 335, 560, "29, 31", "#7f6000")
    # status
    s.wire((335, 465), (400, 465), (400, 570), color="#7f6000", w=2.5)
    arrow(400, 570, 460, 570, "", "#7f6000")
    s.text(343, 482, "1 2 6 17", 11, color="#7f6000")
    s.text(343, 496, "18 21 22", 11, color="#7f6000")
    arrow(335, 610, 460, 610, "3 30 32 11 13", "#7f6000")
    arrow(730, 590, 830, 560, "12 GPIO", "#7f6000")
    # panel
    arrow(335, 760, 460, 760, "10 wires", "#555", both=True)
    arrow(730, 770, 830, 600, "10 GPIO", "#555", both=True, lx=800, ly=700)

    s.note(860, 680, [
        "Mechanics: same outline, mounting holes and tab cutout as rev 1.",
        "All parts on one side (faces down in the unit, like the old board).",
        "Every part from JLCPCB's catalogue: factory-assembled. 2 layers.",
        "Startup: outputs off (muted) -> 36V on -> wait >= 200 ms -> unmute.",
    ], w=760)
    return s


def main(out):
    os.makedirs(out, exist_ok=True)
    # sheets 1-5 were the hand-drawn overview of the plug-in-module draft; the KiCad schematic
    # (carrier-revA-kicad-schematic.pdf) replaces them, so only the block diagram is written now
    pages = [("0-block-diagram", block_diagram())]
    for name, sh in pages:
        with open(os.path.join(out, name + ".svg"), "w") as f:
            f.write(sh.svg())
    print("wrote", len(pages), "sheets to", out)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "../schematic")
