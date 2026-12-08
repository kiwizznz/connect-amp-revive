"""Builds the carrier KiCad 7 project (schematic + symbol/footprint libraries).

    python3 build_kicad.py ../kicad
"""
import os
import sys

import kisch
from kisch import Sheet, box_symbol, register, write_library, write_project
from sexp import Sym as S, dump
from design import (J1, PULLUP_3V3, OUTPUTS, INPUTS, I2S, PANEL, DEVKIT_J1, DEVKIT_J3, LVC244,
                    gpio_nets, check)

check()
NETS = gpio_nets()
G = 2.54

R0603 = "Resistor_SMD:R_0603_1608Metric"
C0603 = "Capacitor_SMD:C_0603_1608Metric"

# ------------------------------------------------------------------ custom symbols
J1_FUNC = {"pwr": "+5V", "gnd": "GND", "nc": "n.c.", "audio": "AUDIO", "out": "CTL OUT", "in": "STATUS IN"}
register("carrier:J1_Interconnect_2x16", box_symbol(
    "J1_Interconnect_2x16", "J", [], [(p, J1_FUNC[J1[p][0]]) for p in range(1, 33)], width=17.78,
    desc="2x16 2.0 mm socket to the middle-board 32-pin header (replaces the old J15503)"))
register("carrier:J2_FrontPanel_10", box_symbol(
    "J2_FrontPanel_10", "J", [], [(p, f"FP{p}") for p in range(1, 11)], width=12.7, pitch=5.08,
    desc="10-pin 1.25 mm front-panel ribbon socket (replaces the old J15007)"))
types = {}
for i, n in enumerate(DEVKIT_J1):
    types[i + 1] = {"3V3": "power_out", "5V": "power_in", "GND": "power_in"}.get(n, "bidirectional")
for i, n in enumerate(DEVKIT_J3):
    types[i + 23] = {"GND": "power_in"}.get(n, "bidirectional")
register("carrier:ESP32-S3-DevKitC-1", box_symbol(
    "ESP32-S3-DevKitC-1", "U", [(i + 1, n) for i, n in enumerate(DEVKIT_J1)],
    [(i + 23, n) for i, n in enumerate(DEVKIT_J3)], width=25.4, pin_types=types,
    desc="Espressif ESP32-S3-DevKitC-1(U) v1.1. Left = header J1, right = header J3"))
register("carrier:PCM5102A_Module", box_symbol(
    "PCM5102A_Module", "U", [(1, "VIN"), (2, "GND"), (3, "LCK"), (4, "DIN"), (5, "BCK"), (6, "SCK")],
    [(7, "LOUT"), (8, "AGND"), (9, "ROUT")], width=15.24,
    pin_types={1: "power_in", 2: "power_in", 8: "power_in"},
    desc="GY-PCM5102 style I2S DAC breakout"))

FP_DEVKIT = "carrier:ESP32-S3-DevKitC-1_Socket"
FP_DAC = "carrier:PCM5102A_Module"
FP_J1 = "Connector_PinSocket_2.00mm:PinSocket_2x16_P2.00mm_Vertical_SMD"
FP_J2 = "Connector_Molex:Molex_PicoBlade_53261-1071_1x10-1MP_P1.25mm_Horizontal"


def mpn(m):
    return {"MPN": m}


