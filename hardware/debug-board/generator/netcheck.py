"""Checks KiCad's own netlist against what the generator meant to draw, and against design.py.

    kicad-cli sch export netlist -o /tmp/debugboard.net ../kicad/debugboard.kicad_sch
    python3 netcheck.py /tmp/debugboard.net ../kicad/intent.json ../kicad/roles.json

Part 1 compares every net with the generator's record (intent.json): same pins, same name,
nothing merged or split. Part 2 checks the design rules that matter (design.py tables,
power path, strapping of the audio chips, driver defaults).
"""
import json
import sys
from collections import defaultdict

import design as D
from sexp import find, find1, parse

net_path, intent_path, roles_path = sys.argv[1:4]
x = parse(open(net_path).read())[0]
intent = json.load(open(intent_path))
roles = json.load(open(roles_path))

knets = {}
pin2net = {}
for n in find(find1(x, "nets"), "net"):
    name = find1(n, "name")[1].lstrip("/")
    nodes = set()
    for d in find(n, "node"):
        ref, pin = find1(d, "ref")[1], find1(d, "pin")[1]
        if ref.startswith("#"):
            continue
        nodes.add((ref, pin))
        pin2net[(ref, pin)] = name
    knets[name] = nodes
comps = {}
for c in find(find1(x, "components"), "comp"):
    ref = find1(c, "ref")[1]
    fields = {}
    fl = find1(c, "fields")
    if fl:
        for f in find(fl, "field"):
            fields[find1(f, "name")[1]] = f[2] if len(f) > 2 else ""
    comps[ref] = {"value": find1(c, "value")[1], "fp": (find1(c, "footprint") or [None, ""])[1], "fields": fields}

errors = []

# ---------------------------------------------------------------- part 1: KiCad nets == intent
seen = set()
for g in intent["groups"]:
    pins = {tuple(p) for p in g["pins"]}
    names = {pin2net.get(p, "<missing>") for p in pins}
    label = g["net"] or f"unnamed group {sorted(pins)[:3]}"
    if len(names) != 1:
        errors.append(f"{label}: split across KiCad nets {sorted(names)}")
        continue
    name = names.pop()
    seen.add(name)
    have = knets.get(name, set())
    if have != pins:
        errors.append(f"{label}: KiCad net {name} has extra {sorted(have - pins)}, lacks {sorted(pins - have)}")
    if g["net"] and name != g["net"]:
        errors.append(f"{g['net']} is named {name} in KiCad")
for r, p in intent["nc"]:
    name = pin2net.get((r, p))
    if name is not None and len(knets[name]) != 1:
        errors.append(f"{r}.{p} should be unconnected, is on {name} with {sorted(knets[name])}")
for name, nodes in knets.items():
    if name not in seen and len(nodes) > 1:
        errors.append(f"KiCad net {name} {sorted(nodes)} was not drawn on purpose")
if set(comps) != set(intent["parts"]):
    errors.append(f"part lists differ: {sorted(set(comps) ^ set(intent['parts']))}")


# ---------------------------------------------------------------- part 2: design rules
def net(ref, pin):
    return pin2net.get((ref, str(pin)), "<none>")


def expect(ref, pin, name):
    got = net(ref, pin)
    if got != name:
        errors.append(f"{ref}.{pin}: expected {name}, got {got}")


def two_pin_parts(a, b):
    """2-pin parts between nets a and b (either way round)."""
    out = []
    for ref, c in comps.items():
        ns = {p: nm for (r, p), nm in pin2net.items() if r == ref}
        if len(ns) == 2 and set(ns.values()) == {a, b}:
            out.append((ref, c["value"]))
    return out


def between(a, b, value, count=1):
    got = [v for _, v in two_pin_parts(a, b)]
    if got.count(value) != count:
        errors.append(f"expected {count}x {value} between {a} and {b}, found {got}")


ESP, J1, PATCH = roles["ESP32"], roles["J1"], roles["PATCH"]
# J1: every pin has the job the pin map gives it
for p, (kind, short, desc) in D.J1.items():
    want = {"sig": f"J1_{p}", "pwr": "+5V_AMP", "gnd": "GND", "agnd": "AMP_AGND"}.get(kind)
    if kind == "pol":
        want = D.POL_NETS[p]
    if kind == "nc":
        if not net(J1, p).startswith("unconnected"):
            errors.append(f"J1.{p} should be unconnected")
    else:
        expect(J1, p, want)
# patch panel and test row
for k, (n, func) in enumerate(D.PATCH, start=1):
    expect(PATCH, 2 * k - 1, f"J1_{n}")
    expect(PATCH, 2 * k, func)
    expect(roles["TAPROW"], k, f"J1_{n}")
