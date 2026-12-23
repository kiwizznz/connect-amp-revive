"""Builds the debug board (rev B2) KiCad 7 project: schematic + project-local symbols.

    python3 build_kicad.py ../kicad

Every wire, label and power symbol is drawn through draw.py, which also records what
each connection is meant to be (../kicad/intent.json). netcheck.py then compares
KiCad's own netlist with that record and with the tables in design.py.
"""
import json
import os
import sys

import kisch
from kisch import box_symbol, register, write_library, write_project
import draw
from draw import Sheet, export, outward
import design as D

# references fixed by hand (the rest are numbered in drawing order)
draw.RESERVED.update({"J1", "J2", "J3", "J4", "J5", "JP1", "JP2", "U1"})
# the main parts keep the names they had in the review draft (U2 was the LM66100, now gone)
draw.FIXED_REFS.update({"LDO": "U3", "DAC": "U5", "ADC": "U6", "EXPANDER": "U7", "AHCT": "U8",
                        "LDO_A": "U9", "EXPANSION": "J7", "SENSE": "J8", "MIC": "J9", "J2ALT": "J10",
                        "LOGIC": "J11"})
draw.RESERVED.update(draw.FIXED_REFS.values())
# numbers freed when the soldered module (and its USB-C, buttons and status LED) became a plug-in
# DevKit: left unused so every later part keeps the name it had in the review draft
draw.RESERVED.update({"U4", "J6", "R13", "R14", "R15", "C7", "C8"})
# rev B had the amp's 14 V and 3.3 V on test pads TP1 and TP2; rev B2 leaves those rails off the board
draw.RESERVED.update({"TP1", "TP2"})

D.check()

R0603 = "Resistor_SMD:R_0603_1608Metric"
R1206 = "Resistor_SMD:R_1206_3216Metric"
C0603 = "Capacitor_SMD:C_0603_1608Metric"
C0805 = "Capacitor_SMD:C_0805_2012Metric"
LED0603 = "LED_SMD:LED_0603_1608Metric"
SOT23 = "Package_TO_SOT_SMD:SOT-23"
TP_FP = "TestPoint:TestPoint_Pad_D1.5mm"
FP_J1 = "debugboard:PinHeader_2x16_P2.00mm_CablePlug"   # generator/footprints.py
FP_J2 = "Connector_Molex:Molex_PicoBlade_53261-1071_1x10-1MP_P1.25mm_Horizontal"
FP_DEVKIT = "debugboard:ESP32-S3-DevKitC-1_Socket"   # generator/footprints.py
FP_TERM = "debugboard:TerminalBlock_1x02_P5.08mm_Drill1.4mm"


def HDR(n):
    return f"Connector_PinHeader_2.54mm:PinHeader_{n}_P2.54mm_Vertical"


RES = {"10k": "C25804", "100k": "C25803", "1k": "C21190", "470R": "C23179", "100R": "C22775", "5.1k": "C23186",
       "20k": "C4184", "15k": "C22809", "220R": "C22962", "33R": "C23140", "2.2k": "C4190", "4.7k": "C23162",
       "1.5k": "C22843", "1M": "C22935"}
CAP = {"100nF": ("C14663", C0603), "100nF/100V": ("C28233", C0805), "1uF": ("C15849", C0603), "2.2uF": ("C23630", C0603),
       "10uF": ("C15850", C0805), "22uF": ("C45783", C0805), "2.2nF": ("C1604", C0603), "1nF": ("C1588", C0603)}
LEDS = {"red": ("red", "C2286", "KENTO KT-0603R"), "white": ("white", "C2290", "KENTO KT-0603W")}


# ------------------------------------------------------------------ small part helpers
def R(s, val, x, y, h=False, dnp=False, fp=R0603, lcsc=None, **kw):
    if h:
        kw.setdefault("ref_at", (x + 1.905, y - 2.54))
        kw.setdefault("val_at", (x + 1.905, y + 2.54))
    return s.P("Device:R", "R", val, fp, x, y, 90 if h else 0, dnp, lcsc=lcsc or RES[val], **kw)


def C(s, val, x, y, h=False, dnp=False, **kw):
    code, fp = CAP[val]
    if h:
        kw.setdefault("ref_at", (x - 3.81, y - 3.81))
        kw.setdefault("val_at", (x - 3.81, y + 4.45))
    return s.P("Device:C", "C", val, fp, x, y, 90 if h else 0, dnp, lcsc=code, **kw)


def LED(s, x, y, color="red", **kw):
    """Vertical LED, anode on top."""
    val, code, mpn = LEDS[color]
    kw.setdefault("ref_at", (x - 2.54, y - 1.27))
    kw.setdefault("val_at", (x - 2.54, y + 1.27))
    return s.P("Device:LED", "D", val, LED0603, x, y, 90, lcsc=code, mpn=mpn, **kw)


def led_chain(s, top, x, y, rval, color, net=None):
    """top (node or label point) -> resistor -> LED -> GND, hanging down from (x, y)."""
    r = R(s, rval, x, y + 7.62)
    led = LED(s, x, y + 19.05, color)
    if net is not None:
        s.stub(r, 1, net, L=3.81)
    else:
        s.W(top, (r, 1))
    s.W((r, 2), (led, 2))
    s.PW((led, 1), "GND")
    return r, led


# ------------------------------------------------------------------ custom symbols
register("debugboard:J1_Amp_2x16", box_symbol(
    "J1_Amp_2x16", "J", [], [(p, D.J1[p][1]) for p in range(1, 33)], width=17.78,
    desc="2x16 2.0 mm pin header; a 32-way cable goes to the middle board's 32-pin header"))
register("debugboard:J2_FrontPanel_10", box_symbol(
    "J2_FrontPanel_10", "J", [], [(p, D.J2_TEXT[p]) for p in range(1, 11)], width=12.7, pitch=5.08,
    desc="10-pin 1.25 mm PicoBlade socket for the front-panel cable (pad n takes wire 11 - n of the old J15007)"))
register("debugboard:ESP32-S3-DevKitC-1", box_symbol(
    "ESP32-S3-DevKitC-1", "U", [(i, D.DEVKIT[i]) for i in range(1, 23)], [(i, D.DEVKIT[i]) for i in range(23, 45)],
    width=20.32, desc="Espressif ESP32-S3-DevKitC-1 on two 1x22 female headers (pads 1-22 = its J1, 23-44 = its J3)"))
register("debugboard:PCM1808", box_symbol(
    "PCM1808", "U",
    [(4, "VDD"), (6, "SCKI"), (8, "BCK"), (7, "LRCK"), (9, "DOUT"), (10, "MD0"), (11, "MD1"), (12, "FMT"), (5, "DGND")],
    [(3, "VCC"), (1, "VREF"), (2, "AGND"), None, (13, "VINL"), (14, "VINR"), None, None, None],
    width=20.32, desc="TI PCM1808 24-bit stereo audio ADC, TSSOP-14"))