# ------------------------------------------------------------------ sheet 1: interconnect + power
def sheet_power():
    s = Sheet("Interconnect J1 and 5V input", "interconnect_power.kicad_sch",
              "1. Interconnect J1 and 5V input")
    j1 = s.part("carrier:J1_Interconnect_2x16", "J1", "2x16 2.0mm socket", FP_J1, 50.8, 101.6,
                fields=mpn("2.0 mm 2x16 SMD female socket, 4.2 mm tall (LCSC C3975180)"),
                ref_at=(43.18, 58.42), val_at=(43.18, 144.78))
    for p in range(1, 33):
        kind, desc = J1[p]
        x, y = j1.pin(p)
        e = (x + 5.08, y)
        if kind == "nc":
            s.nc((x, y))
        else:
            s.wire((x, y), e)
            if kind == "gnd":
                s.power(e, "GND", "right")
            elif kind == "pwr":
                s.label(e, "+5V_HDR", 0)
            elif kind == "audio":
                s.label(e, "AUDIO_A" if p == 12 else "AUDIO_B", 0)
            elif kind == "out":
                s.label(e, f"OUT_P{p}", 0)
            else:
                s.label(e, f"IN_P{p}", 0)
        s.text((x + 27.94, y - 0.9), desc, 1.27)
    s.text((25.4, 25.4), "J1 pin functions: see docs/pin-map.md for the evidence behind each one.", 2.0, True)

    # 5V path
    Y = 50.8
    s.text((205.74, 33.02), "5V input path", 2.0, True)
    s.label((210.82, Y), "+5V_HDR", 180)
    f1 = s.part("Device:Polyfuse", "F1", "PTC 1.1A hold", "Fuse:Fuse_1812_4532Metric", 226.06, Y, r=90,
                fields=mpn("Littelfuse 1812L110/16DR"), ref_at=(223.52, 46.99), val_at=(220.98, 55.88))
    s.wire((210.82, Y), (214.63, Y), f1.pin(1))
    s.power((214.63, Y), "PWR_FLAG", "up")
    A = (236.22, Y)
    s.wire(f1.pin(2), A)
    s.junction(A)
    d2 = s.part("Device:D_Zener", "D2", "SMAJ5.0A (TVS)", "Diode_SMD:D_SMA", 236.22, 60.96, r=270,
                ref_at=(238.76, 59.69), val_at=(238.76, 62.23))
    s.wire(A, d2.pin(1))
    s.power(d2.pin(2), "GND", "down")
    d1 = s.part("Device:D_Schottky", "D1", "SS34", "Diode_SMD:D_SMA", 246.38, Y, r=180,
                fields=mpn("SS34, 3A 40V Schottky"), ref_at=(244.48, 46.99), val_at=(243.84, 55.88))
    s.wire(A, d1.pin(2))
    B = (256.54, Y)
    s.wire(d1.pin(1), B)
    s.junction(B)
    c1 = s.part("Device:C_Polarized", "C1", "100uF 10V", "Capacitor_SMD:CP_Elec_6.3x5.4", 256.54, 60.96,
                ref_at=(259.08, 59.69), val_at=(259.08, 62.23))
    s.wire(B, c1.pin(1))
    s.power(c1.pin(2), "GND", "down")
    C = (269.24, Y)
    s.wire(B, C)
    s.junction(C)
    c2 = s.part("Device:C", "C2", "100nF", C0603, 269.24, 60.96, ref_at=(271.78, 59.69), val_at=(271.78, 62.23))
    s.wire(C, c2.pin(1))
    s.power(c2.pin(2), "GND", "down")
    s.wire(C, (276.86, Y), (284.48, Y))
    s.power((276.86, Y), "PWR_FLAG", "up")
    s.power((284.48, Y), "+5V", "up")
    s.wire((304.8, 60.96), (304.8, 66.04))
    s.power((304.8, 60.96), "PWR_FLAG", "up")
    s.power((304.8, 66.04), "GND", "down")
    s.text((205.74, 78.74),
           "+5V feeds U1 (DevKit 5V pin, which has its own 3.3V LDO) and U2 (DAC VIN).\n"
           "+3V3 comes from U1's 3V3 pins and feeds U3/U4 and the pull-ups.\n"
           "D1 stops the DevKit's USB 5V back-feeding the amp's 5V rail on the bench.\n"
           "F1 + D2: a fault on the carrier can't take down the amp's 5V rail.", 1.524)
    s.text((205.74, 109.22),
           "Ground: all eight ground pins (9, 10, 15, 16, 20, 23, 24, 25) join one GND pour.\n"
           "The old CPU board ties them together (0.1 ohm).", 1.524)
    s.text((205.74, 127.0),
           "Do not connect: 19 = +14VA rail for the old board's op-amps.\n"
           "26-28 = the amp board's own 3.3V rail (U1 makes its own 3.3V).", 1.524)
    return s


