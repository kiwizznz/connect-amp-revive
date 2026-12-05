import sys
sys.path.insert(0, '/tmp/hw/gen')
from schgen import Design

D = Design('sonos-brain', 'Sonos ZP120 explorer brain, rev 1')

# ---------------- constants ----------------
EXP = [1, 2, 3, 4, 5, 6, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 20, 21, 22, 29, 30, 31, 32]  # unknown header pins
AUD = [1, 2, 3, 6, 11, 12, 13, 14, 17, 18, 22, 29, 30, 31, 32]  # audio candidates
assert len(EXP) == 23 and len(AUD) == 15

def HP(n):
    if n in (7, 8): return '5V_HDR_RAW'
    if n in (23, 24, 25): return 'GND'
    if n in (26, 27, 28): return '3V3_HDR'
    if n == 19: return 'HP19_14VA'
    return 'HP%d' % n

FP_R = 'Resistor_SMD:R_0603_1608Metric'
FP_R4 = 'Resistor_SMD:R_Array_Convex_4x0603'
FP_C = 'Capacitor_SMD:C_0603_1608Metric'
FP_C8 = 'Capacitor_SMD:C_0805_2012Metric'
SOT23 = 'Package_TO_SOT_SMD:SOT-23'

def R(a, b, val, fp=FP_R, **k): return D.add('Device:R', 'R', val, fp, {1: a, 2: b}, **k)
def C(a, b, val, fp=FP_C, **k): return D.add('Device:C', 'C', val, fp, {1: a, 2: b}, **k)
def CLAMP(sig):  # BAT54S: pin1 A (to GND), pin2 K (to 3V3), pin3 common = signal
    return D.add('Diode:BAT54S', 'D', 'BAT54S', SOT23, {1: 'GND', 2: '+3V3', 3: sig})

# ---------------- expander signal allocation ----------------
# Pull-high is only fitted on pins that do not already have a pull-up on the amp side
# (pin 21 idles low; 3/6/17/18/30/32 float; 12/14/22 look capacitive).
PH_PINS = [3, 6, 12, 14, 17, 18, 21, 22, 30, 32]
N_EXPANDERS = 3
SIGS = ['PL_%d' % p for p in EXP] + ['PH_%d' % p for p in PH_PINS]
SIGS += ['AL_S0', 'AL_S1', 'AL_S2', 'AL_S3', 'AL_EN_N', 'AR_S0', 'AR_S1', 'AR_S2', 'AR_S3', 'AR_EN_N',
         'RB_S0', 'RB_S1', 'RB_S2', 'RB_S3', 'X_SPARE1']
assert len(SIGS) == 16 * N_EXPANDERS, len(SIGS)
PULLDOWN = [s for s in SIGS if s.startswith(('PL_', 'PH_', 'X_SPARE'))] + ['RB_S0', 'RB_S1']
PULLUP = ['AL_EN_N', 'AR_EN_N', 'RBA_EN_N', 'RBB_EN_N']
assert len(PULLDOWN) % 4 == 0, len(PULLDOWN)

# ================= Sheet: power, header, USB =================
D.sheet('Power, header and USB', 'power.kicad_sch')
# Footprint pad p -> header pin n in Chris's numbering. Beep test (2026-12-05) showed the old brain's silkscreen
# numbers equal Chris's header numbers. Footprint is rotated 90 deg on the PCB: pad 1 at the hole-2 end, odd pads
# in the chip-side row, the same layout as the old J15503 silkscreen. So the mapping is the identity.
def pad_to_header(p):
    return p
assert sorted(pad_to_header(p) for p in range(1, 33)) == list(range(1, 33))
D.group('J1: 32-pin socket to the middle board (replaces J15503)',
        'Labels HPn use header pin numbers from Chris\'s meter readings (7/8 = 5V, 26-28 = 3.3V, 23-25 = GND, 19 = +14VA). Symbol pin numbers = footprint pads = header pin numbers (confirmed by beep test).')