# ------------------------------------------------------------------ sheet 1: amp connector + patch panel
def sheet_amp():
    s = Sheet("Amp connector and patch panel", "amp_patch.kicad_sch",
              "1. Amp connector J1, patch panel J3, test headers J4/J5")
    j1 = s.P("debugboard:J1_Amp_2x16", "J", "2x16 2.0 mm pin header", FP_J1, 50.8, 106.68, ref="J1",
             lcsc="C2906002", mpn="HCTL PZ200-2-16-Z: 2.0 mm 2x16 pin header, THT", role="J1",
             ref_at=(43.18, 63.5), val_at=(43.18, 149.86))
    for p in range(1, 33):
        kind, short, desc = D.J1[p]
        x, y = j1.pin(p)
        if kind == "nc":
            s.NCP(j1, p)
        elif kind == "sig":
            s.stub(j1, p, f"J1_{p}")
        elif kind == "pwr":
            s.stub(j1, p, "+5V_AMP")
        elif kind == "pol":
            s.stub(j1, p, D.POL_NETS[p])
        elif kind == "gnd":
            s.stub(j1, p, "GND", side="right")
        elif kind == "agnd":
            s.stub(j1, p, "AMP_AGND")
        s.text((x + 22.86, y - 0.9), desc, 1.27)
    s.text((25.4, 22.86), "J1 pin functions: evidence for each one is in docs/pin-map.md.", 2.0, True)
    s.text((25.4, 27.94), "J1 is a plain 2.0 mm pin header. A 32-way cable (README) joins it to the middle board's 32-pin\n"
                          "header, same hole number at both ends. Leave out holes 9, 10, 19, 20 and 26-28. The plug sits\n"
                          "inside the printed box, key towards the board edge ('Cable check' below shows if it is turned).", 1.524)

    # patch panel
    XP, YP = 248.92, 106.68
    jp = s.P("Connector_Generic:Conn_02x18_Odd_Even", "J", "Patch panel", HDR("2x18"), XP, YP, ref="J3",
             lcsc="C168945", mpn="2.54 mm 2x18 pin header, THT (18 jumper shunts bought separately)", role="PATCH",
             ref_at=(XP - 3.81, YP - 24.13), val_at=(XP - 3.81, YP + 26.67))
    for k, (n, func) in enumerate(D.PATCH, start=1):
        s.stub(jp, 2 * k - 1, f"J1_{n}")
        s.stub(jp, 2 * k, func)
    s.text((215.9, 22.86), "Patch panel J3 and test row J4", 2.0, True)
    s.text((215.9, 27.94),
           "Each J3 row joins one J1 line (odd pin, left) to its default\n"
           "function (even pin, right). 18 jumpers give the known pin map.\n"
           "To try something else, pull a jumper and run a female-female\n"
           "lead from the J1 pin to any other function pin, or to a spare\n"
           "driver on J5. Power and ground never go through the panel.", 1.524)

    # test row: every J1 signal line again, for a meter or scope probe
    jt = s.P("Connector_Generic:Conn_01x20", "J", "Test row", HDR("1x20"), 337.82, 106.68, ref="J4",
             lcsc="C50981", mpn="2.54 mm 1x20 pin header, THT", role="TAPROW", ref_at=(334.01, 80.01), val_at=(334.01, 135.89))
    for k, (n, _) in enumerate(D.PATCH, start=1):
        s.stub(jt, k, f"J1_{n}")
    s.stub(jt, 19, "GND", side="left")
    s.stub(jt, 20, "GND", side="left")

    js = s.P("Connector_Generic:Conn_01x06", "J", "Spare drivers", HDR("1x06"), 337.82, 162.56, ref="J5",
             lcsc="C37208", mpn="2.54 mm 1x06 pin header, THT", role="SPAREHDR", ref_at=(334.01, 153.67), val_at=(334.01, 175.26))
    for i, f in enumerate(D.SPARE_DRIVERS, start=1):
        s.stub(js, i, f)
    s.stub(js, 5, "GND", side="left")
    s.stub(js, 6, "GND", side="left")
    s.text((294.64, 182.88), "J5: the two spare pull-low and two spare\ndrive-high drivers (sheet 5).", 1.524)

    # ground link and amp-rail test pads
    jp2 = s.P("Jumper:Jumper_2_Bridged", "JP", "GND link (fit jumper)", HDR("1x02"), 63.5, 177.8, ref="JP2",
              lcsc="C53055672", mpn="2.54 mm 1x02 pin header, THT (jumper shunt bought separately)", role="JP2", ref_at=(58.42, 172.72), val_at=(55.88, 182.88))
    s.stub(jp2, 1, "AMP_AGND")
    s.stub(jp2, 2, "GND")
    s.text((25.4, 190.5),
           "JP2 joins the amp's ground group (J1-15 and 16; the middle board ties 9, 10 and 20 to them) to our\n"
           "ground, as the old CPU board did (0.1 ohm). Without it the amp ground sits ~1.7 V away and there is\n"
           "no sound. Leave it fitted, and switch the amp off before touching it: pulled live, it thumps.", 1.524)
    # cable check: pins 8 (amp 5V) and 25 (amp GND) feed only this LED pair
    PX, PY = 109.22, 213.36
    a = s.N((PX, PY))
    s.L(a, "POL_A", 180)
    rp = R(s, "1k", PX + 7.62, PY, h=True, role="R_POL")
    s.W(a, (rp, 1))
    xk = s.N((PX + 17.78, PY), j=True)
    s.W((rp, 2), xk)
    dok = s.P("Device:LED", "D", "white", LED0603, PX + 27.94, PY, r=180, lcsc="C2290", mpn="KENTO KT-0603W",
              role="LED_POL_OK", ref_at=(PX + 27.94, PY - 3.81), val_at=(PX + 27.94, PY - 6.35))
    s.W(xk, (dok, 2))
    xb = s.N((PX + 38.1, PY), j=True)
    s.W((dok, 1), xb)
    eb = s.N((PX + 43.18, PY))
    s.W(xb, eb)
    s.L(eb, "POL_B", 0)
    y2 = PY + 10.16
    drv = s.P("Device:LED", "D", "red", LED0603, PX + 27.94, y2, r=0, lcsc="C2286", mpn="KENTO KT-0603R",
              role="LED_POL_REV", ref_at=(PX + 27.94, y2 + 3.81), val_at=(PX + 27.94, y2 + 6.35))
    s.W(xk, (xk.xy[0], y2), (drv, 1))
    s.W((drv, 2), (xb.xy[0], y2), xb)
    s.text((PX - 7.62, PY - 12.7), "Cable check: white = right way round, red = REVERSED", 1.524, True)
    s.text((PX - 7.62, PY + 20.32),
           f"{dok.ref} lights from the amp's own 5V when J1-8 = 5V and J1-25 = GND. A cable turned end for end\n"
           f"(pin n -> 33 - n) swaps them and lights {drv.ref} instead. The board takes 5V from J1-7 only and\n"
           f"ground from J1-23/24 only, so such a cable bridges no two amp rails.", 1.27)
    for i in range(4):
        s.P("Mechanical:MountingHole", "H", "M3", "MountingHole:MountingHole_3.2mm_M3", 215.9 + i * 15.24, 236.22,
            in_bom=False, ref_at=(213.36 + i * 15.24, 231.14), val_at=(213.36 + i * 15.24, 241.3))
    s.text((215.9, 220.98), "Four M3 holes for standoffs (board sits outside the case, lid off)", 1.524)
    return s