# ------------------------------------------------------------------ sheet 2: ESP32 + DAC
def sheet_mcu():
    s = Sheet("ESP32-S3 module and DAC", "mcu_dac.kicad_sch", "2. ESP32-S3 DevKit (U1) and DAC module (U2)")
    u1 = s.part("carrier:ESP32-S3-DevKitC-1", "U1", "ESP32-S3-DevKitC-1U-N8R2", FP_DEVKIT, 101.6, 127.0,
                fields=mpn("Espressif ESP32-S3-DevKitC-1U-N8R2 (N8 or N8R2 only)"),
                ref_at=(88.9, 96.52), val_at=(88.9, 157.48))

    def lab(name):
        if name == "3V3":
            return "+3V3"
        if name in ("5V", "GND"):
            return "+5V" if name == "5V" else "GND"
        if name.startswith("GPIO"):
            return NETS.get(int(name[4:]))
        return None

    for i, n in enumerate(DEVKIT_J1):
        x, y = u1.pin(i + 1)
        L = lab(n)
        if L is None:
            s.nc((x, y))
            continue
        e = (x - 5.08, y)
        s.wire((x, y), e)
        if L == "+3V3":
            s.power(e, "+3V3", "left")
        elif L == "+5V":
            s.power(e, "+5V", "left")
        elif L == "GND":
            s.power(e, "GND", "left")
        else:
            s.label(e, L, 180)
    for i, n in enumerate(DEVKIT_J3):
        x, y = u1.pin(i + 23)
        L = lab(n)
        if L is None:
            s.nc((x, y))
            note = {"GPIO43": "UART0 TX (console)", "GPIO44": "UART0 RX (console)", "GPIO0": "BOOT strap",
                    "GPIO45": "strap (VDD_SPI)", "GPIO19": "native USB D-", "GPIO20": "native USB D+"}.get(n)
            if note:
                s.text((x + 2.54, y - 0.9), note, 1.27)
            continue
        e = (x + 5.08, y)
        s.wire((x, y), e)
        if L == "GND":
            s.power(e, "GND", "right")
        else:
            s.label(e, L, 0)
    s.text((63.5, 165.1),
           "U1: use an N8R2 or N8 DevKit (quad or no PSRAM). Octal-PSRAM boards (R8, R16) take\n"
           "GPIO35-37, which the front panel uses. The -1U version has a u.FL antenna socket.\n"
           "Pinout from Espressif's v1.1 user guide. The RGB LED is on GPIO38 (v1.1) or GPIO48 (v1.0),\n"
           "both front-panel lines here, so it may flicker. GPIO46 is spare.", 1.524)

    # DAC
    u2 = s.part("carrier:PCM5102A_Module", "U2", "PCM5102A module", FP_DAC, 254.0, 101.6,
                fields=mpn("GY-PCM5102 style breakout"), ref_at=(246.38, 91.44), val_at=(246.38, 113.03))
    for num, L in ((1, "+5V"), (2, "GND"), (3, "I2S_LRCK"), (4, "I2S_DIN"), (5, "I2S_BCK"), (6, "GND")):
        x, y = u2.pin(num)
        e = (x - 5.08, y)
        s.wire((x, y), e)
        if L == "+5V":
            s.power(e, "+5V", "up")
        elif L == "GND":
            s.power(e, "GND", "left")
        else:
            s.label(e, L, 180)
    s.power(u2.pin(8), "GND", "right")
    for num, rs, rp, net, dy in ((7, "R1", "R3", "AUDIO_A", 0.0), (9, "R2", "R4", "AUDIO_B", 20.32)):
        x, y = u2.pin(num)
        yy = y + dy
        start = (x, y)
        if dy:
            s.wire(start, (x + 2.54, y), (x + 2.54, yy))
            start = (x + 2.54, yy)
        r = s.part("Device:R", rs, "1k", R0603, x + 10.16, yy, r=90, ref_at=(x + 8.89, yy - 3.81), val_at=(x + 8.89, yy + 2.54))
        s.wire(start, r.pin(1))
        n = (x + 20.32, yy)
        s.wire(r.pin(2), n)
        s.junction(n)
        pd = s.part("Device:R", rp, "1k", R0603, n[0], yy + 7.62, dnp=True, ref_at=(n[0] + 2.54, yy + 6.35),
                    val_at=(n[0] + 2.54, yy + 8.89))
        s.wire(n, pd.pin(1))
        s.power(pd.pin(2), "GND", "down")
        s.wire(n, (n[0] + 7.62, yy))
        s.label((n[0] + 7.62, yy), net, 0)
    s.text((236.22, 137.16),
           "U2 module jumpers: FLT=L, DEMP=L, XSMT=H, FMT=L (I2S). SCK (MCLK) tied to GND.\n"
           "Full scale 2.1 Vrms is ~6 dB hotter than the old DAC: firmware caps volume at -6 dB.\n"
           "Fit R3/R4 (1k) as well for a fixed -6 dB pad. The middle board's film caps block DC.\n"
           "Which of J1-12 / J1-14 is left vs right is unknown: swap in firmware.\n"
           "AGND joins the ground pour right at J1 pins 23-25.", 1.524)
    return s