D.add('Connector_Generic:Conn_02x16_Odd_Even', 'J', 'J15503 replacement, 2x16 2.0mm SMD socket',
      'Connector_PinSocket_2.00mm:PinSocket_2x16_P2.00mm_Vertical_SMD', {p: HP(pad_to_header(p)) for p in range(1, 33)})
D.group('5V input from header pins 7/8: polyfuse, TVS (also blows the fuse if reversed), OR-ed with USB')
D.add('Device:Polyfuse', 'F', '1.1A hold', 'Fuse:Fuse_1206_3216Metric', {1: '5V_HDR_RAW', 2: '+5V_HDR'})
D.add('Device:D_Zener', 'D', 'SMAJ5.0A (TVS)', 'Diode_SMD:D_SMA', {1: '+5V_HDR', 2: 'GND'})
C('+5V_HDR', 'GND', '10uF 16V', FP_C8)
D.add('Device:D_Schottky', 'D', 'SS14', 'Diode_SMD:D_SMA', {1: '+5V', 2: '+5V_HDR'})
D.add('Device:D_Schottky', 'D', 'SS14', 'Diode_SMD:D_SMA', {1: '+5V', 2: 'VBUS'})
D.group('3.3V buck: TLV62569, 2A. Vout = 0.6 x (1 + 150k/33k) = 3.33V')
D.add('Regulator_Switching:TLV62569DBV', 'U', 'TLV62569DBV', 'Package_TO_SOT_SMD:SOT-23-5',
      {1: '+5V', 2: 'GND', 3: 'BUCK_SW', 4: '+5V', 5: 'BUCK_FB'})
C('+5V', 'GND', '10uF 16V', FP_C8)
D.add('Device:L', 'L', '2.2uH 3A', 'Inductor_SMD:L_Changjiang_FNR4030S', {1: 'BUCK_SW', 2: '+3V3'})
R('+3V3', 'BUCK_FB', '150k')
R('BUCK_FB', 'GND', '33k')
C('+3V3', 'BUCK_FB', '22pF')
C('+3V3', 'GND', '22uF 10V', FP_C8)
C('+3V3', 'GND', '22uF 10V', FP_C8)
D.group('Header 3.3V (pins 26-28): solder jumper, OPEN by default (we make our own 3.3V)')
D.add('Jumper:SolderJumper_2_Open', 'JP', 'HDR_3V3_LINK', 'Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm', {1: '3V3_HDR', 2: '+3V3'})
D.group('USB-C: flashing, console and bench power (5.1k = sink)')
D.add('Connector:USB_C_Receptacle_USB2.0_16P', 'J', 'USB-C', 'Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12',
      {'A1': 'GND', 'A4': 'VBUS', 'A5': 'USB_CC1', 'B5': 'USB_CC2', 'A6': 'USB_DP', 'B6': 'USB_DP',
       'A7': 'USB_DN', 'B7': 'USB_DN', 'S1': 'GND'}, nc=('A8', 'B8'))
R('USB_CC1', 'GND', '5.1k')
R('USB_CC2', 'GND', '5.1k')
D.add('Power_Protection:USBLC6-2SC6', 'U', 'USBLC6-2SC6', 'Package_TO_SOT_SMD:SOT-23-6',
      {1: 'USB_DN', 6: 'USB_DN', 3: 'USB_DP', 4: 'USB_DP', 2: 'GND', 5: 'VBUS'})
D.group('Power flags (for the electrical rules check) and mounting holes (slotted, not connected)')
for n in ['GND', '+5V', '+5V_HDR', 'VBUS', '+3V3', '5V_HDR_RAW']:
    D.add('power:PWR_FLAG', '#FLG', 'PWR_FLAG', '', {1: n})
for i in range(3):
    D.add('Mechanical:MountingHole', 'H', 'Slotted ~4.5mm', 'MountingHole:MountingHole_3.2mm_M3', {})

# ================= Sheet: MCU, DAC, front panel =================
D.sheet('ESP32-S3, DAC and front panel', 'mcu.kicad_sch')
D.group('ESP32-S3-WROOM-1U-N16R8 (u.FL antenna socket for the Sonos antennas)',
        'IO35-37 are used by the octal PSRAM. IO3/45/46 are boot straps, left at default.')