# ------------------------------------------------------------------ sheet 2: power
def sheet_power():
    s = Sheet("Power", "power.kicad_sch", "2. Power: 5V source jumper (amp or USB), fuse, 3.3V LDO")
    Y = 50.8
    a = s.N((30.48, Y))
    s.L(a, "+5V_AMP", 180)
    n0 = s.N((35.56, Y), j=True)
    jp1 = s.P("Jumper:Jumper_3_Open", "JP", "5V source: AMP | ESP USB", HDR("1x03"), 55.88, Y, ref="JP1",
              lcsc="C49257", mpn="2.54 mm 1x03 pin header, THT (jumper shunt bought separately)", role="JP1", ref_at=(53.34, 43.18), val_at=(43.18, 40.64))
    s.W(a, n0, (jp1, 1))
    s.power((35.56, Y), "PWR_FLAG", "up")
    ra, la = led_chain(s, n0, 35.56, Y, "2.2k", "red")
    vb = s.N((68.58, Y))
    s.W((jp1, 3), vb)
    s.L(vb, "ESP_5V", 0)
    YF = 63.5
    cx, cy = jp1.pin(2)
    f1 = s.P("Device:Polyfuse", "F", "PTC 1.1A hold", "Fuse:Fuse_1206_3216Metric", cx + 10.16, YF, r=90, lcsc="C20801",
             role="F_IN", ref_at=(cx + 11.43, YF - 3.81), val_at=(cx + 6.35, YF + 3.81))
    s.W((jp1, 2), (cx, YF), (f1, 1))
    c = s.N((cx + 22.86, YF), j=True)
    s.W((f1, 2), c)
    x = c.xy[0]
    c22 = C(s, "22uF", x, YF + 10.16)
    s.W(c, (c22, 1))
    s.PW((c22, 2), "GND")
    c2 = s.N((x + 10.16, YF), j=True)
    s.W(c, c2)
    c100 = C(s, "100nF", x + 10.16, YF + 10.16)
    s.W(c2, (c100, 1))
    s.PW((c100, 2), "GND")
    s.power(c2.xy, "PWR_FLAG", "up")
    c3 = s.N((x + 20.32, YF), j=True)
    s.W(c2, c3)
    r5, l5 = led_chain(s, c3, x + 20.32, YF, "2.2k", "red")
    p5 = s.N((x + 30.48, YF))
    s.W(c3, p5)
    s.PW(p5, "+5V")
    s.text((25.4, 25.4), "5V: source jumper JP1 (amp or the DevKit's USB), then a fuse", 2.0, True)
    s.text((25.4, 100.33),
           f"{jp1.ref} picks where the board's 5V comes from. Jumper on AMP + centre = the amp's 5V (J1-7); on centre + USB =\n"
           f"the DevKit's 5V pin, i.e. a USB cable in either of the DevKit's ports. Use one jumper only. The two sources\n"
           f"are never joined, so USB can't back-feed the amp's 5V rail. With the jumper off, a multimeter on its 10 A\n"
           f"range between the centre pin and AMP measures what the board draws from the amp.\n"
           f"{f1.ref}: a fault on this board can't take down the amp's 5V rail (or the computer's USB port).\n"
           f"{la.ref}: the amp's 5V is present on J1-7 (whatever {jp1.ref} says). {l5.ref}: the board's 5V is up.", 1.524)

    # 3.3 V LDO
    Y2 = 147.32
    u2 = s.P("Regulator_Linear:AP2112K-3.3", "U", "AP2112K-3.3", "Package_TO_SOT_SMD:SOT-23-5", 81.28, Y2,
             lcsc="C51118", role="LDO", ref_at=(77.47, Y2 - 7.62), val_at=(77.47, Y2 + 10.16))
    vin, en = u2.pin(1), u2.pin(3)
    P = s.N((60.96, vin[1]), j=True)
    top = s.N((60.96, vin[1] - 5.08))
    s.L(top, "ESP_5V", 90)
    q = s.N((66.04, vin[1]), j=True)
    s.W(top, P, q, (u2, 1))
    s.W((u2, 3), (66.04, en[1]), q)
    cin2 = C(s, "10uF", 60.96, vin[1] + 10.16)
    s.W(P, (cin2, 1))
    s.PW((cin2, 2), "GND")
    s.PW((u2, 2), "GND")
    s.NCP(u2, 4)
    vout = u2.pin(5)
    Q = s.N((vout[0] + 7.62, vout[1]), j=True)
    s.W((u2, 5), Q)
    co1 = C(s, "10uF", Q.xy[0], vout[1] + 10.16)
    s.W(Q, (co1, 1))
    s.PW((co1, 2), "GND")
    Q2 = s.N((Q.xy[0] + 10.16, vout[1]), j=True)
    s.W(Q, Q2)
    co2 = C(s, "22uF", Q2.xy[0], vout[1] + 10.16)
    s.W(Q2, (co2, 1))
    s.PW((co2, 2), "GND")
    Q3 = s.N((Q2.xy[0] + 10.16, vout[1]), j=True)
    s.W(Q2, Q3)
    r3, l3 = led_chain(s, Q3, Q3.xy[0], vout[1], "1k", "red")
    p3 = s.N((Q3.xy[0] + 10.16, vout[1]))
    s.W(Q3, p3)
    s.PW(p3, "+3V3")
    s.text((25.4, 127.0), "3.3 V regulator, and 5V for the DevKit", 2.0, True)
    s.text((25.4, 182.88),
           f"{u2.ref} AP2112K-3.3: 600 mA LDO, 0.25 V dropout. Feeds this board's 3.3V parts: both audio chips' digital\n"
           f"sides, the expander, the mic, the input clamps and the indicator LEDs (well under 100 mA). It runs from the\n"
           f"DevKit's 5V (ESP_5V), so these parts are powered whenever the ESP32 can drive them, also on USB with the\n"
           f"amp off. The DevKit has its own 3.3V regulator: neither can pull the other down. {l3.ref} lights when 3.3 V is up.", 1.524)
    # the DevKit's 5V pin, fed through a Schottky so neither its USB nor the amp can back-feed the other
    YD = 223.52
    a5 = s.N((60.96, YD))
    s.PW(a5, "+5V", "left")
    dsk = s.P("Device:D_Schottky", "D", "B5819W", "Diode_SMD:D_SOD-123", 76.2, YD, r=180, lcsc="C8598",
              role="D_ESP5V", ref_at=(76.2, YD - 3.81), val_at=(76.2, YD + 3.81))
    s.W(a5, (dsk, 2))
    k5 = s.N((91.44, YD))
    s.W((dsk, 1), k5)
    s.L(k5, "ESP_5V", 0)
    s.text((25.4, 208.28), "The DevKit's 5V", 2.0, True)
    s.text((25.4, 236.22),
           f"{dsk.ref} feeds ESP_5V (the DevKit's 5V pin and both 3.3V regulators) from +5V when {jp1.ref} is on AMP. With USB in too,\n"
           f"its own diodes stop the board's 5V reaching the computer and {dsk.ref} stops USB reaching the amp. With {jp1.ref}\n"
           f"on USB the board runs from the DevKit's USB 5V and {dsk.ref} sits shorted out by the jumper.", 1.524)

    # test points: positive rails pointing up, ground pointing down
    s.text((215.9, 25.4), "Test points", 2.0, True)
    for i, (net, val) in enumerate((("+5V_AMP", "AMP 5V"), ("+5V", "+5V"), ("+3V3", "+3V3"), ("GND", "GND"), ("GND", "GND"))):
        x = 220.98 + i * 20.32
        up = net != "GND"
        tp = s.P("Connector:TestPoint", "TP", val, TP_FP, x, 45.72, r=180 if up else 0, in_bom=False,
                 ref_at=(x + 6.35 if up else x + 2.54, 43.18), val_at=(x + 2.54, 50.8))
        if net == "+5V_AMP":
            s.stub(tp, 1, net, ang=90)
        else:
            s.stub(tp, 1, net)
    return s