# ------------------------------------------------------------------ sheet 3: control outputs
def sheet_outputs():
    s = Sheet("Control outputs", "control_outputs.kicad_sch", "3. Control outputs (open-drain)")
    guesses = {4: "amp mute or amp power", 5: "amp power or amp mute",
               29: "36V enable or PSU reset", 31: "PSU reset or 36V enable"}
    for i, (pin, gp, q, rg, rpd, rpu) in enumerate(OUTPUTS):
        x0 = 50.8 + i * 88.9
        Y = 101.6
        s.label((x0, Y), f"CTL_P{pin}", 180)
        r = s.part("Device:R", rg, "100R", R0603, x0 + 7.62, Y, r=90, ref_at=(x0 + 6.35, Y - 3.81), val_at=(x0 + 5.08, Y + 2.54))
        s.wire((x0, Y), r.pin(1))
        gn = (x0 + 17.78, Y)
        s.wire(r.pin(2), gn)
        s.junction(gn)
        pd = s.part("Device:R", rpd, "100k", R0603, gn[0], Y + 7.62, ref_at=(gn[0] + 2.54, Y + 6.35), val_at=(gn[0] + 2.54, Y + 8.89))
        s.wire(gn, pd.pin(1))
        s.power(pd.pin(2), "GND", "down")
        qq = s.part("Transistor_FET:2N7002", q, "2N7002", "Package_TO_SOT_SMD:SOT-23", x0 + 27.94, Y,
                    ref_at=(x0 + 33.02, Y - 1.27), val_at=(x0 + 33.02, Y + 1.27))
        s.wire(gn, qq.pin(1))
        s.power(qq.pin(2), "GND", "down")
        d = qq.pin(3)
        dn = (d[0], Y - 12.7)
        s.wire(d, dn)
        s.junction(dn)
        pu = s.part("Device:R", rpu, "10k", R0603, dn[0], Y - 20.32, dnp=True, ref_at=(dn[0] + 2.54, Y - 21.59),
                    val_at=(dn[0] + 2.54, Y - 19.05))
        s.wire(dn, pu.pin(2))
        s.power(pu.pin(1), "+5V", "up")
        s.wire(dn, (dn[0] + 7.62, dn[1]))
        s.label((dn[0] + 7.62, dn[1]), f"OUT_P{pin}", 0)
        s.text((x0 - 12.7, 127.0), f"J1-{pin}: {guesses[pin]}\n(GPIO{gp})", 1.524, True)
    s.text((38.1, 147.32),
           "Why open-drain: the old board drove pins 4 and 5 from a 74LVC06 (open-drain), and the amp side has its own\n"
           "pull-ups to 5V (5.83k on 4, 11.4k on 5). Pins 29 and 31 measure ~111k to 5V. A 2N7002 gives the amp the\n"
           "interface it was built for, and no 5V can reach the ESP32.\n\n"
           "Default state: the 100k pull-down keeps every gate low while the ESP32 boots or resets, so all four FETs are\n"
           "OFF. The control GPIOs avoid strapping and JTAG pins, which have internal pulls at reset.\n\n"
           "R13-R16 (DNP) are pads for a 10k pull-up, in case a line turns out to have none of its own.\n"
           "Polarity (which level mutes, which enables 36V) is set in firmware after the first powered test.", 1.524)
    return s


