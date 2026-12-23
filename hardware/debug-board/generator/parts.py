"""Maker and maker part number for every LCSC number the board uses, so the BOM works at any
assembler (PCBWay, Eurocircuits, ...), not only JLCPCB. Checked on lcsc.com on 15 Dec 2026
(C22843 and C2906002 on jlcpcb.com on 23 Dec 2026).

    LCSC number -> (manufacturer, manufacturer part number, description)
"""

PARTS = {
    # capacitors
    "C14663": ("YAGEO", "CC0603KRX7R9BB104", "Capacitor MLCC 100nF 50V X7R 10% 0603"),
    "C15849": ("Samsung Electro-Mechanics", "CL10A105KB8NNNC", "Capacitor MLCC 1uF 50V X5R 10% 0603"),
    "C23630": ("Samsung Electro-Mechanics", "CL10A225KO8NNNC", "Capacitor MLCC 2.2uF 16V X5R 10% 0603"),
    "C1588": ("Samsung Electro-Mechanics", "CL10B102KB8NNNC", "Capacitor MLCC 1nF 50V X7R 10% 0603"),
    "C1604": ("FH (Guangdong Fenghua)", "0603B222K500NT", "Capacitor MLCC 2.2nF 50V X7R 10% 0603"),
    "C15850": ("Samsung Electro-Mechanics", "CL21A106KAYNNNE", "Capacitor MLCC 10uF 25V X5R 10% 0805"),
    "C45783": ("Samsung Electro-Mechanics", "CL21A226MAQNNNE", "Capacitor MLCC 22uF 25V X5R 20% 0805"),
    "C28233": ("Samsung Electro-Mechanics", "CL21B104KCFNNNE", "Capacitor MLCC 100nF 100V X7R 10% 0805"),
    # resistors (thick film 1 %)
    "C23140": ("UNI-ROYAL", "0603WAF330JT5E", "Resistor 33R 1% 0.1W 0603"),
    "C22775": ("UNI-ROYAL", "0603WAF1000T5E", "Resistor 100R 1% 0.1W 0603"),
    "C22962": ("UNI-ROYAL", "0603WAF2200T5E", "Resistor 220R 1% 0.1W 0603"),
    "C23179": ("UNI-ROYAL", "0603WAF4700T5E", "Resistor 470R 1% 0.1W 0603"),
    "C21190": ("UNI-ROYAL", "0603WAF1001T5E", "Resistor 1k 1% 0.1W 0603"),
    "C22843": ("UNI-ROYAL", "0603WAF1501T5E", "Resistor 1.5k 1% 0.1W 0603"),
    "C4190": ("UNI-ROYAL", "0603WAF2201T5E", "Resistor 2.2k 1% 0.1W 0603"),
    "C23162": ("UNI-ROYAL", "0603WAF4701T5E", "Resistor 4.7k 1% 0.1W 0603"),
    "C25804": ("UNI-ROYAL", "0603WAF1002T5E", "Resistor 10k 1% 0.1W 0603"),
    "C22809": ("UNI-ROYAL", "0603WAF1502T5E", "Resistor 15k 1% 0.1W 0603"),
    "C4184": ("UNI-ROYAL", "0603WAF2002T5E", "Resistor 20k 1% 0.1W 0603"),
    "C25803": ("UNI-ROYAL", "0603WAF1003T5E", "Resistor 100k 1% 0.1W 0603"),
    "C22935": ("UNI-ROYAL", "0603WAF1004T5E", "Resistor 1M 1% 0.1W 0603"),
    "C17900": ("UNI-ROYAL", "1206W4F1003T5E", "Resistor 100k 1% 0.25W 200V 1206"),
    # diodes, LEDs, fuse, ferrite, transistors
    "C2290": ("Hubei KENTO Elec", "KT-0603W", "LED white 0603"),
    "C2286": ("Hubei KENTO Elec", "KT-0603R", "LED red 0603"),
    "C8598": ("JSCJ", "B5819W SL", "Schottky diode 40V 1A SOD-123"),
    "C7420333": ("R+O", "BAT54S", "Dual Schottky diode, series pair, 30V, SOT-23"),
    "C20801": ("RUILON", "SMD1206P110TF", "PTC resettable fuse 1.1A hold 6V 1206"),
    "C1002": ("Sunlord", "GZ1608D601TF", "Ferrite bead 600R at 100MHz 200mA 0603"),
    "C8545": ("JSCJ", "2N7002", "N-channel MOSFET 60V 115mA SOT-23"),
    # ICs
    "C51118": ("Diodes Incorporated", "AP2112K-3.3TRG1", "LDO regulator 3.3V 600mA SOT-23-5"),
    "C107671": ("Texas Instruments", "PCM5102APWR", "Stereo audio DAC, I2S, TSSOP-20"),
    "C55513": ("Texas Instruments", "PCM1808PWR", "Stereo audio ADC 24-bit, I2S, TSSOP-14"),
    "C130203": ("Texas Instruments", "TCA6416APWR", "16-bit I2C I/O expander, TSSOP-24"),
    "C484743": ("Texas Instruments", "SN74AHCT244PWR", "Octal buffer, 3-state, TTL inputs, TSSOP-20"),
    # connectors
    "C564042": ("Molex", "53261-1071", "PicoBlade 1.25 mm 10-pin header, right angle, SMD"),
    # J1: a plain header, because the cable's plug is too wide for a 2.0 mm box header (footprints.py).
    # HDGC HDGCPH20-PZ2-16 (C19191024) is the same part from another maker
    "C2906002": ("HCTL", "PZ200-2-16-Z", "2.0 mm 2x16 pin header, 4 mm pins, vertical, THT"),
    "C50981": ("BOOMELE", "2.54-1*20P", "2.54 mm 1x20 pin header, vertical, THT"),
    "C57369": ("BOOMELE", "2.54-1*10P", "2.54 mm 1x10 pin header, vertical, THT"),
    "C37208": ("BOOMELE", "2.54-1x6P", "2.54 mm 1x6 pin header, vertical, THT"),
    "C49257": ("BOOMELE", "2.54-1*3P", "2.54 mm 1x3 pin header, vertical, THT"),
    "C53055672": ("LXWCONN", "254PZ-1x2P-V", "2.54 mm 1x2 pin header, vertical, THT"),
    "C168945": ("Ckmtw (Shenzhen Cankemeng)", "B-2100S36P-B110", "2.54 mm 2x18 pin header, vertical, THT"),
    "C124386": ("Ckmtw (Shenzhen Cankemeng)", "B-2100S08P-B110", "2.54 mm 2x4 pin header, vertical, THT"),
    "C8465": ("KANGNEX", "WJ500V-5.08-2P", "2-pin 5.08 mm screw terminal, THT"),
    "C7499337": ("Megastar", "ZX-PM2.54-1-22PY", "2.54 mm 1x22 female socket header, 8.5 mm, THT"),
}

# parts with no single LCSC number in the schematic: generic description per footprint
GENERIC = {
    "PinHeader_1x08_P2.54mm_Vertical": "2.54 mm 1x8 pin header, vertical, THT",
}

# the plug-in ESP32 board: two female headers on this board, the DevKit itself bought separately.
# Hong Cheng C41376161 is the same part, but JLC had none in stock on 15 Dec 2026.
DEVKIT_SOCKET = "C7499337"
DEVKIT_NOTE = ("Espressif ESP32-S3-DevKitC-1-N16R8 (or -N8R8; -1U- versions have a u.FL antenna socket). "
               "Not a 'V' version (N32R16V etc.): its GPIO47/48 run at 1.8 V. Bought separately; "
               "the board carries two 1x22 2.54 mm female headers for it")