# ------------------------------------------------------------------ sheet 3: ESP32 DevKit (plug-in), expansion
def sheet_mcu():
    s = Sheet("ESP32-S3 DevKit (plug-in) and expansion", "mcu.kicad_sch",
              "3. ESP32-S3 DevKit (plug-in), expansion")
    UX, UY = 152.4, 116.84
    u1 = s.P("debugboard:ESP32-S3-DevKitC-1", "U", "ESP32-S3-DevKitC-1 (plug-in)", FP_DEVKIT, UX, UY, ref="U1",
             role="ESP32", mpn="Espressif ESP32-S3-DevKitC-1-N16R8 (or N8R8) on 2x 1x22 2.54 mm female headers",
             ref_at=(UX - 10.16, UY - 31.75), val_at=(UX - 10.16, UY + 31.75))
    for num in range(1, 45):
        nm = D.DEVKIT[num]
        right = num > 22
        if nm.startswith("GPIO"):
            g = int(nm[4:])
            if g in D.NC_GPIO:
                s.NCP(u1, num, D.NC_GPIO[g] if right else None)
            else:
                s.stub(u1, num, D.GPIO[g], L=7.62)
        else:
            net = D.DEVKIT_POWER[nm]
            if net is None:
                s.NCP(u1, num, {"3V3": None, "TX": "its USB-UART", "RX": "its USB-UART"}[nm] if right else None)
            elif net == "GND":
                s.PW((u1, num), "GND", "left" if not right else "right")
            else:
                s.stub(u1, num, net, L=7.62)
    s.text((101.6, 25.4), "U1: the ESP32 is a plug-in Espressif ESP32-S3-DevKitC-1", 2.0, True)
    s.text((101.6, 33.02),
           "Two 1x22 female headers, 22.86 mm (0.9 in) apart, take a genuine ESP32-S3-DevKitC-1 v1.1, N16R8 (PCB\n"
           "antenna; -1U = u.FL socket). If it gets fried, unplug it and plug in another. It brings its own USB ports (native\n"
           "USB on GPIO19/20, USB-UART on TX/RX), BOOT and RESET buttons, 3.3V regulator and RGB LED (GPIO38), so\n"
           "none of that is on this board. 8 MB octal PSRAM (squeezelite-esp32, ESPHome / Music Assistant) uses\n"
           "GPIO35-37. Don't use a 'V' board: its GPIO47/48 run at 1.8V. Plug it in with its USB ports at the end\n"
           "marked USB on the silkscreen: turned round, it would put 5V on a GPIO and short its own 3.3V.", 1.524)
    s.text((101.6, 200.66),
           "Its 3V3 pins stay open: the board's own +3V3 (sheet 2) powers everything else, so either side can fail\n"
           "without taking the other down. Its 5V pin (ESP_5V) is fed from +5V through a Schottky, or powers the\n"
           "board when JP1 is on USB (sheet 2). GPIO46 (DAC_XSMT) is a boot strap that must be low for download\n"
           "mode; its 100k pull-down on sheet 4 holds it low. IN8 sits on GPIO3, a strap that only matters if its\n"
           "JTAG eFuse is burned. An older v1.0 DevKit has its RGB LED on GPIO48 (EXP_INT here): it still works,\n"
           "the LED may flicker.", 1.524)

    # 33R series resistors on the fast outputs (place them at the DevKit's pins on the board)
    s.text((25.4, 154.94), "33R series resistors at U1 (source termination)", 1.524, True)
    for i, (a, b) in enumerate(D.SERIES.items()):
        y = 165.1 + i * 7.62
        r = R(s, "33R", 50.8, y, h=True)
        s.stub(r, 1, a, L=5.08)
        s.stub(r, 2, b, L=5.08)

    # expander reset follows the DevKit's EN: 100k + 100 nF filter, 1M down (no DevKit = expander in reset)
    X, Y = 38.1, 88.9
    a = s.N((X - 10.16, Y))
    s.L(a, "ESP_EN", 180)
    r = R(s, "100k", X, Y, h=True)
    s.W(a, (r, 1))
    n = s.N((X + 10.16, Y), j=True)
    s.W((r, 2), n)
    n2 = s.N((X + 20.32, Y), j=True)
    s.W(n, n2)
    e = s.N((X + 30.48, Y))
    s.W(n2, e)
    s.L(e, "EXP_RST_N", 0)
    rd = R(s, "1M", n.xy[0], Y + 10.16)
    s.W(n, (rd, 1))
    s.PW((rd, 2), "GND")
    cr = C(s, "100nF", n2.xy[0], Y + 10.16)
    s.W(n2, (cr, 1))
    s.PW((cr, 2), "GND")
    s.text((25.4, 66.04), "Expander reset follows the DevKit's RESET", 1.524, True)
    s.text((25.4, 111.76),
           f"Pressing RESET on the DevKit, or flashing it through its UART\n"
           f"port, also resets the expander, so every driver lets go.\n"
           f"(Flashing through its other USB port doesn't.)\n"
           f"{rd.ref} holds the expander in reset when no DevKit is plugged in.\n"
           f"{r.ref} keeps the DevKit's EN high (it can still boot) when\n"
           f"this board is unpowered; {cr.ref} filters glitches.", 1.27)

    # logic-analyser header, not fitted: solder a 1x8 header to watch I2S / I2C
    jl = s.P("Connector_Generic:Conn_01x08", "J", "Logic (not fitted)", HDR("1x08"), 342.9, 200.66, dnp=True,
             mpn="2.54 mm 1x08 pin header (not fitted)", role="LOGIC", ref_at=(339.09, 187.96), val_at=(339.09, 215.9))
    for pin, net in D.LOGIC.items():
        s.stub(jl, pin, net, side="left" if net == "GND" else None)
    s.text((322.58, 177.8), "Logic-analyser pins (header not fitted)", 1.524, True)

    # expansion header
    je = s.P("Connector_Generic:Conn_02x04_Odd_Even", "J", "Expansion", HDR("2x04"), 265.43, 215.9,
             lcsc="C124386", mpn="2.54 mm 2x04 pin header, THT", role="EXPANSION", ref_at=(261.62, 205.74), val_at=(261.62, 226.06))
    for pin, net in D.EXPANSION.items():
        side = None
        if net in ("GND", "+3V3", "+5V"):
            side = "left" if pin % 2 else "right"
        s.stub(je, pin, net, side=side, L=17.78 if net in ("+3V3", "+5V") else 5.08)   # clear of the labels
    s.text((236.22, 236.22),
           "Expansion header: I2C (4.7k pull-ups on sheet 5), expander pins P1_6/P1_7, 3.3V, 5V, GND.", 1.524)
    return s