# ------------------------------------------------------------------ sheet 4: status inputs
def sheet_inputs():
    s = Sheet("Status inputs", "status_inputs.kicad_sch", "4. Status inputs (5V-tolerant buffers)")
    rn, pn = 17, 29
    for k, (pin, buf, ch, gp) in enumerate(INPUTS):
        x0 = 45.72
        Y = 33.02 + k * 15.24
        s.label((x0, Y), f"IN_P{pin}", 180)
        r = s.part("Device:R", f"R{rn}", "1k", R0603, x0 + 7.62, Y, r=90, ref_at=(x0 + 6.35, Y - 3.81), val_at=(x0 + 5.08, Y + 2.54))
        rn += 1
        s.wire((x0, Y), r.pin(1))
        n = (x0 + 17.78, Y)
        s.wire(r.pin(2), n)
        s.junction(n)
        pd = s.part("Device:R", f"R{pn}", "100k", R0603, n[0], Y + 7.62, ref_at=(n[0] + 2.54, Y + 6.35), val_at=(n[0] + 2.54, Y + 8.89))
        pn += 1
        s.wire(n, pd.pin(1))
        s.power(pd.pin(2), "GND", "down")
        s.wire(n, (n[0] + 10.16, Y))
        s.label((n[0] + 10.16, Y), f"BUF_P{pin}", 0)

    # pull-ups
    for i, pin in enumerate(PULLUP_3V3):
        x = 116.84 + i * 15.24
        r = s.part("Device:R", f"R{41 + i}", "10k", R0603, x, 233.68, ref_at=(x + 2.54, 232.41), val_at=(x + 2.54, 234.95))
        s.power(r.pin(1), "+3V3", "up")
        s.wire(r.pin(2), (x, 243.84))
        s.label((x, 243.84), f"IN_P{pin}", 270)
    s.text((111.76, 213.36), "Pull-ups for the open-collector PSU status lines", 1.524, True)

    # buffers
    for ref, Y in (("U3", 76.2), ("U4", 167.64)):
        u = s.part("74xx:74HC244", ref, "SN74LVC244A", "Package_SO:SOIC-20W_7.5x12.8mm_P1.27mm", 203.2, Y,
                   fields=mpn("TI SN74LVC244ADWR"), ref_at=(205.74, Y - 24.13), val_at=(205.74, Y + 24.13))
        rows = {ch: (pin, gp) for pin, b, ch, gp in INPUTS if b == ref}
        for ch in ("1A1", "1A2", "1A3", "1A4", "2A1", "2A2", "2A3", "2A4"):
            a = u.pin(LVC244[ch])
            yp = u.pin(LVC244[ch.replace("A", "Y")])
            if ch in rows:
                pin, gp = rows[ch]
                s.wire(a, (a[0] - 5.08, a[1]))
                s.label((a[0] - 5.08, a[1]), f"BUF_P{pin}", 180)
                s.wire(yp, (yp[0] + 5.08, yp[1]))
                s.label((yp[0] + 5.08, yp[1]), f"STAT_P{pin}", 0)
            else:
                s.wire(a, (a[0] - 5.08, a[1]))
                s.power((a[0] - 5.08, a[1]), "GND", "left")
                s.nc(yp)
        for oe in ("1OE", "2OE"):
            a = u.pin(LVC244[oe])
            s.wire(a, (a[0] - 5.08, a[1]))
            s.power((a[0] - 5.08, a[1]), "GND", "left")
        s.power(u.pin(20), "+3V3", "up")
        s.power(u.pin(10), "GND", "down")
        c = s.part("Device:C", "C3" if ref == "U3" else "C4", "100nF", C0603, 238.76, Y, ref_at=(241.3, Y - 1.27), val_at=(241.3, Y + 1.27))
        s.power(c.pin(1), "+3V3", "up")
        s.power(c.pin(2), "GND", "down")
    s.text((259.08, 40.64),
           "LVC inputs take up to 5.5 V even on a 3.3 V supply (and unpowered),\n"
           "so the amp's 5V-level status lines can't reach the ESP32. The old\n"
           "board did the same with its 74LVC06 on pins 1 and 6.\n\n"
           "1k limits current from a hot-plug or ESD spike. 100k holds an\n"
           "unused or floating line at a clean 0.\n\n"
           "Pins 3, 30, 32 go to the PSU's LM339 comparators (open-collector),\n"
           "so they get 10k pull-ups.\n\n"
           "The unknown lines (2, 11, 13, 17, 18, 21, 22) are read-only here.\n"
           "If 11/13 turn out to be I2C, that's a rev B change.\n\n"
           "Symbol: 74HC244 (same pinout); fit SN74LVC244A. Channels on the\n"
           "symbol are numbered 0-3; the docs number them 1-4.", 1.524)
    return s


