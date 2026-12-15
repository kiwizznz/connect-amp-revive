"""Debug board (rev B): the one place that says which pin goes where.

J1 pin numbers are the middle-board 32-pin header numbers used in docs/pin-map.md
(they match the old CPU board's J15503 silkscreen). The board plugs into that header
through a 32-way 2.0 mm IDC ribbon, so pin n here is pin n on the amp.
"""

# ------------------------------------------------------------------ J1: amp header
# kind: sig = signal line (goes to the patch panel), pwr = +5V from the amp,
# gnd = logic ground, agnd = the amp's ground group (9-group), tp = test pad only, nc = not connected,
# pol = ribbon polarity check only (pins 8 and 25 light a white/red LED pair and feed nothing else)
J1 = {
    1: ("sig", "FAULT", "Fault flag: low only when the amp latched a fault (13.8k pull-up to 5V, amp side)"),
    2: ("sig", "?", "Unknown, never changed in tests (13.8k pull-up to 5V, amp side)"),
    3: ("sig", "PLAY?", "Follows play; floats when not playing"),
    4: ("sig", "PLAY", "Pull LOW = amp on / unmuted (open-drain; 5.83k pull-up, amp side)"),
    5: ("sig", "MUTE", "Pull LOW = mute, latches (11.4k pull-up, amp side)"),
    6: ("sig", "PLAY", "Follows play (status)"),
    7: ("pwr", "+5V", "+5V from the amp"),
    8: ("pol", "+5V", "+5V from the amp: polarity check LED only (5V is taken from pin 7)"),
    9: ("agnd", "AGND", "Amp ground group (9, 10, 15, 16, 20)"),
    10: ("agnd", "AGND", "Amp ground group"),
    11: ("sig", "?", "Unknown, high-Z pair with 13 (~1.8 V, follows the rail); I2C scan found nothing"),
    12: ("sig", "AUDIO_R", "Audio RIGHT in (line level, film cap on the middle board)"),
    13: ("sig", "?", "Unknown, high-Z pair with 11"),
    14: ("sig", "AUDIO_L", "Audio LEFT in"),
    15: ("agnd", "AGND", "Amp ground group"),
    16: ("agnd", "AGND", "Amp ground group"),
    17: ("sig", "SPK_L", "Left speaker present (muted: weak high = connected, strong low = out)"),
    18: ("sig", "SPK_R", "Right speaker present (muted: strong low = connected, weak high = out)"),
    19: ("tp", "+14VA", "+14VA rail (old board's op-amps): test pad only"),
    20: ("agnd", "AGND", "Amp ground group"),
    21: ("sig", "THERM?", "~8.9k to ground: thermistor? Read with a 10k pull-up"),
    22: ("sig", "?", "Unknown"),
    23: ("gnd", "GND", "Logic ground"),
    24: ("gnd", "GND", "Logic ground"),
    25: ("pol", "GND", "Logic ground: polarity check LED only (ground is taken from 23, 24)"),
    26: ("tp", "3V3_AMP", "Amp-board 3.3V rail: test pad only"),
    27: ("nc", "3V3_AMP", "Amp-board 3.3V rail: not connected"),
    28: ("nc", "3V3_AMP", "Amp-board 3.3V rail: not connected"),
    29: ("sig", "RAIL_EN", "36V rail enable: drive HIGH = rail on (~110k to amp ground)"),
    30: ("sig", "RAIL_OK", "High when the 36V rail is on"),
    31: ("sig", "PSU?", "Unknown PSU control (~110k to amp ground); driving it high changed nothing"),
    32: ("sig", "PSU?", "2.26 V with the rail on, floats in standby"),
}
TP_NETS = {19: "AMP_14VA", 26: "AMP_3V3"}
# A reversed ribbon maps pin n to pin 33 - n. Taking 5V from pin 7 alone and ground from 23 and 24
# alone means a reversed ribbon bridges no two amp rails; pins 8 (5V) and 25 (GND) then swap ends
# and light the red LED instead of the white one.
POL_NETS = {8: "POL_A", 25: "POL_B"}

