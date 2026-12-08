"""Carrier board rev A: one place that says which pin goes where.

Pin numbers on J1 are the middle-board 32-pin header numbers used throughout
docs/ (they match the old CPU board's J15503 silkscreen).
"""

# J1: 32-pin interconnect. kind: pwr / gnd / nc / audio / out / in
J1 = {
    1: ("in", "status in (74LVC06 input on old board), 13.8k pull-up on amp side"),
    2: ("in", "unknown, 13.8k pull-up on amp side"),
    3: ("in", "PSU status (fault / 36V UV / 14V UV), middle board only"),
    4: ("out", "open-drain out (old 74LVC06 1Y): amp mute or amp power"),
    5: ("out", "open-drain out (old 74LVC06 2Y): amp power or amp mute"),
    6: ("in", "status in (74LVC06 input on old board)"),
    7: ("pwr", "+5V from amp board"),
    8: ("pwr", "+5V from amp board"),
    9: ("gnd", "ground (0.1 ohm to 23 on old CPU board)"),
    10: ("gnd", "ground"),
    11: ("in", "unknown (pair with 13, 540k: maybe I2C)"),
    12: ("audio", "audio channel A, via film cap to TC2001"),
    13: ("in", "unknown (pair with 11, 540k: maybe I2C)"),
    14: ("audio", "audio channel B, via film cap to TC2001"),
    15: ("gnd", "ground"),
    16: ("gnd", "ground"),
    17: ("in", "unknown (pair with 18, ~35M)"),
    18: ("in", "unknown (pair with 17, ~35M)"),
    19: ("nc", "+14VA analog rail (feeds old op-amps). Leave open"),
    20: ("gnd", "ground"),
    21: ("in", "unknown, 8.86k pull-down on amp side"),
    22: ("in", "unknown, capacitor-like"),
    23: ("gnd", "ground"),
    24: ("gnd", "ground"),
    25: ("gnd", "ground"),
    26: ("nc", "amp-board 3.3V rail. Leave open (U1 makes its own)"),
    27: ("nc", "amp-board 3.3V rail. Leave open"),
    28: ("nc", "amp-board 3.3V rail. Leave open"),
    29: ("out", "PSU control: 36V enable or PSU reset (~115k to MC34067 EN)"),
    30: ("in", "PSU status, middle board only"),
    31: ("out", "PSU control: PSU reset or 36V enable (~115k to MC34067 EN)"),
    32: ("in", "PSU status, middle board only"),
}

PULLUP_3V3 = (3, 30, 32)   # LM339-style open-collector status lines get a 10k pull-up

# Control outputs: (header pin, GPIO, Q, Rgate, Rpd, Rpu)
OUTPUTS = [
    (4, 4, "Q1", "R5", "R9", "R13"),
    (5, 5, "Q2", "R6", "R10", "R14"),
    (29, 6, "Q3", "R7", "R11", "R15"),
    (31, 7, "Q4", "R8", "R12", "R16"),
]

# Status inputs: (header pin, buffer, buffer channel, GPIO)
INPUTS = [
    (1, "U3", "1A1", 8), (2, "U3", "1A2", 9), (3, "U3", "1A3", 10), (6, "U3", "1A4", 11),
    (11, "U3", "2A1", 12), (13, "U3", "2A2", 13), (17, "U3", "2A3", 14), (18, "U3", "2A4", 18),
    (21, "U4", "1A1", 21), (22, "U4", "1A2", 1), (30, "U4", "1A3", 2), (32, "U4", "1A4", 3),
]

I2S = {"I2S_BCK": 15, "I2S_LRCK": 16, "I2S_DIN": 17}

# Front panel J2 pin -> GPIO (through 330R)
PANEL = {1: 35, 2: 36, 3: 37, 4: 38, 5: 39, 6: 40, 7: 41, 8: 42, 9: 47, 10: 48}

# ESP32-S3-DevKitC-1 headers (v1.1 board). Check against the silkscreen before layout.
DEVKIT_J1 = ["3V3", "3V3", "RST", "GPIO4", "GPIO5", "GPIO6", "GPIO7", "GPIO15", "GPIO16",
             "GPIO17", "GPIO18", "GPIO8", "GPIO3", "GPIO46", "GPIO9", "GPIO10", "GPIO11",
             "GPIO12", "GPIO13", "GPIO14", "5V", "GND"]
DEVKIT_J3 = ["GND", "GPIO43", "GPIO44", "GPIO1", "GPIO2", "GPIO42", "GPIO41", "GPIO40",
             "GPIO39", "GPIO38", "GPIO37", "GPIO36", "GPIO35", "GPIO0", "GPIO45", "GPIO48",
             "GPIO47", "GPIO21", "GPIO20", "GPIO19", "GND", "GND"]

# 74LVC244 SOIC-20 pin numbers
LVC244 = {"1OE": 1, "1A1": 2, "2Y4": 3, "1A2": 4, "2Y3": 5, "1A3": 6, "2Y2": 7, "1A4": 8,
          "2Y1": 9, "GND": 10, "2A1": 11, "1Y4": 12, "2A2": 13, "1Y3": 14, "2A3": 15,
          "1Y2": 16, "2A4": 17, "1Y1": 18, "2OE": 19, "VCC": 20}


def gpio_nets():
    """GPIO number -> net name, as used on every sheet."""
    m = {}
    for pin, g, *_ in OUTPUTS:
        m[g] = f"CTL_P{pin}"
    for pin, _, _, g in INPUTS:
        m[g] = f"STAT_P{pin}"
    for n, g in I2S.items():
        m[g] = n
    for p, g in PANEL.items():
        m[g] = f"FP{p}"
    return m


def check():
    m = gpio_nets()
    used = list(m)
    assert len(used) == len(set(used)), "GPIO used twice"
    allowed = {int(n[4:]) for n in DEVKIT_J1 + DEVKIT_J3 if n.startswith("GPIO")}
    for g in used:
        assert g in allowed, f"GPIO{g} not on the DevKit headers"
    # outputs must not sit on strapping or JTAG pins (default pulls would half-turn-on the FET)
    for _, g, *_ in OUTPUTS:
        assert g not in (0, 3, 39, 40, 41, 42, 45, 46, 19, 20, 43, 44)
    assert not set(used) & {0, 45, 19, 20, 43, 44}, "reserved pin used"
    kinds = [k for k, _ in J1.values()]
    assert len(J1) == 32
    ins = sorted(p for p, (k, _) in J1.items() if k == "in")
    assert ins == sorted(p for p, *_ in INPUTS)
    outs = sorted(p for p, (k, _) in J1.items() if k == "out")
    assert outs == sorted(p for p, *_ in OUTPUTS)
    return len(used)


if __name__ == "__main__":
    print("GPIOs used:", check())
    for g, n in sorted(gpio_nets().items()):
        print(f"GPIO{g:<3} {n}")