# ------------------------------------------------------------------ sheet 5: front panel
def sheet_panel():
    s = Sheet("Front panel", "front_panel.kicad_sch", "5. Front-panel ribbon J2")
    j2 = s.part("carrier:J2_FrontPanel_10", "J2", "PicoBlade 10-pin", FP_J2, 63.5, 101.6,
                fields=mpn("Molex 53261-1071"), ref_at=(55.88, 73.66), val_at=(55.88, 129.54))
    for p in range(1, 11):
        x, y = j2.pin(p)
        r = s.part("Device:R", f"R{43 + p}", "330R", R0603, x + 12.7, y, r=90, ref_at=(x + 11.43, y - 2.54), val_at=(x + 16.51, y + 0.635))
        s.wire((x, y), r.pin(1))
        s.wire(r.pin(2), (x + 25.4, y))
        s.label((x + 25.4, y), f"FP{p}", 0)
        s.text((x + 45.72, y - 0.9), f"GPIO{PANEL[p]}", 1.27)
    s.text((152.4, 76.2),
           "The ribbon's pinout isn't mapped yet. It carries three buttons (play/mute, volume up,\n"
           "volume down), the status LED, and supply/ground. Every wire gets its own GPIO through 330R:\n"
           "- a button pin reads with an internal pull-up and shows 0 when pressed;\n"
           "- a ground pin reads 0 all the time; a supply pin is driven by firmware;\n"
           "- an LED pin lights when driven; 330R keeps it under 10 mA.\n\n"
           "Firmware's 'panel learn' mode walks the ten lines and reports what it finds.\n"
           "If the LED needs 5V or more than ~10 mA (the old board has four PNP drivers by this\n"
           "connector), rev B adds drivers.", 1.524)
    return s


# ------------------------------------------------------------------ footprints
def kmod(name, pads, rect, texts, desc):
    """pads: (num, x, y, shape, size, drill). rect: (x0, y0, x1, y1) body outline."""
    x0, y0, x1, y1 = rect
    fp = [S("footprint"), name, [S("version"), 20221018], [S("generator"), S("carrier_gen")], [S("layer"), "F.Cu"],
          [S("descr"), desc], [S("attr"), S("through_hole")],
          [S("fp_text"), S("reference"), "REF**", [S("at"), x0, y0 - 1.5], [S("layer"), "F.SilkS"],
           [S("effects"), [S("font"), [S("size"), 1, 1], [S("thickness"), 0.15]], [S("justify"), S("left")]]],
          [S("fp_text"), S("value"), name, [S("at"), x0, y1 + 1.5], [S("layer"), "F.Fab"],
           [S("effects"), [S("font"), [S("size"), 1, 1], [S("thickness"), 0.15]], [S("justify"), S("left")]]]]
    for layer, w, grow in (("F.SilkS", 0.12, 0), ("F.Fab", 0.1, 0), ("F.CrtYd", 0.05, 0.5)):
        fp.append([S("fp_rect"), [S("start"), x0 - grow, y0 - grow], [S("end"), x1 + grow, y1 + grow],
                   [S("stroke"), [S("width"), w], [S("type"), S("solid")]], [S("fill"), S("none")], [S("layer"), layer]])
    for t, x, y in texts:
        fp.append([S("fp_text"), S("user"), t, [S("at"), x, y], [S("layer"), "F.SilkS"],
                   [S("effects"), [S("font"), [S("size"), 1, 1], [S("thickness"), 0.15]]]])
    for num, x, y, shape, size, drill in pads:
        fp.append([S("pad"), str(num), S("thru_hole"), S(shape), [S("at"), x, y], [S("size"), size, size],
                   [S("drill"), drill], [S("layers"), "*.Cu", "*.Mask"]])
    return dump(fp) + "\n"