# ------------------------------------------------------------------ patch panel
# (J1 pin, default function) in panel order. A jumper on each pair gives the known map.
PATCH = [
    (1, "IN11"), (2, "IN1"), (3, "IN2"), (4, "PL1"), (5, "PL2"), (6, "IN3"),
    (11, "IN4"), (12, "DAC_R"), (13, "IN5"), (14, "DAC_L"), (17, "IN6"), (18, "IN7"),
    (21, "IN8"), (22, "IN9"), (29, "DH1"), (30, "IN12"), (31, "DH2"), (32, "IN10"),
]
SPARE_DRIVERS = ["PL3", "PL4", "DH3", "DH4"]   # on their own header next to the panel

FUNC_TEXT = {
    "PL1": "pull-low driver 1", "PL2": "pull-low driver 2", "DH1": "drive-high driver 1 (5V)",
    "DH2": "drive-high driver 2 (5V)", "DAC_R": "DAC right out", "DAC_L": "DAC left out",
}

# ------------------------------------------------------------------ input channels
# 20k series + BAT54S clamp to 3V3/GND, then a GPIO (ADC1) or an expander input
# IN1-IN10 use the ten ADC1 pins (GPIO1-10 = ADC1_CH0-9; ADC2 stops while Wi-Fi is on). The order
# follows the DevKit's header pins from its antenna end (GPIO1/2 on its far header, then GPIO4-7, 8, 3,
# 9, 10 along the near one), so the row of input channels fans in to the headers without crossings.
INPUT_GPIO = {1: 1, 2: 2, 3: 4, 4: 5, 5: 6, 6: 7, 7: 8, 8: 3, 9: 9, 10: 10}
INPUTS = {f"IN{i}": ("gpio", g) for i, g in INPUT_GPIO.items()}
INPUTS["IN11"] = ("exp", "P1_4")
INPUTS["IN12"] = ("exp", "P1_5")
INPUT_PULLUP_FITTED = {"IN8": "10k fitted: bias for the J1-21 thermistor"}
# the expander (TCA6416A) has no internal pulls: 100k pull-downs keep IN11/IN12 defined
# when their jumper is off
INPUT_PULLDOWN = {"IN11": "100k", "IN12": "100k"}

# ------------------------------------------------------------------ I/O expander (TCA6416A, I2C 0x20)
EXPANDER = {
    "P0_0": "PL1_CTL", "P0_1": "PL2_CTL", "P0_2": "PL3_CTL", "P0_3": "PL4_CTL",
    "P0_4": "DH1_CTL", "P0_5": "DH2_CTL", "P0_6": "DH3_CTL", "P0_7": "DH4_CTL",
    "P1_0": "DH_OE_N", "P1_1": "BTN_MUTE", "P1_2": "BTN_VOLUP", "P1_3": "BTN_VOLDN",
    "P1_4": "IN11_S", "P1_5": "IN12_S", "P1_6": "EXP_P16", "P1_7": "EXP_P17",
}

# 74AHCT244 on +5V: 1A/1Y = drive-high drivers (1OE from the expander, pulled up = off),
# 2A/2Y = front-panel LEDs (2OE tied low). KiCad's symbol numbers channels 0-3.
AHCT = [
    ("1A0", "1Y0", "DH1_CTL", "DH1", "1k"), ("1A1", "1Y1", "DH2_CTL", "DH2", "1k"),
    ("1A2", "1Y2", "DH3_CTL", "DH3", "1k"), ("1A3", "1Y3", "DH4_CTL", "DH4", "1k"),
    ("2A0", "2Y0", "LED_G_CTL", "FP_LED_G", "470R"), ("2A1", "2Y1", "LED_O_CTL", "FP_LED_O", "470R"),
    ("2A2", "2Y2", "LED_W_CTL", "FP_LED_W", "470R"), ("2A3", "2Y3", "LED_R_CTL", "FP_LED_R", "470R"),
]