D.add('RF_Module:ESP32-S3-WROOM-1', 'U', 'ESP32-S3-WROOM-1U-N16R8', 'RF_Module:ESP32-S3-WROOM-1U', {
    1: 'GND', 2: '+3V3', 3: 'ESP_EN', 27: 'ESP_BOOT',
    39: 'ADC_A', 38: 'ADC_B', 4: 'I2S_BCK', 5: 'I2S_LRCK', 6: 'I2S_DIN', 7: 'EXP_INT_N',
    12: 'I2C_SDA', 17: 'I2C_SCL',
    18: 'FP_IO1', 19: 'FP_IO2', 20: 'FP_IO3', 21: 'FP_IO4', 22: 'FP_IO5', 8: 'FP_IO6', 9: 'FP_IO7',
    10: 'FP_IO8', 11: 'FP_IO9', 23: 'FP_IO10',
    13: 'USB_DN', 14: 'USB_DP', 31: 'DAC_XSMT', 32: 'EXP_RESET_N', 33: 'HP1_DIRECT', 34: 'HP2_DIRECT',
    35: 'RBA_EN_N', 24: 'RBB_EN_N',
    25: 'STATUS_LED', 36: 'ESP_RXD0', 37: 'ESP_TXD0'},
    nc=('15', '16', '26', '28', '29', '30'))
C('+3V3', 'GND', '10uF 10V', FP_C8)
C('+3V3', 'GND', '100nF')
R('+3V3', 'ESP_EN', '10k')
C('ESP_EN', 'GND', '1uF')
D.add('Switch:SW_Push', 'SW', 'RESET', 'Button_Switch_SMD:SW_Push_1P1T_XKB_TS-1187A', {1: 'ESP_EN', 2: 'GND'})
R('+3V3', 'ESP_BOOT', '10k')
D.add('Switch:SW_Push', 'SW', 'BOOT', 'Button_Switch_SMD:SW_Push_1P1T_XKB_TS-1187A', {1: 'ESP_BOOT', 2: 'GND'})
D.add('Connector_Generic:Conn_01x03', 'J', 'UART0 (debug, optional)', 'Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical',
      {1: 'ESP_TXD0', 2: 'ESP_RXD0', 3: 'GND'}, props={'DNP': 'not fitted'})
D.add('Device:LED', 'D', 'Status LED (red)', 'LED_SMD:LED_0603_1608Metric', {1: 'GND', 2: 'LED_A'})
R('STATUS_LED', 'LED_A', '1k')
D.group('I2C bus (4 expanders), interrupt and safe-start pulls',
        'EXP_RESET_N pulled LOW: all expanders held in reset (every header switch off) until firmware releases them. DAC_XSMT pulled LOW: DAC muted.')
R('+3V3', 'I2C_SDA', '4.7k')
R('+3V3', 'I2C_SCL', '4.7k')
R('+3V3', 'EXP_INT_N', '10k')
R('EXP_RESET_N', 'GND', '10k')
R('DAC_XSMT', 'GND', '10k')
D.group('DAC: PCM5102A, hardware mode (I2S, normal filter, no de-emphasis), PLL clocked from BCK (SCK grounded)',
        'Ground-centred 2.1 Vrms outputs; firmware scales audio to about -12 dB so the 3.3 V audio switches never clip. (PCM5122 was out of stock at LCSC.)')
D.add('Audio:PCM5102A', 'U', 'PCM5102APWR', 'Package_SO:TSSOP-20_4.4x6.5mm_P0.65mm', {
    1: '+3V3', 8: '+3V3', 20: '+3V3', 3: 'GND', 9: 'GND', 19: 'GND',
    2: 'DAC_CAPP', 4: 'DAC_CAPM', 5: 'DAC_VNEG', 18: 'DAC_LDOO',
    10: 'GND', 11: 'GND', 16: 'GND', 12: 'GND',
    13: 'I2S_BCK', 14: 'I2S_DIN', 15: 'I2S_LRCK', 17: 'DAC_XSMT',
    6: 'DAC_OUTL', 7: 'DAC_OUTR'})