# ------------------------------------------------------------------ sheet 4: audio
def sheet_audio():
    s = Sheet("Audio: DAC, speaker-sense ADC, mic", "audio.kicad_sch",
              "4. Audio: DAC, speaker-sense ADC, mic header")
    UX, UY = 101.6, 101.6
    u2 = s.P("Audio:PCM5102A", "U", "PCM5102APWR", "Package_SO:TSSOP-20_4.4x6.5mm_P0.65mm", UX, UY, lcsc="C107671",
             role="DAC", ref_at=(UX - 10.16, UY - 20.32), val_at=(UX + 5.08, UY + 22.86))
    for num, net in ((15, "I2S_LRCK"), (14, "I2S_DOUT"), (13, "I2S_BCK")):
        s.stub(u2, num, net, L=10.16)
    for num in (12, 11, 10, 16):   # SCK (PLL from BCK), FLT, DEMP, FMT -> GND
        s.stub(u2, num, "GND", side="left")
    x, y = u2.pin(17)
    xs = x - 12.7
    nx = s.N((xs, y), j=True)
    lab = s.N((x - 17.78, y))
    s.W((u2, 17), nx, lab)
    s.L(lab, "DAC_XSMT", 180)
    rx = R(s, "100k", xs, y + 10.16, role="R_XSMT")
    s.W(nx, (rx, 1))
    s.PW((rx, 2), "GND")
    for num in (3, 19, 9):
        s.PW((u2, num), "GND")
    # CPVDD and DVDD (side by side on top) share +3V3; AVDD gets its own quiet LDO (+3V3A)
    (x1_, y1_), (x2_, y2_) = u2.pin(1), u2.pin(20)
    ty = y1_ - 2.54
    nb1, nb2 = s.N((x1_, ty)), s.N((x2_, ty))
    s.W((u2, 1), nb1)
    s.W((u2, 20), nb2)
    s.W(nb1, nb2)
    s.PW(nb1, "+3V3")
    ax, ay = u2.pin(8)
    na = s.N((ax + 7.62, ay - 7.62))
    s.W((u2, 8), (ax, ay - 7.62), na)
    s.L(na, "+3V3A", 0)
    for i, (val, net) in enumerate((("2.2uF", "+3V3"), ("2.2uF", "+3V3"), ("100nF", "+3V3A"), ("10uF", "+3V3A"))):
        c = C(s, val, 50.8 + i * 10.16, 63.5)
        if net == "+3V3":
            s.PW((c, 1), "+3V3")
        else:
            s.stub(c, 1, net, L=2.54)
        s.PW((c, 2), "GND")
    s.text((45.72, 43.18), "2.2uF at CPVDD and DVDD (+3V3); 100nF + 10uF at AVDD (+3V3A)", 1.27)
    # AVDD regulator: a second AP2112K-3.3 from ESP_5V, so load steps on +3V3 stay out of the DAC
    LX, LY = 180.34, 40.64
    u9 = s.P("Regulator_Linear:AP2112K-3.3", "U", "AP2112K-3.3", "Package_TO_SOT_SMD:SOT-23-5", LX, LY,
             lcsc="C51118", role="LDO_A", ref_at=(LX - 3.81, LY - 7.62), val_at=(LX - 3.81, LY + 10.16))
    vin, en = u9.pin(1), u9.pin(3)
    P = s.N((LX - 17.78, vin[1]), j=True)
    top = s.N((LX - 17.78, vin[1] - 5.08))
    s.L(top, "ESP_5V", 90)
    q = s.N((LX - 12.7, vin[1]), j=True)
    s.W(top, P, q, (u9, 1))
    s.W((u9, 3), (LX - 12.7, en[1]), q)
    ci = C(s, "1uF", LX - 17.78, vin[1] + 10.16)
    s.W(P, (ci, 1))
    s.PW((ci, 2), "GND")
    s.PW((u9, 2), "GND")
    s.NCP(u9, 4)
    vo = u9.pin(5)
    Q = s.N((vo[0] + 7.62, vo[1]), j=True)
    s.W((u9, 5), Q)
    co = C(s, "1uF", Q.xy[0], vo[1] + 10.16)
    s.W(Q, (co, 1))
    s.PW((co, 2), "GND")
    e = s.N((Q.xy[0] + 7.62, vo[1]))
    s.W(Q, e)
    s.L(e, "+3V3A", 0)
    s.text((LX - 13.97, LY - 15.24), f"{u9.ref}: +3V3A for the DAC's AVDD only", 1.27, True)
    cp, cm = u2.pin(2), u2.pin(4)
    # flying cap: CAPP and CAPM line up with the cap's two pins, so two straight wires
    c13 = C(s, "2.2uF", cp[0] + 7.62, (cp[1] + cm[1]) / 2)
    assert c13.pin(1) == (cp[0] + 7.62, cp[1]) and c13.pin(2) == (cm[0] + 7.62, cm[1])
    s.W((u2, 2), (c13, 1))
    s.W((u2, 4), (c13, 2))
    # LDOO: 1uF to the right; VNEG: 2.2uF hanging down
    lc = C(s, "1uF", u2.pin(18)[0] + 11.43, u2.pin(18)[1], h=True)
    s.W((u2, 18), (lc, 1))
    s.PW((lc, 2), "GND", "right")
    vx, vy = u2.pin(5)
    nv = s.N((vx + 5.08, vy))
    s.W((u2, 5), nv)
    vc = C(s, "2.2uF", vx + 5.08, vy + 6.35)
    s.W(nv, (vc, 1))
    s.PW((vc, 2), "GND")
    # outputs: 470R + 2.2nF (TI reference), then 1k + 1.5k shunt = -6 dB, the old codec's full-scale level
    for num, net, yy in ((6, "DAC_L", 71.12), (7, "DAC_R", u2.pin(7)[1])):
        x, y = u2.pin(num)
        x1 = 139.7
        rs = R(s, "470R", x1, yy, h=True)
        if yy != y:
            s.W((u2, num), (x + 5.08, y), (x + 5.08, yy), (rs, 1))
        else:
            s.W((u2, num), (rs, 1))
        n = s.N((x1 + 10.16, yy), j=True)
        s.W((rs, 2), n)
        cf = C(s, "2.2nF", n.xy[0], yy + 7.62)
        s.W(n, (cf, 1))
        s.PW((cf, 2), "GND")
        rp = R(s, "1k", n.xy[0] + 10.16, yy, h=True, role=f"R_{net}")
        s.W(n, (rp, 1))
        n2 = s.N((n.xy[0] + 20.32, yy), j=True)
        s.W((rp, 2), n2)
        pd = R(s, "1.5k", n2.xy[0], yy + 7.62)
        s.W(n2, (pd, 1))
        s.PW((pd, 2), "GND")
        out = s.N((n2.xy[0] + 7.62, yy))
        s.W(n2, out)
        s.L(out, net, 0)
    s.text((45.72, 22.86), "DAC (PCM5102A): TI's typical-application circuit", 2.0, True)
    s.text((45.72, 139.7),
           f"{u2.ref}: 3.3 V on AVDD, CPVDD, DVDD; 2.2uF flying cap and VNEG; 1uF on LDOO; 470R + 2.2nF on each\n"
           f"output. SCK to GND: the PLL runs from BCK. FMT=0 (I2S), FLT=0, DEMP=0. XSMT (soft mute) from GPIO46;\n"
           f"{rx.ref} keeps it low, so the DAC stays muted until firmware is ready.\n"
           f"DAC_R goes to J1-12 and DAC_L to J1-14 through the patch panel (12 = RIGHT, tested 13 Dec).\n"
           f"The 1k in each line limits the current if a wrong cable or jumper puts a rail on it. With the 1.5k to\n"
           f"ground it takes the DAC's 2.1 Vrms full scale down by 6 dB to 1.06 Vrms (3.0 Vpp), the same as the\n"
           f"old codec, so no volume cap is needed in firmware. The middle board's film caps block DC.\n"
           f"AVDD has its own LDO (+3V3A) so current steps on +3V3 don't reach the analog output.", 1.524)

    # speaker-sense ADC
    AX, AY = 279.4, 101.6
    u3 = s.P("debugboard:PCM1808", "U", "PCM1808PWR", "Package_SO:TSSOP-14_4.4x5mm_P0.65mm", AX, AY, lcsc="C55513",
             role="ADC", ref_at=(AX - 10.16, AY - 15.24), val_at=(AX - 10.16, AY + 15.24))
    s.stub(u3, 4, "+3V3", side="up")
    for num, net in ((6, "I2S_MCLK"), (8, "I2S_BCK"), (7, "I2S_LRCK"), (9, "ADC_DOUT")):
        s.stub(u3, num, net, L=10.16)
    for num in (10, 11, 12):        # MD0, MD1 low = slave; FMT low = I2S
        s.stub(u3, num, "GND", side="left")
    s.stub(u3, 5, "GND", L=2.54)
    s.stub(u3, 3, "+5VA", L=5.08)
    s.stub(u3, 2, "GND", L=2.54)
    s.stub(u3, 13, "ADC_VINL", L=5.08)
    s.stub(u3, 14, "ADC_VINR", L=5.08)
    vr = u3.pin(1)
    nv1 = s.N((vr[0] + 25.4, vr[1]), j=True)
    nv2 = s.N((vr[0] + 35.56, vr[1]))
    s.W((u3, 1), nv1, nv2)
    for node, val in ((nv1, "10uF"), (nv2, "100nF")):
        cc = C(s, val, node.xy[0], vr[1] + 7.62)
        s.W(node, (cc, 1))
        s.PW((cc, 2), "GND")
    s.text((322.58, 83.82), "VREF: 10uF + 100nF\nto AGND, at the pin", 1.27)
    # +5VA: ferrite-filtered 5V for the ADC's analog side
    FY = 152.4
    p5 = s.N((243.84, FY))
    s.PW(p5, "+5V")
    fb = s.P("Device:FerriteBead_Small", "FB", "600R@100MHz", "Inductor_SMD:L_0603_1608Metric", 251.46, FY, r=90,
             lcsc="C1002", role="FB_5VA", ref_at=(248.92, FY - 3.81), val_at=(246.38, FY + 3.81))
    s.W(p5, (fb, 1))
    f1 = s.N((261.62, FY), j=True)
    s.W((fb, 2), f1)
    ca = C(s, "10uF", 261.62, FY + 7.62)
    s.W(f1, (ca, 1))
    s.PW((ca, 2), "GND")
    f2 = s.N((271.78, FY), j=True)
    s.W(f1, f2)
    cb = C(s, "100nF", 271.78, FY + 7.62)
    s.W(f2, (cb, 1))
    s.PW((cb, 2), "GND")
    f3 = s.N((279.4, FY))
    s.W(f2, f3)
    s.L(f3, "+5VA", 0)
    cv = C(s, "2.2uF", 299.72, FY + 7.62)
    s.PW((cv, 1), "+3V3")
    s.PW((cv, 2), "GND")
    s.text((294.64, FY - 7.62), "at VDD (pin 4)", 1.27)
    # ADC DOUT series resistor
    rd = R(s, "33R", 342.9, 152.4, h=True)
    s.stub(rd, 1, "ADC_DOUT", L=5.08)
    s.stub(rd, 2, "I2S_DIN", L=5.08)
    s.text((322.58, 143.51), f"{rd.ref}: 33R on DOUT, place at {u3.ref}", 1.27)
    # sense inputs: speaker terminal -> 100nF/100V -> 100k -> node biased at 1.65 V by 2x 15k
    # (+1nF, BAT54S clamp) -> 1uF -> ADC. The 100V cap comes first, so no DC flows from the
    # speaker terminals into this board (the amp's speaker-detect on J1-17/18 can't see it).
    clamp = []
    for k, (ch, lab_in, lab_adc) in enumerate((("L", "SENSE_L_IN", "ADC_VINL"), ("R", "SENSE_R_IN", "ADC_VINR"))):
        y = 205.74 + k * 27.94
        x0 = 215.9
        a = s.N((x0, y))
        s.L(a, lab_adc, 180)
        cc = C(s, "1uF", x0 + 7.62, y, h=True)
        s.W(a, (cc, 1))
        nA = s.N((x0 + 17.78, y), j=True)
        s.W((cc, 2), nA)
        rl = R(s, "15k", nA.xy[0], y + 7.62, role=f"R_SENSE_LO_{ch}")
        s.W(nA, (rl, 1))
        s.PW((rl, 2), "GND")
        ru = R(s, "15k", nA.xy[0] + 5.08, y - 7.62, role=f"R_SENSE_HI_{ch}")
        nU = s.N((nA.xy[0] + 5.08, y), j=True)
        s.W(nA, nU)
        s.W(nU, (ru, 2))
        s.PW((ru, 1), "+3V3")
        nB = s.N((x0 + 30.48, y), j=True)
        s.W(nU, nB)
        cf = C(s, "1nF", nB.xy[0], y + 7.62)
        s.W(nB, (cf, 1))
        s.PW((cf, 2), "GND")
        nC = s.N((x0 + 48.26, y), j=True)
        s.W(nB, nC)
        dc = s.P("Diode:BAT54S", "D", "BAT54S", SOT23, nC.xy[0], y + 7.62, r=180, lcsc="C7420333",
                 ref_at=(nC.xy[0] + 2.54, y + 12.7), val_at=(nC.xy[0] + 2.54, y + 15.24))
        s.W(nC, (dc, 3))
        s.PW((dc, 2), "+3V3", "left")
        ga = s.N((dc.pin(1)[0], y + 10.16))
        s.W((dc, 1), ga)
        s.PW(ga, "GND")
        rh = R(s, "100k", x0 + 66.04, y, h=True, fp=R1206, lcsc="C17900", role=f"R_SENSE_IN_{ch}")
        s.W(nC, (rh, 1))
        nM = s.N((x0 + 76.2, y))
        s.W((rh, 2), nM)
        s.L(nM, f"SENSE_{ch}_AC", 90)    # named: the board gives these nets 0.5 mm clearance
        ch_ = C(s, "100nF/100V", x0 + 83.82, y, h=True, role=f"C_SENSE_IN_{ch}")
        s.W(nM, (ch_, 1))
        e = s.N((x0 + 93.98, y))
        s.W((ch_, 2), e)
        s.L(e, lab_in, 0)
        clamp.append((rh, rl, cf, dc, cc, ch_, ru))
    jt = s.P("Connector:Screw_Terminal_01x02", "J", "SENSE (L+, R+)", FP_TERM, 368.3, 205.74, ref=None,
             lcsc="C8465", mpn="2-pin 5.08 mm screw terminal, THT", role="SENSE", ref_at=(365.76, 199.39), val_at=(365.76, 212.09))
    s.stub(jt, 1, "SENSE_L_IN", L=7.62)
    s.stub(jt, 2, "SENSE_R_IN", L=7.62)
    rh, rl, cf, dc, cc, ch_, ru = clamp[0]
    s.text((215.9, 177.8), "Speaker sense (PCM1808, slave, I2S)", 2.0, True)
    s.text((335.28, 220.98),
           f"Clip {jt.ref} to the amp's speaker + terminals (or L+ and L-\n"
           f"of one channel, differential in software). BTL output: BOTH\n"
           f"terminals of a channel sit at ~18 V with the rail on.\n"
           f"NEVER connect ground to a speaker terminal.\n"
           f"{ch_.ref} (100 V) blocks the 18 V DC first: no DC current flows\n"
           f"from the terminals into this board. {rh.ref} with {ru.ref}||{rl.ref}\n"
           f"(7.5k at 1.65 V) and the ADC's own 60k divide by 16:\n"
           f"36 Vpp -> 2.3 Vpp, under the ADC's 3 Vpp. {cf.ref}: 25 kHz\n"
           f"low-pass. {dc.ref} clamps to 0..3.3 V.\n"
           f"{cc.ref} couples to the ADC input (biased inside the PCM1808).", 1.27)
    s.text((215.9, 101.6 + 30.48),
           f"{u3.ref} PCM1808 shares BCK/LRCK with the DAC (I2S0 full duplex, ESP32 = master); SCKI = MCLK 256 fs\n"
           f"from GPIO11. MD0 = MD1 = 0 (slave), FMT = 0 (I2S). Needs 64 BCK per frame: run I2S with 32-bit slots.\n"
           f"VCC (analog, 4.5-5.5 V) from +5VA, VDD (digital) from 3.3 V.", 1.27)

    # mic header (I2S1)
    jm = s.P("Connector_Generic:Conn_01x06", "J", "I2S mic (INMP441 module)", HDR("1x06"), 93.98, 198.12,
             lcsc="C37208", mpn="2.54 mm 1x06 pin header, THT", role="MIC", ref_at=(90.17, 187.96), val_at=(90.17, 210.82))
    for pin, net in D.MIC.items():
        side = "left" if net in ("GND", "+3V3") else None
        s.stub(jm, pin, net, side=side)
    rmd = R(s, "100k", 119.38, 203.2, role="R_MICSD")
    s.stub(rmd, 1, "MIC_SD", L=3.81)
    s.PW((rmd, 2), "GND")
    cm_ = C(s, "100nF", 132.08, 203.2)
    s.PW((cm_, 1), "+3V3")
    s.PW((cm_, 2), "GND")
    s.text((45.72, 177.8), "Microphone (I2S1)", 2.0, True)
    s.text((45.72, 223.52),
           f"{jm.ref}: plug-in I2S MEMS mic module (INMP441 type) on a short cable, so the mic can sit at a\n"
           f"vent hole in the case. Pin 6 (GND) goes to the module's L/R pin (left slot). {rmd.ref}: 100k\n"
           f"pull-down on SD, as the INMP441 datasheet asks (SD is tri-stated in the other slot).", 1.27)
    return s