def write_footprints(d):
    os.makedirs(d, exist_ok=True)
    # DevKit: J1 row (pads 1-22) and J3 row (pads 23-44), 25.4 mm apart (measure your board: some
    # drawings show 22.86 mm). Pin 1 of both rows sits at the antenna end; USB-C at the other end.
    pads = []
    for i in range(22):
        pads.append((i + 1, i * 2.54, 0.0, "rect" if i == 0 else "circle", 1.7, 1.0))
        pads.append((i + 23, i * 2.54, -25.4, "rect" if i == 0 else "circle", 1.7, 1.0))
    open(os.path.join(d, "ESP32-S3-DevKitC-1_Socket.kicad_mod"), "w").write(kmod(
        "ESP32-S3-DevKitC-1_Socket", pads, (-6.0, -27.4, 57.0, 2.0),
        [("ANTENNA END", 4.0, -12.7), ("USB END", 50.0, -12.7)],
        "ESP32-S3-DevKitC-1(U) on 2x 1x22 2.54 mm headers. Body 63 x 29 mm approx. VERIFY row spacing and outline"))
    # DAC module: control header 1x6 (VIN GND LCK DIN BCK SCK); line-out pads LOUT AGND ROUT.
    pads = [(i + 1, i * 2.54, 0.0, "rect" if i == 0 else "circle", 1.7, 1.0) for i in range(6)]
    pads += [(7, 0.0, -17.78, "rect", 1.7, 1.0), (8, 2.54, -17.78, "circle", 1.7, 1.0), (9, 5.08, -17.78, "circle", 1.7, 1.0)]
    open(os.path.join(d, "PCM5102A_Module.kicad_mod"), "w").write(kmod(
        "PCM5102A_Module", pads, (-3.0, -20.0, 16.0, 2.0), [("DAC", 8.0, -9.0)],
        "GY-PCM5102 style breakout: 1x6 control header + L/G/R line out. PLACEHOLDER geometry: measure the module"))


def main(out):
    os.makedirs(out, exist_ok=True)
    sheets = [sheet_power(), sheet_mcu(), sheet_outputs(), sheet_inputs(), sheet_panel()]
    write_project(out, sheets, [
        ("ESP32 carrier board, rev A (draft for review)", 3.0, True),
        ("Replaces the CPU board of a Sonos ZP120 / Connect:Amp. Keeps the unit's amplifier,\n"
         "power supply and front panel. Not affiliated with Sonos, Inc.", 1.8, False),
        ("Parts: ESP32-S3-DevKitC-1U (U1), PCM5102A DAC module (U2), 2x SN74LVC244A (U3, U4),\n"
         "4x 2N7002 (Q1-Q4), 5V input protection (F1, D1, D2), passives.", 1.8, False),
        ("Nets that cross sheets use global labels. J1 pin numbers follow docs/pin-map.md.\n"
         "Custom symbols/footprints are in carrier.kicad_sym and carrier.pretty (project-local).", 1.8, False),
        ("Still placeholder: DevKit row spacing and DAC module footprint (measure the real parts),\n"
         "and the whole PCB placement (not routed).", 1.8, False),
    ])
    root = open(os.path.join(out, "carrier.kicad_sch")).read().split('(uuid "', 1)[1].split('"', 1)[0]
    import json
    pro = {"meta": {"filename": "carrier.kicad_pro", "version": 1},
           "board": {"design_settings": {"rules": {"min_clearance": 0.2, "min_track_width": 0.2,
                                                    "min_through_hole_diameter": 0.3}}},
           "sheets": [[root, ""]]}
    open(os.path.join(out, "carrier.kicad_pro"), "w").write(json.dumps(pro, indent=2) + "\n")
    write_library(os.path.join(out, "carrier.kicad_sym"))
    write_footprints(os.path.join(out, "carrier.pretty"))
    open(os.path.join(out, "sym-lib-table"), "w").write(
        '(sym_lib_table\n  (lib (name "carrier")(type "KiCad")(uri "${KIPRJMOD}/carrier.kicad_sym")(options "")(descr "Carrier board parts"))\n)\n')
    open(os.path.join(out, "fp-lib-table"), "w").write(
        '(fp_lib_table\n  (lib (name "carrier")(type "KiCad")(uri "${KIPRJMOD}/carrier.pretty")(options "")(descr "Carrier board parts"))\n)\n')
    print("schematic written to", out)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "../kicad")