C('DAC_CAPP', 'DAC_CAPM', '2.2uF')
C('DAC_VNEG', 'GND', '2.2uF')
C('DAC_LDOO', 'GND', '2.2uF')
for i in range(3):
    C('+3V3', 'GND', '100nF')
C('+3V3', 'GND', '10uF 10V', FP_C8)
R('DAC_OUTL', 'DAC_L', '470')
C('DAC_L', 'GND', '2.2nF')
R('DAC_OUTR', 'DAC_R', '470')
C('DAC_R', 'GND', '2.2nF')
D.group('Front panel: 10-pin 1.25mm socket, same as old J15007. Every line: 1k series + clamp, so firmware can find buttons and LED lines.')
D.add('Connector_Generic:Conn_01x10', 'J', 'J15007 replacement (PicoBlade 53261-1071)',
      'Connector_Molex:Molex_PicoBlade_53261-1071_1x10-1MP_P1.25mm_Horizontal', {k: 'FP_PIN%d' % k for k in range(1, 11)})
for k in range(1, 11):
    R('FP_PIN%d' % k, 'FP_IO%d' % k, '1k')
    CLAMP('FP_IO%d' % k)
D.group('Optional direct link from header pins 1/2 to ESP32 IO40/41 (for a possible I2C temp sensor). Jumpers OPEN by default.')
for n in (1, 2):
    D.add('Jumper:SolderJumper_2_Open', 'JP', 'HP%d_LINK' % n, 'Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm', {1: 'HP%d' % n, 2: 'HP%d_J' % n})
    R('HP%d_J' % n, 'HP%d_DIRECT' % n, '1k')
    CLAMP('HP%d_DIRECT' % n)

# ================= Sheet: expanders =================
D.sheet('I/O expanders', 'expanders.kicad_sch')
D.group('3x MCP23017 (I2C 0x20-0x22), 48 outputs. In reset all pins float and the resistor packs hold every switch OFF.',
        'PL_n = pull header pin n low, PH_n = pull header pin n high, AL/AR = left/right audio switch, RB = readback switches.')
for k in range(N_EXPANDERS):
    sig = SIGS[16 * k:16 * (k + 1)]
    nets = {9: '+3V3', 10: 'GND', 12: 'I2C_SCL', 13: 'I2C_SDA', 18: 'EXP_RESET_N', 19: 'EXP_INT_N', 20: 'EXP_INT_N',
            15: '+3V3' if k & 1 else 'GND', 16: '+3V3' if k & 2 else 'GND', 17: 'GND'}
    for i in range(8):
        nets[21 + i] = sig[i]      # GPA0..7
        nets[1 + i] = sig[8 + i]   # GPB0..7
    D.add('Interface_Expansion:MCP23017_SS', 'U', 'MCP23017-E/SS (0x%02X)' % (0x20 + k), 'Package_SO:SSOP-28_5.3x10.2mm_P0.65mm', nets)
    C('+3V3', 'GND', '100nF')
D.group('Default-off resistor packs: 10k pull-downs on every switch gate, 10k pull-ups on the four multiplexer enables (active low)')
for i in range(0, len(PULLDOWN), 4):
    s = PULLDOWN[i:i + 4]
    D.add('Device:R_Pack04', 'RN', '4x10k', FP_R4, {1: s[0], 2: s[1], 3: s[2], 4: s[3], 5: 'GND', 6: 'GND', 7: 'GND', 8: 'GND'})
D.add('Device:R_Pack04', 'RN', '4x10k', FP_R4, {1: PULLUP[0], 2: PULLUP[1], 3: PULLUP[2], 4: PULLUP[3], 5: '+3V3', 6: '+3V3', 7: '+3V3', 8: '+3V3'})

