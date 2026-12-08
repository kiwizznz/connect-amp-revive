"""Builds the carrier KiCad 7 project (schematic + symbol/footprint libraries).

    python3 build_kicad.py ../kicad
"""
import os
import sys

import kisch
from kisch import Sheet, box_symbol, register, write_library, write_project
from sexp import Sym as S, dump
from design import (J1, PULLUP_3V3, OUTPUTS, INPUTS, I2S, PANEL, LVC244, DAC_XSMT, RESERVED,
                    gpio_nets, check)

check()
NETS = gpio_nets()
G = 2.54

R0603 = "Resistor_SMD:R_0603_1608Metric"
C0603 = "Capacitor_SMD:C_0603_1608Metric"
C0805 = "Capacitor_SMD:C_0805_2012Metric"

# ------------------------------------------------------------------ custom symbols
J1_FUNC = {"pwr": "+5V", "gnd": "GND", "nc": "n.c.", "audio": "AUDIO", "out": "CTL OUT", "in": "STATUS IN"}
register("carrier:J1_Interconnect_2x16", box_symbol(
    "J1_Interconnect_2x16", "J", [], [(p, J1_FUNC[J1[p][0]]) for p in range(1, 33)], width=17.78,
    desc="2x16 2.0 mm socket to the middle-board 32-pin header (replaces the old J15503)"))
register("carrier:J2_FrontPanel_10", box_symbol(
    "J2_FrontPanel_10", "J", [], [(p, f"FP{p}") for p in range(1, 11)], width=12.7, pitch=5.08,
    desc="10-pin 1.25 mm front-panel ribbon socket (replaces the old J15007)"))
FP_J1 = "Connector_PinSocket_2.00mm:PinSocket_2x16_P2.00mm_Vertical_SMD"
FP_J2 = "Connector_Molex:Molex_PicoBlade_53261-1071_1x10-1MP_P1.25mm_Horizontal"
FP_SW = "Button_Switch_SMD:SW_Push_1P1T_XKB_TS-1187A"
FP_USB = "Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12"


def lc(code, **kw):
    """LCSC part number (JLCPCB assembly) as a symbol field."""
    d = {"LCSC": code}
    d.update(kw)
    return d


def mpn(m):
    return {"MPN": m}


