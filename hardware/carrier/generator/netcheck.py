"""Checks KiCad's own netlist against the design tables.

    kicad-cli sch export netlist -o carrier.net ../kicad/carrier.kicad_sch
    python3 netcheck.py carrier.net
"""
import sys
from collections import defaultdict
from sexp import parse, find, find1
from design import J1, OUTPUTS, INPUTS, PANEL, LVC244, PULLUP_3V3, DAC_XSMT, RESERVED, gpio_nets
from sexp import resolved, pins as sympins

x = parse(open(sys.argv[1]).read())[0]
pin = {}
members = defaultdict(set)
for n in find(find1(x, "nets"), "net"):
    name = find1(n, "name")[1]
    for d in find(n, "node"):
        k = (find1(d, "ref")[1], find1(d, "pin")[1])
        pin[k] = name
        members[name].add(k)
errors = []


def net(ref, p):
    return pin.get((ref, str(p)), "<none>").lstrip("/")


def expect(ref, p, name):
    got = net(ref, p)
    if got != name:
        errors.append(f"{ref}.{p}: expected {name}, got {got}")


def same(*pins):
    nets = {net(r, p) for r, p in pins}
    if len(nets) != 1:
        errors.append(f"not one net: {pins} -> {nets}")


# J1
for p, (kind, _) in J1.items():
    want = {"pwr": "+5V_HDR", "gnd": "GND", "audio": "AUDIO_A" if p == 12 else "AUDIO_B",
            "out": f"OUT_P{p}", "in": f"IN_P{p}"}.get(kind)
    if kind == "nc":
        if not net("J1", p).startswith("unconnected"):
            errors.append(f"J1.{p} should be unconnected, got {net('J1', p)}")
    else:
        expect("J1", p, want)
# power path
same(("F1", 1), ("J1", 7))
same(("F1", 2), ("D2", 1), ("D1", 2))
expect("D1", 1, "+5V"); expect("C1", 1, "+5V"); expect("C2", 1, "+5V"); expect("D2", 2, "GND")
expect("U5", 1, "+5V"); expect("U5", 3, "+5V"); expect("U5", 2, "GND"); expect("U5", 5, "+3V3")
expect("C5", 1, "+5V"); expect("C6", 1, "+3V3")
# U1 module: every pin by name
nets = gpio_nets()
special = {"EN": "ESP_EN", "IO0": "ESP_BOOT", "IO19": "USB_DN", "IO20": "USB_DP", f"IO{DAC_XSMT}": "DAC_XSMT",
           "TXD0": "UART_TX", "RXD0": "UART_RX", "GND": "GND", "3V3": "+3V3"}
for p in sympins(resolved("RF_Module", "ESP32-S3-WROOM-1")):
    nm = p["name"]
    want = special.get(nm) or (nets.get(int(nm[2:])) if nm.startswith("IO") else None)
    if want:
        expect("U1", p["num"], want)
    elif not net("U1", p["num"]).startswith("unconnected"):
        errors.append(f"U1.{p['num']} ({nm}) should be unconnected")
expect("R54", 1, "+3V3"); expect("R54", 2, "ESP_EN"); expect("C18", 1, "ESP_EN"); expect("SW2", 2, "ESP_EN"); expect("SW2", 1, "GND")
expect("R55", 1, "+3V3"); expect("R55", 2, "ESP_BOOT"); expect("SW1", 2, "ESP_BOOT"); expect("SW1", 1, "GND")
expect("J4", 1, "UART_TX"); expect("J4", 2, "UART_RX"); expect("J4", 3, "GND"); expect("J4", 4, "+3V3")
# USB
same(("J3", "A4"), ("D3", 2), ("U6", 5)); expect("D3", 1, "+5V")
same(("J3", "A6"), ("J3", "B6"), ("U6", 3)); same(("J3", "A7"), ("J3", "B7"), ("U6", 1))
expect("U6", 4, "USB_DP"); expect("U6", 6, "USB_DN"); expect("U6", 2, "GND"); expect("J3", "A1", "GND")
same(("J3", "A5"), ("R56", 1)); same(("J3", "B5"), ("R57", 1)); expect("R56", 2, "GND"); expect("R57", 2, "GND")
# DAC
for num, w in ((1, "+3V3"), (8, "+3V3"), (20, "+3V3"), (3, "GND"), (9, "GND"), (19, "GND"), (10, "GND"), (11, "GND"),
               (12, "GND"), (16, "GND"), (13, "I2S_BCK"), (14, "I2S_DIN"), (15, "I2S_LRCK"), (17, "DAC_XSMT")):
    expect("U2", num, w)