# ------------------------------------------------------------------ ESP32-S3-DevKitC-1 (plugs into U1)
# The ESP32 is an Espressif ESP32-S3-DevKitC-1 v1.1 (N8R8; the -1U-N8R8 has a u.FL socket instead of
# the PCB antenna) on two 1x22 female headers 22.86 mm (0.9 in) apart, so a fried one is swapped in
# seconds. The DevKit brings its own USB ports (native USB + USB-UART), BOOT/RESET buttons, 3.3 V
# regulator and RGB LED (GPIO38). U1's pads 1-22 are the DevKit's J1 header, pads 23-44 its J3.
DEVKIT_J1 = ["3V3", "3V3", "RST", "GPIO4", "GPIO5", "GPIO6", "GPIO7", "GPIO15", "GPIO16", "GPIO17", "GPIO18",
             "GPIO8", "GPIO3", "GPIO46", "GPIO9", "GPIO10", "GPIO11", "GPIO12", "GPIO13", "GPIO14", "5V", "GND"]
DEVKIT_J3 = ["GND", "TX", "RX", "GPIO1", "GPIO2", "GPIO42", "GPIO41", "GPIO40", "GPIO39", "GPIO38", "GPIO37",
             "GPIO36", "GPIO35", "GPIO0", "GPIO45", "GPIO48", "GPIO47", "GPIO21", "GPIO20", "GPIO19", "GND", "GND"]
DEVKIT = {**{i + 1: n for i, n in enumerate(DEVKIT_J1)}, **{i + 23: n for i, n in enumerate(DEVKIT_J3)}}
# the DevKit's non-GPIO pins: its own 3.3 V stays on the DevKit (the board makes its own +3V3), its
# 5V pin takes the board's 5 V through a Schottky (or gives USB power to the board, JP1 on USB),
# RST (EN) also resets the expander, TX/RX belong to its USB-UART chip
DEVKIT_POWER = {"3V3": None, "5V": "ESP_5V", "GND": "GND", "RST": "ESP_EN", "TX": None, "RX": None}

# GPIO -> net. Nets starting U1_ go through a 33R series resistor to the net in SERIES.
GPIO = {
    **{g: f"IN{i}_S" for i, g in INPUT_GPIO.items()},
    # 12-14 in the DAC's own pin order (BCK, DIN, LRCK), so the three lines reach it without crossing
    11: "U1_MCLK", 12: "U1_BCK", 13: "U1_DOUT", 14: "U1_LRCK", 15: "I2S_DIN",
    16: "U1_MIC_SCK", 17: "U1_MIC_WS", 18: "MIC_SD",
    21: "I2C_SCL", 47: "I2C_SDA", 48: "EXP_INT",
    39: "LED_R_CTL", 40: "LED_W_CTL", 41: "LED_O_CTL", 42: "LED_G_CTL", 46: "DAC_XSMT",
}
SERIES = {"U1_MCLK": "I2S_MCLK", "U1_BCK": "I2S_BCK", "U1_LRCK": "I2S_LRCK", "U1_DOUT": "I2S_DOUT",
          "U1_MIC_SCK": "MIC_SCK", "U1_MIC_WS": "MIC_WS"}
NC_GPIO = {0: "BOOT button on the DevKit", 19: "the DevKit's USB D-", 20: "the DevKit's USB D+",
           35: "octal PSRAM", 36: "octal PSRAM", 37: "octal PSRAM", 38: "the DevKit's RGB LED",
           45: "strap, leave open"}
MODULE_GPIOS = {int(n[4:]) for n in DEVKIT.values() if n.startswith("GPIO")}
STRAPS = {0, 3, 45, 46}

# ------------------------------------------------------------------ front panel J2 (same pinout as J15007)
PANEL = {1: "FP_MUTE", 2: "FP_LED_G", 3: "FP_LED_O", 4: "FP_LED_W", 5: "FP_LED_R",
         6: "GND", 7: "GND", 8: "FP_VOLUP", 9: "FP_VOLDN", 10: "FP10"}