# ------------------------------------------------------------------ sheet 5: drivers
def sheet_drivers():
    s = Sheet("Drivers and I/O expander", "drivers.kicad_sch",
              "5. I/O expander, pull-low/drive-high drivers, LED buffer")
    EX, EY = 63.5, 88.9
    ue = s.P("Interface_Expansion:PCAL6416APW", "U", "TCA6416APWR", "Package_SO:TSSOP-24_4.4x7.8mm_P0.65mm", EX, EY,
             lcsc="C130203", role="EXPANDER", mpn="TI TCA6416APWR (NXP PCAL6416APW fits the same pads)",
             ref_at=(EX + 5.08, EY - 30.48), val_at=(EX + 5.08, EY + 30.48))
    for pin, net in (("22", "I2C_SCL"), ("23", "I2C_SDA"), ("1", "EXP_INT"), ("3", "EXP_RST_N")):
        s.stub(ue, pin, net, L=7.62)
    s.stub(ue, "21", "GND", L=7.62, side="left")
    pin_by_name = {p["name"]: num for num, p in ue.pins.items()}
    for port, net in D.EXPANDER.items():
        s.stub(ue, pin_by_name[port], net, L=7.62)
    s.PW((ue, "2"), "+3V3")
    s.PW((ue, "24"), "+3V3")
    s.PW((ue, "12"), "GND")
    for i in range(2):
        c = C(s, "100nF", 30.48 + i * 10.16, 45.72)
        s.PW((c, 1), "+3V3")
        s.PW((c, 2), "GND")
    s.text((22.86, 33.02), "At VDD(I2C) and VDD(P)", 1.27)
    # pull-ups
    for i, (net, val) in enumerate((("I2C_SDA", "4.7k"), ("I2C_SCL", "4.7k"), ("EXP_INT", "10k"), ("DH_OE_N", "10k"))):
        rr = R(s, val, 25.4 + i * 12.7, 137.16)
        s.PW((rr, 1), "+3V3")
        s.stub(rr, 2, net, L=3.81)
    s.text((20.32, 154.94), "I2C pull-ups (also serve the expansion header),\n"
                            "INT pull-up, and DH_OE_N pull-up: drive-high\n"
                            "outputs stay OFF (high-Z) until firmware enables them.", 1.27)
    s.text((20.32, 22.86), f"I/O expander {ue.ref} (TCA6416A): I2C address 0x20", 2.0, True)

    # pull-low drivers
    Y = 60.96
    pl = []
    for i in range(4):
        x0 = 121.92 + i * 71.12
        name = f"PL{i + 1}"
        a = s.N((x0, Y))
        s.L(a, f"{name}_CTL", 180)
        na = s.N((x0 + 5.08, Y), j=True)
        rg = R(s, "100R", x0 + 12.7, Y, h=True)
        s.W(a, na, (rg, 1))
        g = s.N((x0 + 20.32, Y), j=True)
        s.W((rg, 2), g)
        rpd = R(s, "100k", g.xy[0], Y + 7.62)
        s.W(g, (rpd, 1))
        s.PW((rpd, 2), "GND")
        q = s.P("Transistor_FET:2N7002", "Q", "2N7002", SOT23, x0 + 30.48, Y, lcsc="C8545",
                ref_at=(x0 + 35.56, Y - 1.27), val_at=(x0 + 35.56, Y + 1.27))
        s.W(g, (q, 1))
        s.PW((q, 2), "GND")
        dx, dy = q.pin(3)
        rs = R(s, "220R", dx + 7.62, dy - 5.08, h=True)
        s.W((q, 3), (dx, dy - 5.08), (rs, 1))
        o = s.N((dx + 15.24, dy - 5.08), j=True)
        s.W((rs, 2), o)
        pu = R(s, "10k", o.xy[0], o.xy[1] - 7.62, dnp=True)
        s.W(o, (pu, 2))
        s.PW((pu, 1), "+5V")
        e = s.N((o.xy[0] + 5.08, o.xy[1]))
        s.W(o, e)
        s.L(e, name, 0)
        rl, led = led_chain(s, na, na.xy[0], Y, "1k", "red")
        pl.append((rg, rpd, q, rs, pu, rl, led))
    rg, rpd, q, rs, pu, rl, led = pl[0]
    s.text((114.3, 22.86), "Pull-low drivers PL1-PL4 (open drain)", 2.0, True)
    s.text((114.3, 96.52),
           f"Gate from the expander through {rg.ref} (100R); {rpd.ref} (100k) holds the FET off at power-up and reset.\n"
           f"{rs.ref} (220R) in the drain limits current if a driver is patched onto a line that is driven high\n"
           f"(5 V / 220R = 23 mA). Pulling against the amp's 5.83k pull-up on J1-4 still gives < 0.2 V.\n"
           f"{pu.ref} (DNP): 10k pull-up pad, for a line that has no pull-up of its own.\n"
           f"Red LEDs show what firmware commands (they sit on the control line, not on the amp line).", 1.27)

    # 74AHCT244: drive-high drivers + front-panel LEDs
    AX, AY = 76.2, 205.74
    ub = s.P("74xx:74AHCT244", "U", "SN74AHCT244PWR", "Package_SO:TSSOP-20_4.4x6.5mm_P0.65mm", AX, AY,
             lcsc="C484743", role="AHCT", ref_at=(AX + 2.54, AY - 25.4), val_at=(AX + 2.54, AY + 25.4))
    bp = {p["name"]: num for num, p in ub.pins.items()}
    drv = {}
    for a_, y_, cnet, onet, rv in D.AHCT:
        s.stub(ub, bp[a_], cnet, L=7.62)
        s.stub(ub, bp[y_], onet + "_B", L=7.62)
        drv[onet] = rv
    s.stub(ub, bp["1OE"], "DH_OE_N", L=7.62)
    s.stub(ub, bp["2OE"], "GND", L=7.62, side="left")
    s.PW((ub, bp["VCC"]), "+5V")
    s.PW((ub, bp["GND"]), "GND")
    cb = C(s, "100nF", 101.6, 172.72)
    s.PW((cb, 1), "+5V")
    s.PW((cb, 2), "GND")
    s.text((96.52, 162.56), "At VCC", 1.27)
    # output resistors
    for i, (a_, y_, cnet, onet, rv) in enumerate(D.AHCT):
        y = 175.26 + i * 7.62
        rr = R(s, rv, 149.86, y, h=True)
        s.stub(rr, 1, onet + "_B", L=5.08)
        s.stub(rr, 2, onet, L=5.08)
    # input pull-downs
    for i, (a_, y_, cnet, onet, rv) in enumerate(D.AHCT):
        x = 190.5 + i * 10.16
        rr = R(s, D.AHCT_PULLDOWN.get(cnet, D.AHCT_PULLDOWN_DEFAULT), x, 190.5)
        s.stub(rr, 1, cnet, L=3.81)
        if cnet in D.AHCT_PULLDOWN:
            red_pd = rr.ref
        s.PW((rr, 2), "GND")
    # indicator LEDs for the drive-high controls
    for i in range(4):
        x = 284.48 + i * 12.7
        led_chain(s, None, x, 175.26, "1k", "red", net=f"DH{i + 1}_CTL")
    s.text((20.32, 167.64), f"{ub.ref}: 74AHCT244 on 5V", 2.0, True)
    s.text((185.42, 220.98),
           f"{ub.ref} runs on 5V; its TTL-level inputs take the expander's / ESP32's 3.3 V logic.\n"
           f"Channels 1A/1Y: drive-high drivers DH1-DH4. 1k in series limits current into a shorted or\n"
           f"mis-patched line (5 mA). Into J1-29 (~110k to amp ground) the line sits at ~4.9 V.\n"
           f"1OE comes from the expander and has a pull-up, so DH1-DH4 are high-Z until firmware\n"
           f"enables them; then each drives high or low. A line left high-Z can also be read back.\n"
           f"Channels 2A/2Y: the four front-panel LEDs, PWM from GPIO39/40/41/42 through 470R\n"
           f"(white LED ~2.9 V needs more than 3.3 V). Pull-downs keep every input low at boot; {red_pd} is 10k,\n"
           f"because GPIO39 (red) starts with the ESP32's own ~45k pull-up on.", 1.27)
    return s


