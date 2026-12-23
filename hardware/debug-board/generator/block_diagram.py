"""Block diagram of the debug board (rev B2), for review next to the KiCad schematic.

    python3 block_diagram.py ../debugboard-revB2-block-diagram.svg

Plain SVG, no dependencies. Colours: red = power, green = audio, blue = digital,
brown = amp control and status lines.
"""
import math
import sys

import svgsch
from design import DATE, FILES, REV
from svgsch import esc

RED, GREEN, BLUE, BROWN, GREY = "#c00000", "#1e8e3e", "#0b5394", "#7f6000", "#666666"


class Diagram(svgsch.Sheet):
    def frame(self):
        W, H = self.w, self.h
        self.box(10, 10, W - 20, H - 20, sw=1.5)
        bx, by = W - 600, H - 100
        self.box(bx, by, 590, 90, sw=1.5, fill="white")
        self.wire((bx, by + 30), (bx + 590, by + 30), w=1)
        self.wire((bx, by + 60), (bx + 590, by + 60), w=1)
        self.text(bx + 10, by + 21, "connect-amp-revive  ·  ESP32 debug board", 14, weight="bold")
        self.text(bx + 10, by + 51, self.title, 14)
        self.text(bx + 580, by + 51, f"Sheet {self.sheet}", 13, "end")
        self.text(bx + 10, by + 81, f"Rev {REV}  ·  {DATE}  ·  laid out for JLCPCB, not ordered  ·  CERN-OHL-S-2.0", 12)

    def lines(self, x, y, rows, size=14, color=svgsch.INK, gap=None, anchor="start", weight="normal"):
        # SVG collapses spaces: keep the two-space indents with no-break spaces
        rows = ["\u00a0" * (len(r) - len(r.lstrip(" "))) + r.lstrip(" ") for r in rows]
        super().lines(x, y, rows, size, color, gap, anchor, weight)

    def blk(self, x, y, w, h, title, rows, fill, size=13):
        self.box(x, y, w, h, fill=fill, sw=2, rx=8)
        self.text(x + w / 2, y + 24, title, 15, "middle", "bold")
        self.lines(x + 12, y + 48, rows, size)

    def head(self, x, y, a, color):
        p1 = (x - 12 * math.cos(a - 0.4), y - 12 * math.sin(a - 0.4))
        p2 = (x - 12 * math.cos(a + 0.4), y - 12 * math.sin(a + 0.4))
        self.add(f"<polygon points='{x},{y} {p1[0]:.1f},{p1[1]:.1f} {p2[0]:.1f},{p2[1]:.1f}' fill='{color}'/>")

    def path(self, pts, color, label="", at=None, both=False, w=2.5, dash=None, size=12, anchor="middle"):
        """Polyline with an arrow head at the end (and at the start if both)."""
        self.wire(*pts, color=color, w=w, dash=dash)
        (x1, y1), (x2, y2) = pts[-2], pts[-1]
        self.head(x2, y2, math.atan2(y2 - y1, x2 - x1), color)
        if both:
            (x1, y1), (x2, y2) = pts[1], pts[0]
            self.head(x2, y2, math.atan2(y2 - y1, x2 - x1), color)
        if label:
            lx, ly = at if at else ((pts[0][0] + pts[1][0]) / 2, (pts[0][1] + pts[1][1]) / 2 - 8)
            for i, row in enumerate(label.split("\n")):
                self.text(lx, ly + i * 15, row, size, anchor, color=color)