# ================= Sheets: explorer channels =================
D.sheet('Explorer channels', 'explorer.kicad_sch')
for p in EXP:
    D.group('Header pin %d' % p)
    n = HP(p)
    if p not in PH_PINS:
        D.add('Transistor_FET:2N7002', 'Q', '2N7002 (pull low)', SOT23, {1: 'PL_%d' % p, 2: 'GND', 3: 'PLD_%d' % p})
        R('PLD_%d' % p, n, '100')
        continue
    q = D.add('Transistor_FET:FDG1024NZ', 'Q', '2N7002DW', 'Package_TO_SOT_SMD:SOT-363_SC-70-6',
              {1: 'GND', 2: 'PL_%d' % p, 6: 'PLD_%d' % p}, unit=1)
    R('PLD_%d' % p, n, '100')
    D.add('Transistor_FET:FDG1024NZ', 'Q', '2N7002DW', 'Package_TO_SOT_SMD:SOT-363_SC-70-6',
          {4: 'GND', 5: 'PH_%d' % p, 3: 'PHG_%d' % p}, unit=2, ref=q.ref)
    R('+5V_HDR', 'PHG_%d' % p, '100k')
    D.add('Transistor_FET:AO3401A', 'Q', 'AO3401A (pull high)', SOT23, {1: 'PHG_%d' % p, 2: '+5V_HDR', 3: 'PHD_%d' % p})
    R('PHD_%d' % p, 'PHR_%d' % p, '2.2k')
    D.add('Diode:1N4148WS', 'D', '1N4148WS', 'Diode_SMD:D_SOD-323', {1: n, 2: 'PHR_%d' % p})

# ================= Sheet: readback =================
D.sheet('Readback (voltage of every header pin)', 'readback.kicad_sch')
RBA = list(range(1, 17))
RBB = [17, 18, 19, 20, 21, 22, 26, 27, 28, 29, 30, 31, 32]
D.group('Two CD74HC4067 into ESP32 ADC. 1M series + 82k at the ADC = 13:1 divider, reads 0-36V. The 1M limits current into the switch\'s own clamp diodes to under 40uA, so unselected pins see almost no load.')
for name, lst, en, adc in (('A', RBA, 'RBA_EN_N', 'ADC_A'), ('B', RBB, 'RBB_EN_N', 'ADC_B')):
    nets = {24: '+3V3', 12: 'GND', 10: 'RB_S0', 11: 'RB_S1', 14: 'RB_S2', 13: 'RB_S3', 15: en, 1: adc}
    chan_pins = [9, 8, 7, 6, 5, 4, 3, 2, 23, 22, 21, 20, 19, 18, 17, 16]  # I0..I15
    for i in range(16):
        if i < len(lst): nets[chan_pins[i]] = 'RB_%d' % lst[i]
        elif name == 'B' and i == len(lst): nets[chan_pins[i]] = 'RB_5V'
        else: nets[chan_pins[i]] = 'GND'
    D.add('74xx:CD74HC4067M', 'U', 'CD74HC4067M96 (readback %s)' % name, 'Package_SO:SOIC-24W_7.5x15.4mm_P1.27mm', nets)
    C('+3V3', 'GND', '100nF')
    R(adc, 'GND', '82k')
    C(adc, 'GND', '10nF')
for p in RBA + RBB + ['5V']:
    D.group('Readback %s' % (('pin %d' % p) if p != '5V' else 'board +5V (self-test)'))
    src = HP(p) if p != '5V' else '+5V'
    R(src, 'RB_%s' % p, '1M')

# ================= Sheet: audio switches =================
D.sheet('Audio switches', 'audio.kicad_sch')
D.group('Left/right DAC outputs, AC-coupled and biased to 1.65V, each into a CD74HC4067 that can feed any of the 15 audio candidate pins.')
for side, dac in (('L', 'DAC_L'), ('R', 'DAC_R')):
    C(dac, 'A%s_COM' % side, '2.2uF')
    R('+3V3', 'A%s_COM' % side, '100k')
    R('A%s_COM' % side, 'GND', '100k')
    nets = {24: '+3V3', 12: 'GND', 10: 'A%s_S0' % side, 11: 'A%s_S1' % side, 14: 'A%s_S2' % side, 13: 'A%s_S3' % side,
            15: 'A%s_EN_N' % side, 1: 'A%s_COM' % side}
    chan_pins = [9, 8, 7, 6, 5, 4, 3, 2, 23, 22, 21, 20, 19, 18, 17, 16]
    for i in range(15): nets[chan_pins[i]] = 'AU_%d' % AUD[i]
    D.add('74xx:CD74HC4067M', 'U', 'CD74HC4067M96 (audio %s)' % side, 'Package_SO:SOIC-24W_7.5x15.4mm_P1.27mm', nets, nc=('16',))  # I15 = park, unconnected
    C('+3V3', 'GND', '100nF')