PANEL_TEXT = {1: "MUTE", 2: "LED_GRN", 3: "LED_ORG", 4: "LED_WHT", 5: "LED_RED", 6: "GND", 7: "GND",
              8: "VOL+", 9: "VOL-", 10: "n.c."}
BUTTONS = [("FP_MUTE", "BTN_MUTE", "mute"), ("FP_VOLUP", "BTN_VOLUP", "volume up"),
           ("FP_VOLDN", "BTN_VOLDN", "volume down")]

# logic-analyser header (not fitted): the I2S and I2C lines on 2.54 mm pins
LOGIC = {1: "I2S_MCLK", 2: "I2S_BCK", 3: "I2S_LRCK", 4: "I2S_DOUT", 5: "I2S_DIN", 6: "I2C_SDA", 7: "I2C_SCL", 8: "GND"}

# ------------------------------------------------------------------ expansion header J (2x4)
EXPANSION = {1: "+3V3", 2: "+5V", 3: "GND", 4: "GND", 5: "I2C_SDA", 6: "I2C_SCL", 7: "EXP_P16", 8: "EXP_P17"}
MIC = {1: "+3V3", 2: "GND", 3: "MIC_SCK", 4: "MIC_WS", 5: "MIC_SD", 6: "GND"}


def check():
    sig = sorted(p for p, (k, *_) in J1.items() if k == "sig")
    assert sorted(p for p, _ in PATCH) == sig, "every signal line must be on the patch panel once"
    # reversed ribbon (pin n -> 33 - n): no multi-pin power net of ours may join two amp rails
    rails = {p: J1[p][0] for p in J1}
    for kind in ("pwr", "gnd"):
        mine = [p for p, k in rails.items() if k == kind]
        landed = {J1[33 - p][1] for p in mine}
        assert len(landed) == 1 or kind == "gnd" and landed <= {"AGND"}, (kind, landed)
    assert {rails[33 - p] for p in POL_NETS} == {"pol"}, "the polarity pins must swap with each other"
    funcs = [f for _, f in PATCH] + SPARE_DRIVERS
    assert len(funcs) == len(set(funcs))
    assert sorted(f for f in funcs if f.startswith("IN")) == sorted(INPUTS)
    for g, n in GPIO.items():
        assert g in MODULE_GPIOS and g not in NC_GPIO, g
    assert set(GPIO) | set(NC_GPIO) == MODULE_GPIOS, "every module GPIO is either used or marked open"
    for name, (kind, where) in INPUTS.items():
        if kind == "gpio":
            assert 1 <= where <= 10 and GPIO[where] == f"{name}_S", name   # ADC1 only (ADC2 fights Wi-Fi)
        else:
            assert EXPANDER[where] == f"{name}_S", name
    nets = list(GPIO.values())
    assert len(nets) == len(set(nets))
    for u, n in SERIES.items():
        assert u in nets
    # nothing that must stay quiet at boot sits on a strapping pin except the DAC mute (pulled low)
    for g in STRAPS & set(GPIO):
        assert GPIO[g] in ("DAC_XSMT", "IN8_S"), g
    assert sorted(DEVKIT) == list(range(1, 45))
    used = [g for g in GPIO if g != 46]
    return len(used)


if __name__ == "__main__":
    print("GPIOs in use (besides the DAC mute):", check())
    for g, n in sorted(GPIO.items()):
        print(f"GPIO{g:<3} {SERIES.get(n, n)}")


# Board net classes: track width (mm), clearance (mm), nets. build_pcb.py and dsn_classes.py
# read this. HV = the speaker-sense inputs (DC 18 V + up to 36 Vpp before the 100 V caps).
NET_CLASSES = {
    "Power": (0.4, 0.2, ["+5V", "+3V3", "+3V3A", "+5VA", "AMP_AGND"]),
    "Supply": (0.6, 0.2, ["+5V_AMP", "ESP_5V", "Net-(JP1-C)"]),
    "HV": (0.3, 0.5, ["SENSE_L_IN", "SENSE_R_IN", "SENSE_L_AC", "SENSE_R_AC"]),
}