# ------------------------------------------------------------------ sheet 6: inputs + front panel
def sheet_inputs():
    s = Sheet("Input channels and front panel", "inputs_panel.kicad_sch",
              "6. Input channels IN1-IN12, front panel J2")
    x0 = 30.48
    by_func = {f: n for n, f in D.PATCH}
    rows = []
    for k, name in enumerate(sorted(D.INPUTS, key=lambda n: int(n[2:]))):
        y = 33.02 + k * 17.78
        kind, where = D.INPUTS[name]
        a = s.N((x0, y))
        s.L(a, name, 180)
        nl = s.N((x0 + 7.62, y), j=True)
        fitted = name in D.INPUT_PULLUP_FITTED
        pval, why = D.INPUT_PULLUP_FITTED.get(name, (D.INPUT_PULLUP_PAD, ""))
        pu = R(s, pval, nl.xy[0], y - 7.62, dnp=not fitted)
        s.W(nl, (pu, 2))
        s.PW((pu, 1), "+3V3")
        rs = R(s, "20k", x0 + 17.78, y, h=True)
        s.W(a, nl, (rs, 1))
        ns = s.N((x0 + 30.48, y), j=True)
        s.W((rs, 2), ns)
        dc = s.P("Diode:BAT54S", "D", "BAT54S", SOT23, ns.xy[0], y + 7.62, r=180, lcsc="C7420333",
                 ref_at=(ns.xy[0] + 5.08, y + 11.43), val_at=(ns.xy[0] + 5.08, y + 13.97))
        s.W(ns, (dc, 3))
        s.PW((dc, 2), "+3V3", "left")
        ga = s.N((dc.pin(1)[0], y + 10.16))
        s.W((dc, 1), ga)
        s.PW(ga, "GND")
        n2 = s.N((x0 + 50.8, y), j=True)
        if name in D.INPUT_PULLDOWN:
            nd = s.N((x0 + 40.64, y), j=True)
            s.W(ns, nd)
            s.W(nd, n2)
        else:
            s.W(ns, n2)
        cf = C(s, "1nF", n2.xy[0], y + 7.62)
        s.W(n2, (cf, 1))
        s.PW((cf, 2), "GND")
        if name in D.INPUT_PULLDOWN:
            rdn = R(s, D.INPUT_PULLDOWN[name], nd.xy[0], y + 7.62, role=f"R_PD_{name}")
            s.W(nd, (rdn, 1))
            s.PW((rdn, 2), "GND")
        e = s.N((x0 + 58.42, y))
        s.W(n2, e)
        s.L(e, f"{name}_S", 0)
        dest = f"GPIO{where} (ADC1_CH{where - 1})" if kind == "gpio" else f"expander {where} (digital)"
        note = f"{dest}; default J1-{by_func[name]}"
        if why:
            note += f"; {pu.ref} {pval}: {why}"
        s.text((x0 + 78.74, y - 0.9), note, 1.27)
        rows.append((pu, rs, dc, cf))
    pu, rs, dc, cf = rows[0]
    s.text((25.4, 15.24), "Input channels: 20k series + BAT54S clamp + 1 nF", 2.0, True)
    s.text((25.4, 248.92),
           f"Each channel: {rs.ref}-style 20k limits current into the clamp ({dc.ref}) to < 0.2 mA, so 5V lines\n"
           f"(J1-1/2 have 13.8k pull-ups to 5V) are safe. Firmware switches the ESP32's own pull-up/pull-down\n"
           f"(~45k) and reads the ADC: weak vs strong levels, as on the rig. IN1-IN10 use ADC1 (GPIO1-10, in the\n"
           f"order that routes cleanly to the DevKit's pins); ADC2 stops while Wi-Fi is on. IN11/IN12: expander inputs.\n"
           f"1M pull-ups: an open input rests at about 3 V, not in the 1.4-2.0 V band that Espressif wants ADC pins kept\n"
           f"out of while the chip starts. 1nF at every ADC pin keeps Wi-Fi RF picked up by the cable out of the clamp\n"
           f"diodes and the ADC. IN11/IN12: 100k and 1M pull-downs, because the TCA6416A has no internal pulls.", 1.27)

    # front panel J2 + parallel 2.54 header
    j2 = s.P("debugboard:J2_FrontPanel_10", "J", "PicoBlade 10-pin", FP_J2, 228.6, 76.2, ref="J2",
             lcsc="C564042", mpn="Molex 53261-1071", role="J2", ref_at=(220.98, 48.26), val_at=(220.98, 104.14))
    for p in range(1, 11):
        net = D.J2_PADS[p]
        s.stub(j2, p, net, side="right" if net == "GND" else None)
    ja = s.P("Connector_Generic:Conn_01x10", "J", "Front panel (2.54 mm)", HDR("1x10"), 299.72, 76.2,
             lcsc="C57369", mpn="2.54 mm 1x10 pin header, THT", role="J2ALT", ref_at=(295.91, 60.96), val_at=(295.91, 93.98))
    for p in range(1, 11):
        net = D.PANEL[p]
        s.stub(ja, p, net, side="left" if net == "GND" else None)
    tp = s.P("Connector:TestPoint", "TP", "FP10", TP_FP, 327.66, 71.12, in_bom=False,
             ref_at=(330.2, 67.31), val_at=(330.2, 69.85))
    s.stub(tp, 1, "FP10")
    s.text((215.9, 33.02), "Front panel (takes the cable of the old J15007)", 2.0, True)
    s.text((215.9, 38.1), f"Wire numbers as on the old board: red wire = 10. {ja.ref} pin n = wire n; {j2.ref} pad n = wire 11 - n, because Molex\n"
                          "counts the socket's pads from the other end. Buttons switch to GND (6/7); LEDs: common cathode to GND.", 1.27)
    # buttons: 10k pull-up, 1k series to the expander
    for i, (fp, btn, what) in enumerate(D.BUTTONS):
        x = 220.98 + i * 50.8
        y = 139.7
        a = s.N((x, y))
        s.L(a, fp, 180)
        n = s.N((x + 5.08, y), j=True)
        pu = R(s, "10k", n.xy[0], y - 7.62)
        s.W(n, (pu, 2))
        s.PW((pu, 1), "+3V3")
        rs = R(s, "1k", x + 15.24, y, h=True)
        s.W(a, n, (rs, 1))
        e = s.N((x + 22.86, y))
        s.W((rs, 2), e)
        s.L(e, btn, 0)
        s.text((x - 5.08, y + 7.62), what, 1.27)
    s.text((215.9, 160.02),
           f"{j2.ref} takes the original cable. If it doesn't reach, the 2.54 mm header ({ja.ref}) is wired in\n"
           f"parallel for an extension lead. Buttons: 10k pull-up to 3.3V, 1k in series, to expander P1_1-P1_3\n"
           f"(pressed = 0, interrupt to the ESP32). LEDs: from the 74AHCT244 on sheet 5 through 470R.\n"
           f"Wire 10 (red) is unused on both old boards: test pad only.", 1.27)
    return s