for i, f in enumerate(D.SPARE_DRIVERS, start=1):
    expect(roles["SPAREHDR"], i, f)
expect(roles["JP2"], 1, "AMP_AGND")
expect(roles["JP2"], 2, "GND")
# the amp's 14 V and 3.3 V rails and three of its five ground pins stay off this board
off = {p for p, (kind, *_) in D.J1.items() if kind == "nc"}
if off != {9, 10, 19, 20, 26, 27, 28}:
    errors.append(f"J1 pins left open are {sorted(off)}")
if knets["AMP_AGND"] != {(J1, "15"), (J1, "16"), (roles["JP2"], "1")}:
    errors.append(f"AMP_AGND should join only J1-15, J1-16 and JP2: {sorted(knets['AMP_AGND'])}")
# power path: JP1 picks the source (1 = amp 5V, 3 = the DevKit's 5V pin), centre -> F1 -> +5V
JP1, F = roles["JP1"], roles["F_IN"]
expect(JP1, 1, "+5V_AMP")
expect(JP1, 3, "ESP_5V")
if net(JP1, 2) != net(F, 1):
    errors.append("JP1's centre pin must feed the fuse")
if len(knets.get(net(JP1, 2), ())) != 2:
    errors.append(f"JP1 centre net should reach only the fuse: {sorted(knets.get(net(JP1, 2), ()))}")
expect(F, 2, "+5V")
# the DevKit's 5V pin: fed from +5V through the Schottky (cathode on ESP_5V), or feeds JP1. The two
# 3.3 V regulators and their input capacitors hang on it too, so nothing else on 3.3 V is ever driven
# by the ESP32 while it has no supply of its own
DS = roles["D_ESP5V"]
expect(DS, 1, "ESP_5V")
expect(DS, 2, "+5V")
LDOS = [roles["LDO"], roles["LDO_A"]]
vb = {(r, p) for r, p in knets["ESP_5V"] if not r.startswith("C")}
want5 = {(JP1, "3"), (DS, "1")} | {(roles["ESP32"], str(n)) for n, nm in D.DEVKIT.items() if nm == "5V"}
want5 |= {(u, p) for u in LDOS for p in ("1", "3")}
if vb != want5:
    errors.append(f"ESP_5V must reach only JP1, the Schottky, the DevKit's 5V pin and both LDOs: {sorted(vb)}")
between("ESP_5V", "GND", "10uF")
between("ESP_5V", "GND", "1uF")
amp5 = {r for r, p in knets["+5V_AMP"] if not r.startswith("TP")}
if not {J1, JP1} <= amp5 or len(amp5) != 3:
    errors.append(f"+5V_AMP should reach J1-7, JP1, its LED resistor and a test pad only: {sorted(knets['+5V_AMP'])}")
for role, out in (("LDO", "+3V3"), ("LDO_A", "+3V3A")):
    expect(roles[role], 1, "ESP_5V")
    expect(roles[role], 3, "ESP_5V")
    expect(roles[role], 5, out)
    expect(roles[role], 2, "GND")
# cable check: POL_A -> 1k -> X; white LED X -> POL_B, red LED POL_B -> X
RP, DOK, DREV = roles["R_POL"], roles["LED_POL_OK"], roles["LED_POL_REV"]
if {net(RP, 1), net(RP, 2)} != {"POL_A", net(DOK, 2)}:
    errors.append("R_POL must join POL_A to the white LED's anode")
expect(DOK, 1, "POL_B")
expect(DREV, 2, "POL_B")
if net(DREV, 1) != net(DOK, 2):
    errors.append("the red LED's cathode must sit on the white LED's anode (anti-parallel pair)")
for nm in ("POL_A", "POL_B"):
    if {r for r, p in knets[nm]} - {J1, RP, DOK, DREV}:
        errors.append(f"{nm} must feed only the polarity LEDs: {sorted(knets[nm])}")
# ESP32 DevKit socket: every pad by name (pads 1-22 = its J1 header, 23-44 = its J3)
from sexp import resolved
for num, nm in D.DEVKIT.items():
    if nm.startswith("GPIO"):
        g = int(nm[4:])
        want = None if g in D.NC_GPIO else D.GPIO[g]
    else:
        want = D.DEVKIT_POWER[nm]
    if want is None:
        if not net(ESP, num).startswith("unconnected"):
            errors.append(f"U1 pad {num} ({nm}) should be open")
    else:
        expect(ESP, num, want)
if comps[ESP]["fp"] != "debugboard:ESP32-S3-DevKitC-1_Socket":
    errors.append(f"U1 should use the DevKit socket footprint, has {comps[ESP]['fp']}")
