"""Checks KiCad's own netlist against the design tables.

    kicad-cli sch export netlist -o carrier.net ../kicad/carrier.kicad_sch
    python3 netcheck.py carrier.net
"""
import sys
from collections import defaultdict
from sexp import parse, find, find1
from design import J1, OUTPUTS, INPUTS, PANEL, DEVKIT_J1, DEVKIT_J3, LVC244, PULLUP_3V3, gpio_nets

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
# U1
nets = gpio_nets()
for i, n in enumerate(DEVKIT_J1 + DEVKIT_J3):
    num = i + 1
    want = {"3V3": "+3V3", "5V": "+5V", "GND": "GND"}.get(n)
    if n.startswith("GPIO"):
        want = nets.get(int(n[4:]))
    if want:
        expect("U1", num, want)
    else:
        if not net("U1", num).startswith("unconnected"):
            errors.append(f"U1.{num} ({n}) should be unconnected")
# DAC
for num, w in ((1, "+5V"), (2, "GND"), (3, "I2S_LRCK"), (4, "I2S_DIN"), (5, "I2S_BCK"), (6, "GND"), (8, "GND")):
    expect("U2", num, w)
same(("U2", 7), ("R1", 1)); same(("R1", 2), ("R3", 1)); expect("R1", 2, "AUDIO_A"); expect("R3", 2, "GND")
same(("U2", 9), ("R2", 1)); expect("R2", 2, "AUDIO_B"); expect("R4", 1, "AUDIO_B"); expect("R4", 2, "GND")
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
# every named net has at least two members
for n, m in members.items():
    if len(m) < 2 and not n.startswith("unconnected"):
        errors.append(f"net {n} has only {m}")
refs = {k[0] for k in pin}
print(f"{len(refs)} parts, {len(members)} nets")
if errors:
    print("\n".join(errors)); sys.exit(1)
print("netlist matches the design tables")