def main(out):
    os.makedirs(out, exist_ok=True)
    sheets = [sheet_amp(), sheet_power(), sheet_mcu(), sheet_audio(), sheet_drivers(), sheet_inputs()]
    write_project(out, sheets, [
        (f"ESP32 debug board, rev {D.REV}", 3.0, True),
        ("Replaces the CPU board of a Sonos ZP120 / Connect:Amp while the remaining pins are learned in\n"
         "software. Keeps the unit's amplifier, power supply and front panel. Not affiliated with Sonos, Inc.", 1.8, False),
        ("Sits outside the case on standoffs, joined to the middle board by a 32-way 2.0 mm cable. Every amp\n"
         "signal line goes through a jumper patch panel, so pins can be re-mapped with a jumper lead.", 1.8, False),
        ("Parts: a plug-in ESP32-S3-DevKitC-1 (swap it if it gets fried), PCM5102A DAC, PCM1808 speaker-sense ADC,\n"
         "TCA6416A I/O expander, 74AHCT244 5V buffer, 4x 2N7002, 2x AP2112K-3.3 LDO. 5V comes from the amp or the\n"
         "DevKit's USB (jumper JP1). Every SMD part carries an LCSC number for JLCPCB assembly.", 1.8, False),
        ("Nets that cross sheets use global labels. J1 pin numbers follow docs/pin-map.md.", 1.8, False),
    ])
    root = open(os.path.join(out, "debugboard.kicad_sch")).read().split('(uuid "', 1)[1].split('"', 1)[0]
    pro = {"meta": {"filename": "debugboard.kicad_pro", "version": 1},
           "board": {"design_settings": {"rules": {"min_clearance": 0.2, "min_track_width": 0.2,
                                                    "min_through_hole_diameter": 0.3}}},
           "sheets": [[root, ""]]}
    open(os.path.join(out, "debugboard.kicad_pro"), "w").write(json.dumps(pro, indent=2) + "\n")
    write_library(os.path.join(out, "debugboard.kicad_sym"))
    open(os.path.join(out, "fp-lib-table"), "w").write(
        '(fp_lib_table\n  (lib (name "debugboard")(type "KiCad")(uri "${KIPRJMOD}/debugboard.pretty")'
        '(options "")(descr "Debug board footprints"))\n)\n')
    open(os.path.join(out, "sym-lib-table"), "w").write(
        '(sym_lib_table\n  (lib (name "debugboard")(type "KiCad")(uri "${KIPRJMOD}/debugboard.kicad_sym")'
        '(options "")(descr "Debug board parts"))\n)\n')
    n = export(os.path.join(out, "intent.json"), os.path.join(out, "roles.json"))
    print("schematic written to", out, f"({n} nets in the intent record)")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "../kicad")