# the expander's reset follows the DevKit's EN through 100k, with 1M down and 100 nF
between("ESP_EN", "EXP_RST_N", "100k")
between("EXP_RST_N", "GND", "1M")
between("EXP_RST_N", "GND", "100nF")
if {r for r, p in knets["ESP_EN"]} != {ESP} | {r for r, _ in two_pin_parts("ESP_EN", "EXP_RST_N")}:
    errors.append(f"ESP_EN should reach only the DevKit's RST pin and the 100k: {sorted(knets['ESP_EN'])}")
for a, b in D.SERIES.items():
    between(a, b, "33R")
between("ADC_DOUT", "I2S_DIN", "33R")
# DAC
DAC = roles["DAC"]
for num, w in ((1, "+3V3"), (8, "+3V3A"), (20, "+3V3"), (3, "GND"), (9, "GND"), (19, "GND"), (10, "GND"),
               (11, "GND"), (12, "GND"), (16, "GND"), (13, "I2S_BCK"), (14, "I2S_DOUT"), (15, "I2S_LRCK"),
               (17, "DAC_XSMT")):
    expect(DAC, num, w)
between("DAC_XSMT", "GND", "100k")
a3 = {r for r, p in knets["+3V3A"]}
if not a3 <= {DAC, roles["LDO_A"]} | {r for r in comps if r.startswith("C")}:
    errors.append(f"+3V3A must feed only the DAC's AVDD: {sorted(knets['+3V3A'])}")
# DAC outputs: OUTx -> 470R -> node (2.2nF) -> 1k -> DAC_x (1.5k to GND: -6 dB)
for num, nm in ((6, "DAC_L"), (7, "DAC_R")):
    rp = roles[f"R_{nm}"]
    node = [n for n in (net(rp, 1), net(rp, 2)) if n != nm]
    if len(node) != 1 or comps[rp]["value"] != "1k" or nm not in (net(rp, 1), net(rp, 2)):
        errors.append(f"{nm}: expected a 1k from the filter node to {nm}")
        continue
    between(net(DAC, num), node[0], "470R")
    between(node[0], "GND", "2.2nF")
    between(nm, "GND", "1.5k")
# ADC: slave mode, I2S format, clocks shared with the DAC
ADC = roles["ADC"]
for num, w in ((3, "+5VA"), (4, "+3V3"), (2, "GND"), (5, "GND"), (10, "GND"), (11, "GND"), (12, "GND"),
               (6, "I2S_MCLK"), (7, "I2S_LRCK"), (8, "I2S_BCK"), (9, "ADC_DOUT"), (13, "ADC_VINL"), (14, "ADC_VINR")):
    expect(ADC, num, w)
expect(roles["FB_5VA"], 1, "+5V")
expect(roles["FB_5VA"], 2, "+5VA")
expect(roles["SENSE"], 1, "SENSE_L_IN")
expect(roles["SENSE"], 2, "SENSE_R_IN")
# speaker sense: terminal -> 100nF/100V -> 100k (1206) -> node (15k to +3V3, 15k to GND, 1nF, clamp) -> 1uF -> ADC
for side in ("L", "R"):
    chv, rh = roles[f"C_SENSE_IN_{side}"], roles[f"R_SENSE_IN_{side}"]
    if f"SENSE_{side}_IN" not in (net(chv, 1), net(chv, 2)) or comps[chv]["fields"].get("LCSC") != "C28233":
        errors.append(f"SENSE_{side}: the 100 V cap must come first, straight off the terminal")
    m = [n for n in (net(chv, 1), net(chv, 2)) if n != f"SENSE_{side}_IN"][0]
    if m not in (net(rh, 1), net(rh, 2)) or comps[rh]["value"] != "100k":
        errors.append(f"SENSE_{side}: the 100k must follow the cap")
        continue
    if comps[rh]["fp"] != "Resistor_SMD:R_1206_3216Metric":
        errors.append(f"{rh} should be 1206 (sees up to 36 V steps)")
    if len(knets[m]) != 2:
        errors.append(f"SENSE_{side}: nothing else may touch the cap-100k node: {sorted(knets[m])}")
    node = [n for n in (net(rh, 1), net(rh, 2)) if n != m][0]
    between(node, "GND", "15k")
    between(node, "+3V3", "15k")
    between(node, "GND", "1nF")
    if not any(v == "1uF" for _, v in two_pin_parts(node, f"ADC_VIN{side}")):
        errors.append(f"SENSE_{side}: no 1uF from the divider to the ADC")
# mic
for pin, n in D.MIC.items():
    expect(roles["MIC"], pin, n)
between("MIC_SD", "GND", "100k")
# expander
EXP = roles["EXPANDER"]
from sexp import pins as _p
names = {p["name"]: p["num"] for p in _p(resolved("Interface_Expansion", "PCAL6416APW"))}
for port, n in D.EXPANDER.items():
    expect(EXP, names[port], n)