def build():
    s = Diagram(w=1800, h=1180, title="Block diagram", sheet="0 / 6")
    s.text(40, 50, f"Debug board rev {REV}: block diagram", 24, weight="bold")
    s.text(40, 78, "Learns the remaining amp pins in software. Every amp signal line goes through a jumper patch panel, "
                   "so a pin can be re-mapped with a jumper lead. Arrows show signal direction.", 14, color="#555")

    # ---------------------------------------------------------------- existing hardware
    s.box(30, 110, 340, 870, color=GREY, dash="8,6", sw=1.5, rx=10)
    s.text(200, 138, "Existing Sonos hardware (kept)", 15, "middle", "bold", color="#555")
    s.blk(50, 160, 300, 175, "Middle board 32-pin header", [
        "5V: pin 7 (8: polarity LED only)", "Logic ground: 23, 24 (25: LED only)", "Amp ground group: 15, 16",
        "Not connected: 9 10 19 20 26 27 28", "18 signal lines (J1 table, sheet 1)"], "#f2f2f2")
    s.blk(50, 360, 300, 150, "Amplifier (TC2001 + STA508)", [
        "Audio in: 12 right, 14 left", "Pull low: 4 = play, 5 = mute (latch)",
        "Status: 1 fault, 6 play, 17/18", "  speaker present, 21 thermistor?",
        "Unknown: 2, 11, 13, 22"], "#f2f2f2")
    s.blk(50, 560, 300, 110, "Front-panel board", [
        "3 buttons to GND, 4 LEDs (common", "cathode), its original 10-wire cable", "(red wire = 10, not used)"], "#f2f2f2")
    s.blk(50, 700, 300, 110, "Power supply (MC34067)", [
        "Drive high: 29 = 36V rail on", "Unknown control: 31", "Status: 30 rail OK, 3, 32"], "#f2f2f2")
    s.blk(50, 840, 300, 110, "Speaker terminals", [
        "BTL: both terminals of a channel", "sit at ~18 V with the rail on.", "Never ground one."], "#f2f2f2")

    # ---------------------------------------------------------------- the new board
    s.box(400, 110, 1370, 870, color=BLUE, sw=2, rx=10)
    s.text(1085, 135, "Debug board (this design): on standoffs outside the case, lid off", 15, "middle", "bold",
           color=BLUE)
    # column 1: amp side
    s.blk(450, 180, 290, 175, "J1 + patch panel J3", [
        "J1: keyed 2x16 2.0 mm box header", "J3: 18 jumpers join each J1 line",
        "  to its default function", "J4: every J1 line on a test pin",
        "Cable LEDs: white = right way,", "  red = reversed, switch off"], "#e8f0fe")
    s.blk(450, 380, 290, 180, "Amp drivers", [
        "Q1-Q4 pull-low: 2N7002 + 220R", "U8 74AHCT244 on 5V:",
        "  DH1-DH4 drive high via 1k,", "  high-Z until enabled,",
        "  + the 4 front-panel LEDs", "J5: spare PL3/4, DH3/4",
        "Red LED on every control line"], "#fff4e5")
    s.blk(450, 585, 290, 135, "Front panel J2", [
        "PicoBlade 10-pin (original cable)", "J10: the same wires on 2.54 mm",
        "Buttons: 10k pull-up, 1k series", "Wire 10 (red): test pad only"], "#fff4e5")
    s.blk(450, 745, 290, 150, "Input channels IN1-IN12", [
        "20k + BAT54S clamp + 1 nF each", "IN1-IN10 -> GPIO1-10 (ADC1)",
        "IN11, IN12 -> expander", "Pull-up pads; fitted on IN8 (100k:", "  J1-21 bias) and IN12 (10k)"], "#fff4e5")
    # column 2: power, expander, ESP32
    s.blk(850, 180, 300, 175, "Power", [
        "JP1 picks the 5V source: AMP or", "  USB; F1 PTC -> +5V -> D6 -> ESP_5V", "ESP_5V = the DevKit's 5V pin, feeds",
        "  U3 -> +3V3 and U9 -> +3V3A (DAC),", "  so USB alone keeps both alive", "JP2: amp ground link, LEDs per rail"], "#fdecea")
    s.blk(850, 380, 300, 180, "U7  TCA6416A I/O expander", [
        "I2C address 0x20, INT -> GPIO48", "Out: PL1-4 and DH1-4 controls,",
        "  DH enable (off until firmware)", "In: 3 buttons, IN11, IN12",
        "P1_6, P1_7 spare -> J7", "Resets with the DevKit (EN)"], "#e8f0fe")
    s.blk(850, 590, 300, 310, "U1  ESP32-S3-DevKitC-1 (plugs in)", [
        "On two 1x22 sockets: swap it if fried", "N16R8: 16 MB flash, 8 MB PSRAM",
        "Its own USB ports, buttons, 3.3V", "  regulator and RGB LED; 5V from",
        "  the board through a Schottky",
        "I2S0 full duplex: DAC out, ADC in", "I2S1: microphone in", "I2C: expander, J7",
        "GPIO1-10: ADC inputs IN1-IN10", "GPIO39-42: panel LEDs (U8)", "GPIO46: DAC soft mute"], "#e8f0fe")
    # column 3: audio + expansion
    s.blk(1240, 180, 290, 145, "U5  PCM5102A DAC", [
        "TI reference circuit, own 3.3 V LDO", "RC filter + 1.5k: 1.06 Vrms full scale",
        "DAC_R -> J1-12, DAC_L -> J1-14", "Soft-muted until firmware is ready"], "#e6f4ea")
    s.blk(1240, 380, 290, 115, "J7  expansion 2x4", [
        "I2C, expander P1_6/P1_7,", "3V3, 5V, GND", "(second mic, sensors...)"],
        "#e8f0fe")
    s.blk(1240, 590, 290, 165, "U6  PCM1808 speaker sense", [
        "J8: clip leads to the speaker +", "  terminals (no ground pin)",
        "100 nF 100 V cap, then 100k into", "  15k/15k bias: 36 Vpp -> 2.5 Vpp",
        "Shares MCLK/BCK/LRCK with U5"], "#e6f4ea")
    s.blk(1240, 780, 290, 100, "J9  I2S microphone", [
        "INMP441-type module on a short", "cable, taped at a case vent hole"], "#e6f4ea")
    # column 4: legend and notes
    s.blk(1560, 180, 190, 145, "Line colours", [], "white")
    for i, (c, t) in enumerate(((RED, "power"), (GREEN, "audio"), (BLUE, "digital"), (BROWN, "amp lines"))):
        y = 222 + i * 24
        s.wire((1575, y), (1620, y), color=c, w=3)
        s.text(1630, y + 5, t, 13)
    s.blk(1560, 350, 190, 230, "Safe at power-up", [
        "36V rail off (DH", "  outputs high-Z)", "Amp not playing", "  (pull-lows off)",
        "DAC soft-muted", "Panel LEDs off", "Firmware sets the", "  amp up, then unmutes"], "white", size=12)
    s.blk(1560, 605, 190, 200, "Final board, later", [
        "Ethernet, RCA line-in", "Fits inside the case", "Dual-band Wi-Fi", "Echo cancelling",
        "  for wake word", "No patch panel"], "white", size=12)

    # ---------------------------------------------------------------- arrows
    s.wire((350, 245), (450, 245), color="#999", w=14)
    s.text(400, 228, "32-way", 12, "middle", color="#555")
    s.text(400, 272, "cable", 12, "middle", color="#555")
    s.wire((350, 615), (450, 615), color="#999", w=10)
    s.text(395, 642, "10-pin", 12, "middle", color="#555")
    s.path([(740, 230), (850, 230)], RED, "amp 5V", at=(795, 222))
    s.path([(595, 380), (595, 355)], BROWN, "PL1/2 -> J1-4/5,  DH1/2 -> J1-29/31", at=(605, 372), anchor="start")
    s.path([(850, 470), (740, 470)], BLUE, "controls", at=(795, 462))
    s.path([(520, 560), (520, 585)], BROWN, "4 LEDs (5V)", at=(530, 577), anchor="start")
    s.path([(740, 650), (800, 650), (800, 530), (850, 530)], BROWN, "buttons", at=(795, 600), anchor="end")
    s.path([(740, 820), (850, 820)], BROWN, "GPIO1-10", at=(795, 812))
    # status lines from the patch panel down the left edge to the input channels
    s.path([(450, 330), (425, 330), (425, 870), (450, 870)], BROWN)
    s.add("<text transform='translate(416,470) rotate(-90)' font-family='DejaVu Sans, Arial, sans-serif' "
          f"font-size='12' text-anchor='middle' fill='{BROWN}'>status lines (default jumpers)</text>")
    s.path([(1000, 560), (1000, 590)], BLUE, both=True)
    s.text(1010, 580, "I2C + INT", 12, color=BLUE)
    s.path([(1150, 620), (1195, 620), (1195, 250), (1240, 250)], BLUE, "I2S0", at=(1200, 242), anchor="start")
    s.path([(1240, 680), (1150, 680)], BLUE, "I2S0 in", at=(1195, 672))
    s.path([(1240, 830), (1150, 830)], BLUE, "I2S1", at=(1195, 822))
    s.path([(1385, 180), (1385, 160), (595, 160), (595, 180)], GREEN)
    s.text(990, 155, "DAC_L / DAC_R through the patch panel to J1-14 / J1-12", 12, "middle", color=GREEN,
           weight="bold")
    s.path([(350, 895), (385, 895), (385, 1010), (1545, 1010), (1545, 670), (1530, 670)], GREEN, dash="10,6")
    s.text(965, 1032, "J8 clip leads from the speaker + terminals (outside the case; never to ground)", 13,
           "middle", color=GREEN, weight="bold")
    return s


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else f"../{FILES}-block-diagram.svg"
    open(out, "w").write(build().svg())
    print("wrote", out)