for p in AUD:
    D.group('Audio path to header pin %d: 2.2k, 1uF 50V coupling capacitor' % p)
    R('AU_%d' % p, 'AUC_%d' % p, '2.2k')
    C('AUC_%d' % p, HP(p), '1uF 50V', FP_C8)

D.root_notes = ["""Rev 1 "explorer" brain for the Sonos ZP120 / Connect:Amp.
Plugs onto the middle board's 32-pin header in place of the old CPU board.

Safe by default: at power-up every header switch is OFF,
the audio switches are disabled and the DAC is muted.
Firmware then maps the unknown pins (pull low / pull high /
read voltage / send a test tone) from a web page.

Ratings: every part touching a header pin is rated >= 30 V
(2N7002 60 V, 1N4148WS 75 V, 1M readback resistors, 50 V caps).
The pull-high path is diode-blocked so a higher voltage on a pin
can never reach our 5V rail.

One explorer channel (x23 unknown pins):
  pull low  = 2N7002 + 100R to ground
  pull high (only pins 3,6,12,14,17,18,21,22,30,32, the ones with
             no pull-up of their own) = AO3401A + 2.2k + 1N4148 from header 5V
  read      = 1M into a 16-way switch, then the ESP32 ADC
Audio candidates (x15) also get 2.2k + 1uF 50V from the
left/right audio switches.

Expanders: MCP23017 at 0x20-0x22. DAC: PCM5102A (no I2C)."""]

LCSC_BY_VALUE = {
    'BAT54S': 'C916425', '1N4148WS': 'C2128', 'SS14': 'C2480', 'SMAJ5.0A (TVS)': 'C113952', '1.1A hold': 'C20801',
    'TLV62569DBV': 'C141836', '2.2uH 3A': 'C167869', 'USB-C': 'C165948', 'USBLC6-2SC6': 'C7519',
    'ESP32-S3-WROOM-1U-N16R8': 'C3013946', 'RESET': 'C318884', 'BOOT': 'C318884', 'Status LED (red)': 'C2286',
    'PCM5102APWR': 'C107671', '4x10k': 'C29718',
    'J15503 replacement, 2x16 2.0mm SMD socket': 'C3975180', 'J15007 replacement (PicoBlade 53261-1071)': 'C564042',
    '100': 'C22775', '470': 'C23179', '1k': 'C21190', '2.2k': 'C4190', '4.7k': 'C23162', '5.1k': 'C23186',
    '10k': 'C25804', '33k': 'C4216', '82k': 'C23254', '100k': 'C25803', '150k': 'C22807', '1M': 'C22935',
    '22pF': 'C1653', '2.2nF': 'C1604', '10nF': 'C57112', '100nF': 'C14663', '1uF': 'C15849', '2.2uF': 'C23630',
    '1uF 50V': 'C28323', '10uF 10V': 'C15850', '10uF 16V': 'C15850', '22uF 10V': 'C45783',
}
for p in D.all_parts:
    v = p.value
    if v.startswith('MCP23017'): code = 'C506653'
    elif v.startswith('CD74HC4067'): code = 'C496123'
    elif v == '2N7002DW': code = 'C5190214'
    elif v.startswith('2N7002'): code = 'C8545'
    elif v.startswith('AO3401A'): code = 'C15127'
    else: code = LCSC_BY_VALUE.get(v)
    if code: p.props['LCSC'] = code

if __name__ == '__main__':
    pages = D.write('/tmp/hw/kicad')
    for n, f, items in pages:
        print(f, n, sum(1 for i in items if i[0] == 'part'))
    print('parts', len([p for p in D.all_parts if not p.ref.startswith('#')]))