for nm, w in (("SCL", "I2C_SCL"), ("SDA", "I2C_SDA"), ("~{INT}", "EXP_INT"), ("~{RESET}", "EXP_RST_N"),
              ("ADDR", "GND"), ("VSS", "GND"), ("VDD_I2C", "+3V3"), ("VDD_P", "+3V3")):
    expect(EXP, names[nm], w)
between("I2C_SDA", "+3V3", "4.7k")
between("I2C_SCL", "+3V3", "4.7k")
between("EXP_INT", "+3V3", "10k")
between("DH_OE_N", "+3V3", "10k")
# 74AHCT244: drive-high outputs off (high-Z) by default, LED half always on, all inputs pulled low
AH = roles["AHCT"]
bn = {p["name"]: p["num"] for p in _p(resolved("74xx", "74AHCT244"))}
expect(AH, bn["VCC"], "+5V")
expect(AH, bn["GND"], "GND")
expect(AH, bn["1OE"], "DH_OE_N")
expect(AH, bn["2OE"], "GND")
for a_, y_, cnet, onet, rv in D.AHCT:
    expect(AH, bn[a_], cnet)
    expect(AH, bn[y_], onet + "_B")
    between(onet + "_B", onet, rv)
    between(cnet, "GND", D.AHCT_PULLDOWN.get(cnet, D.AHCT_PULLDOWN_DEFAULT))
# pull-low drivers: control -> 100R -> gate (100k to GND) -> 2N7002, drain -> 220R -> output
for i in range(1, 5):
    ctl, out = f"PL{i}_CTL", f"PL{i}"
    rg = [r for r, c in comps.items() if c["value"] == "100R" and ctl in {nm for (rr, p), nm in pin2net.items() if rr == r}]
    if len(rg) != 1:
        errors.append(f"{ctl}: expected one 100R gate resistor, found {rg}")
        continue
    gate = [nm for (rr, p), nm in pin2net.items() if rr == rg[0] and nm != ctl][0]
    between(gate, "GND", "100k")
    q = [r for (r, p), nm in pin2net.items() if nm == gate and p == "1" and r.startswith("Q")]
    if len(q) != 1:
        errors.append(f"{ctl}: gate net reaches {q}")
        continue
    expect(q[0], 2, "GND")
    between(net(q[0], 3), out, "220R")
    between(out, "+5V", "10k")       # DNP pad
# input channels
for name, (kind, where) in D.INPUTS.items():
    between(name, f"{name}_S", "20k")
    between(f"{name}_S", "GND", "1nF")
    if name in D.INPUT_PULLDOWN:
        between(f"{name}_S", "GND", D.INPUT_PULLDOWN[name])
    between(name, "+3V3", D.INPUT_PULLUP_FITTED.get(name, (D.INPUT_PULLUP_PAD,))[0])
    dio = [r for (r, p), nm in pin2net.items() if nm == f"{name}_S" and p == "3" and comps[r]["value"] == "BAT54S"]
    if len(dio) != 1:
        errors.append(f"{name}: expected one BAT54S clamp, found {dio}")
    else:
        expect(dio[0], 1, "GND")
        expect(dio[0], 2, "+3V3")
dnp = {r for r in intent["parts"] if intent["parts"][r]["dnp"]}
for name in D.INPUTS:
    for r, v in two_pin_parts(name, "+3V3"):
        if (r in dnp) == (name in D.INPUT_PULLUP_FITTED):
            errors.append(f"{r} on {name}: fitted/DNP state is wrong")
# logic-analyser header
for pin, n in D.LOGIC.items():
    expect(roles["LOGIC"], pin, n)
# front panel: J10 pin n = wire n of the panel cable, J2 pad n = wire 11 - n
for p, n in D.PANEL.items():
    expect("J2", 11 - p, n)
    expect(roles["J2ALT"], p, n)
for fp, btn, _ in D.BUTTONS:
    between(fp, btn, "1k")
    between(fp, "+3V3", "10k")
# expansion header
for pin, n in D.EXPANSION.items():
    expect(roles["EXPANSION"], pin, n)
# BOM: every SMD part has an LCSC number; connectors (and the DevKit's sockets) are picked at order time
for ref, c in comps.items():
    info = intent["parts"][ref]
    if not info["in_bom"] or info["dnp"]:
        continue
    if "LCSC" not in c["fields"] and not ref.startswith(("J", "JP")) and ref != ESP:
        errors.append(f"{ref} ({c['value']}) has no LCSC number")

print(f"{len(comps)} parts, {len(knets)} KiCad nets, {len(intent['groups'])} intended nets")
if errors:
    print("\n".join(errors))
    sys.exit(1)
print("netlist matches the drawing record and the design tables")