# ------------------------------------------------------------------ sheet 1: interconnect + power
def sheet_power():
    s = Sheet("Interconnect J1 and 5V input", "interconnect_power.kicad_sch",
              "1. Interconnect J1 and 5V input")
    j1 = s.part("carrier:J1_Interconnect_2x16", "J1", "2x16 2.0mm socket", FP_J1, 50.8, 101.6,
                fields=lc("C3975180", MPN="2.0 mm 2x16 SMD female socket, 4.2 mm tall"),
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

    # 5V path: header 5V -> F1 -> D2 (TVS) -> D1 -> +5V; USB VBUS -> D3 -> +5V (diode-OR, see sheet 2)
    Y = 50.8
    s.text((205.74, 33.02), "5V input path and 3.3V regulator", 2.0, True)
    s.label((210.82, Y), "+5V_HDR", 180)
    f1 = s.part("Device:Polyfuse", "F1", "PTC 1.1A hold", "Fuse:Fuse_1206_3216Metric", 226.06, Y, r=90,
                fields=lc("C20801"), ref_at=(223.52, 46.99), val_at=(220.98, 55.88))
    s.wire((210.82, Y), (214.63, Y), f1.pin(1))
    s.power((214.63, Y), "PWR_FLAG", "up")
    A = (236.22, Y)
    s.wire(f1.pin(2), A)
    s.junction(A)
    d2 = s.part("Device:D_Zener", "D2", "SMAJ5.0A (TVS)", "Diode_SMD:D_SMA", 236.22, 60.96, r=270,
                fields=lc("C113952"), ref_at=(238.76, 59.69), val_at=(238.76, 62.23))
    s.wire(A, d2.pin(1))
    s.power(d2.pin(2), "GND", "down")
    d1 = s.part("Device:D_Schottky", "D1", "SS14", "Diode_SMD:D_SMA", 246.38, Y, r=180,
                fields=lc("C2480"), ref_at=(244.48, 46.99), val_at=(243.84, 55.88))
    s.wire(A, d1.pin(2))
    B = (256.54, Y)
    s.wire(d1.pin(1), B)
    s.junction(B)
    c1 = s.part("Device:C", "C1", "22uF 10V", C0805, 256.54, 60.96, fields=lc("C45783"),
                ref_at=(259.08, 59.69), val_at=(259.08, 62.23))
    s.wire(B, c1.pin(1))
    s.power(c1.pin(2), "GND", "down")
    C = (269.24, Y)
    s.wire(B, C)
    s.junction(C)
    c2 = s.part("Device:C", "C2", "100nF", C0603, 269.24, 60.96, fields=lc("C14663"),
                ref_at=(271.78, 59.69), val_at=(271.78, 62.23))
    s.wire(C, c2.pin(1))
    s.power(c2.pin(2), "GND", "down")
    s.wire(C, (276.86, Y), (284.48, Y))
    s.power((276.86, Y), "PWR_FLAG", "up")
    s.power((284.48, Y), "+5V", "up")
    s.wire((304.8, 60.96), (304.8, 66.04))
    s.power((304.8, 60.96), "PWR_FLAG", "up")
    s.power((304.8, 66.04), "GND", "down")

    # 3.3V LDO
    Y2 = 101.6
    u5 = s.part("Regulator_Linear:AP2112K-3.3", "U5", "AP2112K-3.3", "Package_TO_SOT_SMD:SOT-23-5", 254.0, Y2,
                fields=lc("C51118"), ref_at=(250.19, Y2 - 6.35), val_at=(250.19, Y2 + 8.89))
    vin = u5.pin(1)
    en = u5.pin(3)
    vo = u5.pin(5)
    P = (233.68, vin[1])
    s.power((P[0], P[1] - 5.08), "+5V", "up")
    s.wire((P[0], P[1] - 5.08), P, vin)
    s.junction(P)
    s.wire(en, (P[0] + 5.08, en[1]), (P[0] + 5.08, vin[1]))
    s.junction((P[0] + 5.08, vin[1]))
    c5 = s.part("Device:C", "C5", "10uF", C0805, P[0], P[1] + 10.16, fields=lc("C15850"),
                ref_at=(P[0] - 7.62, P[1] + 8.89), val_at=(P[0] - 7.62, P[1] + 11.43))
    s.wire(P, c5.pin(1))
    s.power(c5.pin(2), "GND", "down")
    s.power(u5.pin(2), "GND", "down")
    Q = (271.78, vo[1])
    s.wire(vo, Q)
    s.junction(Q)
    c6 = s.part("Device:C", "C6", "10uF", C0805, Q[0], Q[1] + 10.16, fields=lc("C15850"),
                ref_at=(Q[0] + 2.54, Q[1] + 8.89), val_at=(Q[0] + 2.54, Q[1] + 11.43))
    s.wire(Q, c6.pin(1))
    s.power(c6.pin(2), "GND", "down")
    s.wire(Q, (281.94, Q[1]))
    s.power((281.94, Q[1]), "+3V3", "up")
    s.text((205.74, 127.0),
           "+5V feeds U5 (3.3V LDO, 600 mA, 0.25 V dropout) and nothing else.\n"
           "+3V3 feeds the ESP32 module, the DAC, U3/U4 and the pull-ups.\n"
           "D1 and D3 form a diode-OR: the amp's 5V or USB 5V can run the board, and\n"
           "neither can back-feed the other. +5V sits ~0.4 V below the source, which\n"
           "the LDO doesn't mind (it needs 3.55 V).\n"
           "F1 + D2: a fault on the carrier can't take down the amp's 5V rail.", 1.524)
    s.text((205.74, 165.1),
           "Ground: all eight ground pins (9, 10, 15, 16, 20, 23, 24, 25) join one GND pour.\n"
           "The old CPU board ties them together (0.1 ohm).", 1.524)
    s.text((205.74, 180.34),
           "Do not connect: 19 = +14VA rail for the old board's op-amps.\n"
           "26-28 = the amp board's own 3.3V rail (U5 makes our own).", 1.524)
    return s


# ------------------------------------------------------------------ sheet 2: ESP32 module, USB, buttons
def sheet_mcu():
    s = Sheet("ESP32-S3 module, USB and buttons", "mcu_usb.kicad_sch", "2. ESP32-S3 module (U1), USB-C (J3), BOOT/RESET")
    u1 = s.part("RF_Module:ESP32-S3-WROOM-1", "U1", "ESP32-S3-WROOM-1U-N8R2", "RF_Module:ESP32-S3-WROOM-1U",
                127.0, 127.0, fields=lc("C3013944"), ref_at=(116.84, 93.98), val_at=(116.84, 160.02))
    special = {"EN": "ESP_EN", "IO0": "ESP_BOOT", "IO19": "USB_DN", "IO20": "USB_DP", f"IO{DAC_XSMT}": "DAC_XSMT",
               "TXD0": "UART_TX", "RXD0": "UART_RX"}
    for num, p in u1.pins.items():
        if p["hidden"]:
            continue
        nm = p["name"]
        x, y = u1.pin(num)
        if nm == "GND":
            s.power((x, y), "GND", "down")
            continue
        if nm == "3V3":
            s.power((x, y), "+3V3", "up")
            continue
        L = special.get(nm)
        if L is None and nm.startswith("IO"):
            L = NETS.get(int(nm[2:]))
        left = p["x"] < 0
        if L is None:
            s.nc((x, y))
            g = int(nm[2:])
            if g in RESERVED:
                s.text((x + 2.54, y - 0.9), RESERVED[g], 1.27)
            continue
        e = (x - 5.08, y) if left else (x + 5.08, y)
        s.wire((x, y), e)
        s.label(e, L, 180 if left else 0)
    # module decoupling
    for ref, val, code, fp, x in (("C7", "10uF", "C15850", C0805, 154.94), ("C8", "100nF", "C14663", C0603, 167.64)):
        c = s.part("Device:C", ref, val, fp, x, 68.58, fields=lc(code), ref_at=(x + 2.54, 67.31), val_at=(x + 2.54, 69.85))
        s.power(c.pin(1), "+3V3", "up")
        s.power(c.pin(2), "GND", "down")
    s.text((147.32, 55.88), "Next to U1 pin 2", 1.27)

    # RESET: EN with 10k pull-up and 1uF (Espressif reference RC), button to GND
    X = 45.72
    s.label((X + 10.16, 76.2), "ESP_EN", 0)
    r = s.part("Device:R", "R54", "10k", R0603, X, 66.04, fields=lc("C25804"), ref_at=(X + 2.54, 64.77), val_at=(X + 2.54, 67.31))
    s.power(r.pin(1), "+3V3", "up")
    s.wire(r.pin(2), (X, 76.2), (X + 10.16, 76.2))
    s.junction((X, 76.2))
    c = s.part("Device:C", "C18", "1uF", C0603, X, 86.36, fields=lc("C15849"), ref_at=(X + 2.54, 85.09), val_at=(X + 2.54, 87.63))
    s.wire((X, 76.2), c.pin(1))
    s.power(c.pin(2), "GND", "down")
    sw = s.part("Switch:SW_Push", "SW2", "RESET", FP_SW, X - 12.7, 76.2, fields=lc("C318884"),
                ref_at=(X - 15.24, 71.12), val_at=(X - 15.24, 80.01))
    s.wire(sw.pin(2), (X, 76.2))
    s.power(sw.pin(1), "GND", "left")
    # BOOT: IO0 with 10k pull-up, button to GND
    Yb = 116.84
    s.label((X + 10.16, Yb), "ESP_BOOT", 0)
    r = s.part("Device:R", "R55", "10k", R0603, X, Yb - 10.16, fields=lc("C25804"), ref_at=(X + 2.54, Yb - 11.43), val_at=(X + 2.54, Yb - 8.89))
    s.power(r.pin(1), "+3V3", "up")
    s.wire(r.pin(2), (X, Yb), (X + 10.16, Yb))
    s.junction((X, Yb))
    sw = s.part("Switch:SW_Push", "SW1", "BOOT", FP_SW, X - 12.7, Yb, fields=lc("C318884"),
                ref_at=(X - 15.24, Yb - 5.08), val_at=(X - 15.24, Yb + 3.81))
    s.wire(sw.pin(2), (X, Yb))
    s.power(sw.pin(1), "GND", "left")
    s.text((25.4, 129.54), "To load firmware by hand: hold BOOT, tap RESET, release BOOT.\n"
                           "Normally not needed: the native USB port resets the chip itself.", 1.27)

    # UART test pads (not fitted)
    j4 = s.part("Connector_Generic:Conn_01x04", "J4", "UART (not fitted)", "Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical",
                50.8, 160.02, dnp=True, ref_at=(48.26, 151.13), val_at=(48.26, 168.91))
    for num, L in ((1, "UART_TX"), (2, "UART_RX"), (3, "GND"), (4, "+3V3")):
        x, y = j4.pin(num)
        e = (x - 7.62, y)
        s.wire((x, y), e)
        if L == "GND":
            s.power(e, "GND", "left")
        elif L == "+3V3":
            s.power(e, "+3V3", "left")
        else:
            s.label(e, L, 180)

    # USB-C
    j3 = s.part("Connector:USB_C_Receptacle_USB2.0_16P", "J3", "USB-C", FP_USB, 228.6, 101.6, fields=lc("C165948"),
                ref_at=(220.98, 73.66), val_at=(220.98, 129.54))
    s.power(j3.pin("A1"), "GND", "down")
    s.power(j3.pin("S1"), "GND", "down")
    for p in ("A8", "B8"):
        s.nc(j3.pin(p))
    vb = j3.pin("A4")
    # CC pull-downs
    for p, ref, dx in (("A5", "R56", 12.7), ("B5", "R57", 20.32)):
        x, y = j3.pin(p)
        xx = x + dx
        s.wire((x, y), (xx, y))
        r = s.part("Device:R", ref, "5.1k", R0603, xx, y + 25.4, fields=lc("C23186"), ref_at=(xx + 2.54, y + 24.13), val_at=(xx + 2.54, y + 26.67))
        s.wire((xx, y), r.pin(1))
        s.power(r.pin(2), "GND", "down")
    # D+ / D- (both rows joined at the connector)
    dp_a, dp_b, dn_a, dn_b = j3.pin("A6"), j3.pin("B6"), j3.pin("A7"), j3.pin("B7")
    xj = dp_a[0] + 5.08
    s.wire(dn_a, (xj, dn_a[1]), (xj, dn_b[1]))
    s.wire(dn_b, (xj, dn_b[1]))
    s.junction((xj, dn_b[1]))
    xk = dp_a[0] + 7.62
    s.wire(dp_a, (xk, dp_a[1]), (xk, dp_b[1]))
    s.wire(dp_b, (xk, dp_b[1]))
    s.junction((xk, dp_b[1]))
    u6 = s.part("Power_Protection:USBLC6-2SC6", "U6", "USBLC6-2SC6", "Package_TO_SOT_SMD:SOT-23-6", 284.48, 101.6,
                fields=lc("C7519"), ref_at=(287.02, 91.44), val_at=(287.02, 111.76))
    # I/O1 = D-, I/O2 = D+
    s.wire((xj, dn_b[1]), (xj, 116.84), (271.78, 116.84), (271.78, u6.pin(1)[1]), u6.pin(1))
    s.wire((xk, dp_b[1]), (xk, 119.38), (274.32, 119.38), (274.32, u6.pin(3)[1]), u6.pin(3))
    for pn, L in ((6, "USB_DN"), (4, "USB_DP")):
        x, y = u6.pin(pn)
        s.wire((x, y), (x + 7.62, y))
        s.label((x + 7.62, y), L, 0)
    s.power(u6.pin(2), "GND", "down")
    V = (264.16, vb[1])
    s.wire(vb, V)
    s.junction(V)
    s.wire(V, (264.16, 76.2), (284.48, 76.2), u6.pin(5))
    d3 = s.part("Device:D_Schottky", "D3", "SS14", "Diode_SMD:D_SMA", 264.16, 63.5, r=90, fields=lc("C2480"),
                ref_at=(266.7, 62.23), val_at=(266.7, 64.77))
    s.wire((264.16, 76.2), d3.pin(2))
    s.power(d3.pin(1), "+5V", "up")
    s.text((213.36, 139.7),
           "USB-C goes straight to the S3's native USB (GPIO19/20): flashing and serial console,\n"
           "no USB-UART chip. 5.1k on CC1/CC2 asks the host for 5V. U6 clamps ESD on D+/D-.\n"
           "D3 lets USB power the board on the bench without feeding the amp's 5V rail.", 1.524)
    s.text((101.6, 170.18),
           "U1: ESP32-S3-WROOM-1U-N8R2 (8 MB flash, 2 MB quad PSRAM). Not an R8/R16 version:\n"
           "octal PSRAM takes GPIO35-37, which the front panel uses.\n"
           "-1U = u.FL antenna socket: needs a u.FL-to-SMA pigtail and an antenna outside the case.\n"
           "GPIO46 (DAC_XSMT) is a boot strap that must be low for download mode; R58 holds it low.", 1.524)
    return s


# ------------------------------------------------------------------ sheet 3: DAC
def sheet_dac():
    s = Sheet("Audio DAC", "dac.kicad_sch", "3. Audio DAC (U2, PCM5102A)")
    u2 = s.part("Audio:PCM5102A", "U2", "PCM5102APWR", "Package_SO:TSSOP-20_4.4x6.5mm_P0.65mm", 152.4, 106.68,
                fields=lc("C107671"), ref_at=(157.48, 86.36), val_at=(157.48, 127.0))
    for num, L in ((13, "I2S_BCK"), (14, "I2S_DIN"), (15, "I2S_LRCK"), (17, "DAC_XSMT")):
        x, y = u2.pin(num)
        s.wire((x, y), (x - 10.16, y))
        s.label((x - 10.16, y), L, 180)
    for num in (12, 10, 11, 16):   # SCK, DEMP, FLT, FMT -> GND
        x, y = u2.pin(num)
        s.wire((x, y), (x - 5.08, y))
        s.power((x - 5.08, y), "GND", "left")
    # XSMT pull-down
    x, y = u2.pin(17)
    xs = x - 7.62
    s.junction((xs, y))
    r = s.part("Device:R", "R58", "100k", R0603, xs, y + 10.16, fields=lc("C25803"), ref_at=(xs - 7.62, y + 8.89), val_at=(xs - 7.62, y + 11.43))
    s.wire((xs, y), r.pin(1))
    s.power(r.pin(2), "GND", "down")
    for num in (19, 3, 9):
        s.power(u2.pin(num), "GND", "down")
    # supplies: CPVDD, DVDD, AVDD to +3V3; a 100nF per pin (placed at the pins on the PCB) and one shared 10uF
    for num in (1, 20, 8):
        x, y = u2.pin(num)
        s.wire((x, y), (x, y - 5.08))
        s.power((x, y - 5.08), "+3V3", "up")
    for i, (ref, val, code, fp) in enumerate((("C9", "100nF", "C14663", C0603), ("C10", "100nF", "C14663", C0603),
                                              ("C11", "100nF", "C14663", C0603), ("C12", "10uF", "C15850", C0805))):
        cx = 116.84 + i * 12.7
        c = s.part("Device:C", ref, val, fp, cx, 63.5, fields=lc(code), ref_at=(cx + 2.54, 62.23), val_at=(cx + 2.54, 64.77))
        s.power(c.pin(1), "+3V3", "up")
        s.power(c.pin(2), "GND", "down")
    s.text((114.3, 50.8), "C9 at CPVDD (pin 1), C10 at DVDD (20), C11 at AVDD (8), C12 bulk", 1.27)
    # charge pump and LDO caps
    cp, cm = u2.pin(2), u2.pin(4)
    xc = cp[0] + 7.62
    c13 = s.part("Device:C", "C13", "2.2uF", C0603, xc, (cp[1] + cm[1]) / 2, fields=lc("C23630"),
                 ref_at=(xc + 2.54, (cp[1] + cm[1]) / 2 - 1.27), val_at=(xc + 2.54, (cp[1] + cm[1]) / 2 + 1.27))
    s.wire(cp, (xc, cp[1]), c13.pin(1))
    s.wire(cm, (xc, cm[1]), c13.pin(2))
    for num, ref, val, code, dx in ((5, "C14", "2.2uF", "C23630", 20.32), (18, "C15", "1uF", "C15849", 12.7)):
        x, y = u2.pin(num)
        xx = x + dx
        s.wire((x, y), (xx, y))
        c = s.part("Device:C", ref, val, C0603, xx, y + 6.35, fields=lc(code), ref_at=(xx + 2.54, y + 5.08), val_at=(xx + 2.54, y + 7.62))
        s.wire((xx, y), c.pin(1))
        s.power(c.pin(2), "GND", "down")
    # outputs: 470R + 2.2nF (TI reference), DNP 470R shunt = -6 dB pad
    for num, rs, cf, rp, net, yy in ((6, "R1", "C16", "R3", "AUDIO_A", 76.2), (7, "R2", "C17", "R4", "AUDIO_B", 101.6 - 7.62)):
        x, y = u2.pin(num)
        x1 = 205.74
        if num == 6:
            s.wire((x, y), (x + 5.08, y), (x + 5.08, yy), (x1 - 5.08, yy))
        else:
            s.wire((x, y), (x + 10.16, y), (x + 10.16, yy), (x1 - 5.08, yy))
        r = s.part("Device:R", rs, "470R", R0603, x1, yy, r=90, fields=lc("C23179"), ref_at=(x1 - 1.27, yy - 3.81), val_at=(x1 - 1.27, yy + 2.54))
        s.wire((x1 - 5.08, yy), r.pin(1))
        n = (x1 + 10.16, yy)
        s.wire(r.pin(2), n)
        s.junction(n)
        c = s.part("Device:C", cf, "2.2nF", C0603, n[0], yy + 7.62, fields=lc("C1604"), ref_at=(n[0] - 7.62, yy + 6.35), val_at=(n[0] - 7.62, yy + 8.89))
        s.wire(n, c.pin(1))
        s.power(c.pin(2), "GND", "down")
        n2 = (n[0] + 10.16, yy)
        s.wire(n, n2)
        s.junction(n2)
        pd = s.part("Device:R", rp, "470R", R0603, n2[0], yy + 7.62, dnp=True, fields=lc("C23179"),
                    ref_at=(n2[0] + 2.54, yy + 6.35), val_at=(n2[0] + 2.54, yy + 8.89))
        s.wire(n2, pd.pin(1))
        s.power(pd.pin(2), "GND", "down")
        s.wire(n2, (n2[0] + 7.62, yy))
        s.label((n2[0] + 7.62, yy), net, 0)
    s.text((50.8, 147.32),
           "Straight from TI's PCM5102A typical-application circuit: 3.3 V on AVDD, CPVDD and DVDD (100nF at each\n"
           "pin), 2.2uF flying cap (CAPP-CAPM) and VNEG, 1uF on LDOO, 470R + 2.2nF on each output.\n"
           "SCK (MCLK) to GND: the chip's PLL runs from BCK. FMT=0 (I2S), FLT=0 (normal filter), DEMP=0 (off).\n"
           "XSMT (soft mute) comes from GPIO46. R58 holds it low, so the DAC stays muted until firmware is ready.\n\n"
           "Full scale 2.1 Vrms is ~6 dB hotter than the old DAC: firmware caps volume at -6 dB,\n"
           "or fit R3/R4 (470R) for a fixed -6 dB pad. The middle board's film caps block DC.\n"
           "Which of J1-12 / J1-14 is left vs right is unknown: swap in firmware.", 1.524)
    return s


# ------------------------------------------------------------------ sheet 4: control outputs
def sheet_outputs():
    s = Sheet("Control outputs", "control_outputs.kicad_sch", "4. Control outputs (open-drain)")
    guesses = {4: "amp mute or amp power", 5: "amp power or amp mute",
               29: "36V enable or PSU reset", 31: "PSU reset or 36V enable"}
    for i, (pin, gp, q, rg, rpd, rpu) in enumerate(OUTPUTS):
        x0 = 50.8 + i * 88.9
        Y = 101.6
        s.label((x0, Y), f"CTL_P{pin}", 180)
        r = s.part("Device:R", rg, "100R", R0603, x0 + 7.62, Y, r=90, fields=lc("C22775"), ref_at=(x0 + 6.35, Y - 3.81), val_at=(x0 + 5.08, Y + 2.54))
        s.wire((x0, Y), r.pin(1))
        gn = (x0 + 17.78, Y)
        s.wire(r.pin(2), gn)
        s.junction(gn)
        pd = s.part("Device:R", rpd, "100k", R0603, gn[0], Y + 7.62, fields=lc("C25803"), ref_at=(gn[0] + 2.54, Y + 6.35), val_at=(gn[0] + 2.54, Y + 8.89))
        s.wire(gn, pd.pin(1))
        s.power(pd.pin(2), "GND", "down")
        qq = s.part("Transistor_FET:2N7002", q, "2N7002", "Package_TO_SOT_SMD:SOT-23", x0 + 27.94, Y, fields=lc("C8545"),
                    ref_at=(x0 + 33.02, Y - 1.27), val_at=(x0 + 33.02, Y + 1.27))
        s.wire(gn, qq.pin(1))
        s.power(qq.pin(2), "GND", "down")
        d = qq.pin(3)
        dn = (d[0], Y - 12.7)
        s.wire(d, dn)
        s.junction(dn)
        pu = s.part("Device:R", rpu, "10k", R0603, dn[0], Y - 20.32, dnp=True, fields=lc("C25804"), ref_at=(dn[0] + 2.54, Y - 21.59),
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


# ------------------------------------------------------------------ sheet 5: status inputs
def sheet_inputs():
    s = Sheet("Status inputs", "status_inputs.kicad_sch", "5. Status inputs (5V-tolerant buffers)")
    rn, pn = 17, 29
    for k, (pin, buf, ch, gp) in enumerate(INPUTS):
        x0 = 45.72
        Y = 33.02 + k * 15.24
        s.label((x0, Y), f"IN_P{pin}", 180)
        r = s.part("Device:R", f"R{rn}", "1k", R0603, x0 + 7.62, Y, r=90, fields=lc("C21190"), ref_at=(x0 + 6.35, Y - 3.81), val_at=(x0 + 5.08, Y + 2.54))
        rn += 1
        s.wire((x0, Y), r.pin(1))
        n = (x0 + 17.78, Y)
        s.wire(r.pin(2), n)
        s.junction(n)
        pd = s.part("Device:R", f"R{pn}", "100k", R0603, n[0], Y + 7.62, fields=lc("C25803"), ref_at=(n[0] + 2.54, Y + 6.35), val_at=(n[0] + 2.54, Y + 8.89))
        pn += 1
        s.wire(n, pd.pin(1))
        s.power(pd.pin(2), "GND", "down")
        s.wire(n, (n[0] + 10.16, Y))
        s.label((n[0] + 10.16, Y), f"BUF_P{pin}", 0)

    # pull-ups
    for i, pin in enumerate(PULLUP_3V3):
        x = 116.84 + i * 15.24
        r = s.part("Device:R", f"R{41 + i}", "10k", R0603, x, 233.68, fields=lc("C25804"), ref_at=(x + 2.54, 232.41), val_at=(x + 2.54, 234.95))
        s.power(r.pin(1), "+3V3", "up")
        s.wire(r.pin(2), (x, 243.84))
        s.label((x, 243.84), f"IN_P{pin}", 270)
    s.text((111.76, 213.36), "Pull-ups for the open-collector PSU status lines", 1.524, True)

    # buffers
    for ref, Y in (("U3", 76.2), ("U4", 167.64)):
        u = s.part("74xx:74HC244", ref, "SN74LVC244A", "Package_SO:TSSOP-20_4.4x6.5mm_P0.65mm", 203.2, Y,
                   fields=lc("C7668", MPN="TI SN74LVC244APWR"), ref_at=(205.74, Y - 24.13), val_at=(205.74, Y + 24.13))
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
        c = s.part("Device:C", "C3" if ref == "U3" else "C4", "100nF", C0603, 238.76, Y, fields=lc("C14663"), ref_at=(241.3, Y - 1.27), val_at=(241.3, Y + 1.27))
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


# ------------------------------------------------------------------ sheet 6: front panel
def sheet_panel():
    s = Sheet("Front panel", "front_panel.kicad_sch", "6. Front-panel ribbon J2")
    j2 = s.part("carrier:J2_FrontPanel_10", "J2", "PicoBlade 10-pin", FP_J2, 63.5, 101.6,
                fields=lc("C564042", MPN="Molex 53261-1071"), ref_at=(55.88, 73.66), val_at=(55.88, 129.54))
    for p in range(1, 11):
        x, y = j2.pin(p)
        r = s.part("Device:R", f"R{43 + p}", "330R", R0603, x + 12.7, y, r=90, fields=lc("C23138"), ref_at=(x + 11.43, y - 2.54), val_at=(x + 16.51, y + 0.635))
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


def main(out):
    os.makedirs(out, exist_ok=True)
    sheets = [sheet_power(), sheet_mcu(), sheet_dac(), sheet_outputs(), sheet_inputs(), sheet_panel()]
    write_project(out, sheets, [
        ("ESP32 carrier board, rev A (draft for review)", 3.0, True),
        ("Replaces the CPU board of a Sonos ZP120 / Connect:Amp. Keeps the unit's amplifier,\n"
         "power supply and front panel. Not affiliated with Sonos, Inc.", 1.8, False),
        ("Parts: ESP32-S3-WROOM-1U-N8R2 module (U1), PCM5102A DAC (U2), 2x SN74LVC244A (U3, U4),\n"
         "AP2112K-3.3 LDO (U5), USB-C (J3) with USBLC6 ESD (U6), 4x 2N7002 (Q1-Q4), passives.\n"
         "Everything is SMD from the JLCPCB/LCSC catalogue (LCSC field on each part), so the\n"
         "whole board can be factory-assembled.", 1.8, False),
        ("Nets that cross sheets use global labels. J1 pin numbers follow docs/pin-map.md.\n"
         "J1 and J2 symbols are project-local (carrier.kicad_sym); all footprints are stock KiCad 7.", 1.8, False),
    ])
    root = open(os.path.join(out, "carrier.kicad_sch")).read().split('(uuid "', 1)[1].split('"', 1)[0]
    import json
    pro = {"meta": {"filename": "carrier.kicad_pro", "version": 1},
           "board": {"design_settings": {"rules": {"min_clearance": 0.2, "min_track_width": 0.2,
                                                    "min_through_hole_diameter": 0.3}}},
           "sheets": [[root, ""]]}
    open(os.path.join(out, "carrier.kicad_pro"), "w").write(json.dumps(pro, indent=2) + "\n")
    write_library(os.path.join(out, "carrier.kicad_sym"))
    open(os.path.join(out, "sym-lib-table"), "w").write(
        '(sym_lib_table\n  (lib (name "carrier")(type "KiCad")(uri "${KIPRJMOD}/carrier.kicad_sym")(options "")(descr "Carrier board parts"))\n)\n')
    print("schematic written to", out)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "../kicad")