expect("R58", 1, "DAC_XSMT"); expect("R58", 2, "GND")
same(("U2", 2), ("C13", 1)); same(("U2", 4), ("C13", 2)); same(("U2", 5), ("C14", 1)); same(("U2", 18), ("C15", 1))
for c in ("C9", "C10", "C11", "C12"):
    expect(c, 1, "+3V3"); expect(c, 2, "GND")
same(("U2", 6), ("R1", 1))
same(("R1", 2), ("C16", 1)); expect("R3", 1, "AUDIO_A"); expect("R3", 2, "GND"); expect("C16", 2, "GND")
same(("U2", 7), ("R2", 1)); same(("R2", 2), ("C17", 1)); expect("R4", 1, "AUDIO_B"); expect("R4", 2, "GND"); expect("C17", 2, "GND")
expect("R1", 2, "AUDIO_A"); expect("R2", 2, "AUDIO_B")
# outputs
for pinno, gp, q, rg, rpd, rpu in OUTPUTS:
    expect(rg, 1, f"CTL_P{pinno}")
    same((rg, 2), (rpd, 1), (q, 1))
    expect(rpd, 2, "GND"); expect(q, 2, "GND")
    expect(q, 3, f"OUT_P{pinno}"); expect(rpu, 2, f"OUT_P{pinno}"); expect(rpu, 1, "+5V")
# inputs
for k, (pinno, buf, ch, gp) in enumerate(INPUTS):
    rs, rp = f"R{17 + k}", f"R{29 + k}"
    expect(rs, 1, f"IN_P{pinno}")
    expect(rs, 2, f"BUF_P{pinno}"); expect(rp, 1, f"BUF_P{pinno}"); expect(rp, 2, "GND")
    expect(buf, LVC244[ch], f"BUF_P{pinno}")
    expect(buf, LVC244[ch.replace("A", "Y")], f"STAT_P{pinno}")
for b in ("U3", "U4"):
    expect(b, 20, "+3V3"); expect(b, 10, "GND"); expect(b, 1, "GND"); expect(b, 19, "GND")
for i, p in enumerate(PULLUP_3V3):
    expect(f"R{41 + i}", 1, "+3V3"); expect(f"R{41 + i}", 2, f"IN_P{p}")
# panel
for p, gp in PANEL.items():
    r = f"R{43 + p}"
    same(("J2", p), (r, 1)); expect(r, 2, f"FP{p}")
# every part carries an LCSC number (except DNP and the board-only J4)
for comp in find(find1(x, "components"), "comp"):
    ref = find1(comp, "ref")[1]
    flds = {find1(f, "name")[1] if False else f[1][1]: f[2] if len(f) > 2 else "" for f in find(find1(comp, "fields") or [], "field")} if find1(comp, "fields") else {}
    if "LCSC" not in str(comp) and ref not in ("J4",):
        errors.append(f"{ref} has no LCSC field")
# every named net has at least two members
for n, m in members.items():
    if len(m) < 2 and not n.startswith("unconnected"):
        errors.append(f"net {n} has only {m}")
refs = {k[0] for k in pin}
print(f"{len(refs)} parts, {len(members)} nets")
if errors:
    print("\n".join(errors)); sys.exit(1)
print("netlist matches the design tables")
