# Debug board, rev B

> 🚧 **Laid out and routed, not ordered.** 2 layers, 100 × 100 mm, every SMD part on the top side, KiCad's DRC clean. The ESP32 is a plug-in ESP32-S3-DevKitC-1, so a fried one is swapped in seconds. The schematic was self-reviewed on 15 Dec 2026 (answers below) instead of waiting for an outside review. Nothing gets ordered until Chris approves the order. This board replaces carrier rev A ([`../carrier/`](../carrier/)) as the next board to build.

The first board to plug into the amp. Its job is to finish mapping the 32-pin header in software and to let the firmware learn the amp safely. It is meant to be easy to change, not final:

- **It sits outside the case on standoffs** and reaches the middle board through a 32-way ribbon.
- **Every amp signal line goes through a jumper patch panel.** 18 jumpers give the known pin map. Pull one and a jumper lead moves that line to any other driver or input.
- **General drivers and inputs, not one circuit per pin:** 4 pull-low drivers, 4 drive-high (5 V) drivers and 12 protected input channels.
- **The ESP32 plugs in.** An Espressif ESP32-S3-DevKitC-1 sits in two 1x22 sockets. It brings its own USB ports, BOOT and RESET buttons and 3.3 V regulator. If an experiment kills it, a new one goes in.
- **It can hear the amp.** A speaker-sense ADC clips onto the speaker terminals, and a header takes an I2S microphone module.
- **LEDs and test points everywhere:** rails, ribbon polarity, every driver command, every amp line on a test pin, plus an expansion header.

| File | What |
|---|---|
| [`debugboard-revB-block-diagram.png`](debugboard-revB-block-diagram.png) ([SVG](debugboard-revB-block-diagram.svg)) | **Start here** |
| [`debugboard-revB-schematic.pdf`](debugboard-revB-schematic.pdf) | The KiCad schematic: a cover page and 6 sheets, each with notes |
| [`debugboard-revB-bom.csv`](debugboard-revB-bom.csv) | Full parts list with maker part numbers, including the through-hole connectors and DNP pads |
| [`debugboard-revB-top.png`](debugboard-revB-top.png), [`debugboard-revB-bottom.png`](debugboard-revB-bottom.png) | Renders of the routed board |
| [`fab/`](fab/) | **Order files:** gerbers + drill (zip), JLCPCB BOM and CPL, an assembler-neutral BOM (CSV and Excel) and centroid for PCBWay or anyone else, DRC report |
| [`kicad/`](kicad/) | KiCad 7 project: schematic and routed board. Open `kicad/debugboard.kicad_pro` |
| [`generator/`](generator/) | The Python that writes everything. `design.py` holds the pin and GPIO tables, `build_kicad.py` draws the sheets, `netcheck.py` compares KiCad's own netlist with both, `build_pcb.py` places the board, `ses_import.py` brings in the routing (and `maze.py` routes the few links Freerouting leaves open), `fab.py` writes the order files, `render.py` the pictures, `build.sh` runs it all |

![Block diagram](debugboard-revB-block-diagram.png)

## The sheets

| Sheet | Contents |
|---|---|
| 1. Amp connector | J1 keyed 2x16 2.0 mm box header (ribbon to the middle board), J3 patch panel (2x18, 18 jumpers), J4 test row (all 18 lines), J5 spare drivers, JP2 amp-ground link, ribbon polarity LEDs, test pads for the amp's +14VA and 3.3 V |
| 2. Power | JP1 picks the 5 V source (the amp or the DevKit's USB) → F1 PTC → +5V. D6 feeds the DevKit's 5V pin. U3 AP2112K-3.3 → +3V3 for this board's parts. A LED on each rail |
| 3. ESP32 | U1: two 1x22 sockets for an ESP32-S3-DevKitC-1, 33R series resistors on the I2S lines, the expander's reset from the DevKit's EN, J7 expansion header, J11 logic-analyser header (not fitted) |
| 4. Audio | U5 PCM5102A DAC (TI's reference circuit) with its own LDO U9, U6 PCM1808 ADC for speaker sense through J8, J9 I2S mic header |
| 5. Drivers | U7 TCA6416A I/O expander, Q1-Q4 pull-low drivers (2N7002), U8 74AHCT244 on 5 V for the drive-high drivers and the front-panel LEDs |
| 6. Inputs and front panel | IN1-IN12 input channels (20k + BAT54S clamp + 1 nF), J2 front-panel socket (PicoBlade, the original cable) and J10 (the same pins on 2.54 mm), button pull-ups |

## Patch panel defaults

Each J3 row joins one J1 line (lower pin) to a function (upper pin); the silkscreen names both. Power and ground are wired directly: 7 = +5V from the amp, 23/24 = ground, 9/10/15/16/20 = the amp's ground group (joined to ours by JP2), 8 and 25 = ribbon polarity LEDs only, 19 and 26 = test pads only, 27/28 = open. Evidence for each line is in [`docs/pin-map.md`](../../docs/pin-map.md).

| J1 pin | What we know | Default jumper to |
|---|---|---|
| 1 | Fault flag: low only when the amp latched a fault | IN11 (expander) |
| 2 | Unknown | IN1 |
| 3 | Follows play, floats otherwise | IN2 |
| 4 | Pull low = play / unmute | PL1 |
| 5 | Pull low = mute (latches) | PL2 |
| 6 | Follows play | IN3 |
| 11 | Unknown, high-Z pair with 13 | IN4 |
| 12 | Audio right in | DAC_R |
| 13 | Unknown | IN5 |
| 14 | Audio left in | DAC_L |
| 17 | Left speaker present (read while muted) | IN6 |
| 18 | Right speaker present (read while muted) | IN7 |
| 21 | ~8.9k to ground, maybe a thermistor | IN8 (10k pull-up fitted) |
| 22 | Unknown | IN9 |
| 29 | Drive high = 36 V rail on | DH1 |
| 30 | High when the 36 V rail is on | IN12 (expander) |
| 31 | Unknown PSU control; driving it high changed nothing | DH2 |
| 32 | 2.26 V with the rail on, floats in standby | IN10 |

Spare on J5: PL3, PL4, DH3, DH4.

## ESP32 pins

U1 is two 1x22 female headers, 22.86 mm (0.9 in) apart, that take an Espressif **ESP32-S3-DevKitC-1** (v1.1 pinout). U1's pads 1-22 are the DevKit's J1 header (3V3 end by the antenna), pads 23-44 its J3 header. The DevKit's 5V pin takes the board's 5 V, its RST (EN) pin also resets the expander, and its 3V3 pins are left open.

IN1-IN10 use the ten ADC1 pins (GPIO1-10; ADC2 stops while Wi-Fi is on). They are not in numeric order: the order follows the DevKit's header pins, so the row of input channels routes to the sockets without crossings.

| Input | IN1 | IN2 | IN3 | IN4 | IN5 | IN6 | IN7 | IN8 | IN9 | IN10 |
|---|---|---|---|---|---|---|---|---|---|---|
| GPIO | 1 | 2 | 4 | 5 | 6 | 7 | 8 | 3 | 9 | 10 |

| GPIO | Use | | GPIO | Use |
|---|---|---|---|---|
| 0 | BOOT button (on the DevKit), not connected | | 21 | I2C SCL |
| 1-10 | IN1-IN10 (table above) | | 35-37 | Not connected (octal PSRAM) |
| 11 | I2S MCLK (to U6) | | 38 | The DevKit's RGB LED: use it as the status LED |
| 12 | I2S BCK (U5 and U6) | | 39, 40, 41, 42 | Front-panel LEDs red, white, orange, green (via U8) |
| 13 | I2S data out (U5) | | 45 | Not connected (strap) |
| 14 | I2S LRCK (U5 and U6) | | 46 | DAC soft mute (100k pull-down = muted; a strap that must be low for download mode) |
| 15 | I2S data in (U6) | | 47 | I2C SDA |
| 16, 17, 18 | Mic SCK, WS, SD (I2S1) | | 48 | Expander interrupt |
| 19, 20 | The DevKit's native USB, not connected | | TX, RX | The DevKit's USB-UART, not connected |

U7 (TCA6416A, I2C address 0x20): P0_0-P0_3 = PL1-PL4, P0_4-P0_7 = DH1-DH4, P1_0 = DH enable (active low, pulled up = off), P1_1-P1_3 = mute, volume up, volume down, P1_4/P1_5 = IN11/IN12, P1_6/P1_7 = spare (J7).

## Design choices

- **Off at power-up and reset.** Gate pull-downs hold Q1-Q4 off. U8's drive-high half stays high-Z until firmware pulls its enable low, so J1-29 is held low by the amp's own ~110k and the 36 V rail stays off. U8's inputs have 100k pull-downs. The DAC's soft mute is pulled on. U7 sits in reset while the DevKit's EN is low, and also while no DevKit is plugged in (1M pull-down on its reset). A software reset doesn't reset U7, so firmware sets it to the safe state first thing.
- **Pull-low drivers** copy the old board's 74LVC06 open-drain outputs: 2N7002 with 220R in the drain. Pulling J1-4 against its 5.83k pull-up gives under 0.2 V. The 220R limits the current if a driver is patched onto a line that is driven high.
- **Drive-high drivers** are a 74AHCT244 on 5 V with 1k in series. On the breadboard rig, 5 V through 1k on pin 29 turned the rail on. The chip's TTL inputs take 3.3 V logic.
- **Input channels** copy the breadboard rig: 20k series, BAT54S clamp to 0/3.3 V, 1 nF, then an ADC pin. Firmware switches the ESP32's own pull-up or pull-down (~45k) and reads weak and strong levels, as on the rig. Each channel has a 10k pull-up pad on the amp side (fitted only on IN8, the thermistor bias). The 1 nF keeps Wi-Fi picked up by the ribbon out of the clamp and the ADC. IN11/IN12 go to expander inputs, which have no pulls of their own, so they get 100k pull-downs.
- **Power.** JP1 picks where +5V comes from: the amp (J1-7) or the DevKit's USB port. It is one jumper, so only one source at a time: USB can never back-feed the amp's 5 V rail, and the amp can never back-feed a PC. F1 (1.1 A PTC) follows the jumper. With JP1 on AMP, the DevKit runs from +5V through D6, a Schottky into its 5V pin, so a USB cable left in the DevKit can't push current into the amp. The DevKit's own regulator powers the ESP32. U3 makes +3V3 for this board's parts (expander, clamps, pull-ups, the ADC's logic side), and the DevKit's 3V3 pins stay open so the two regulators never fight. U9, a second AP2112K, makes +3V3A for the DAC alone so Wi-Fi current steps stay out of the audio. No switching regulator on the board.
- **Ribbon polarity.** +5V is taken from J1-7 only and ground from J1-23/24 only. A reversed ribbon maps pin n to pin 33 − n, so with this choice no two amp rails meet through the board. J1-8 (5 V) and J1-25 (ground) only feed a white/red LED pair through 1k: white = right way round, red = reversed.
- **Speaker sense.** The amp's outputs are bridged (BTL): both terminals of a channel sit at about 18 V with the rail on and swing 0-36 V. A 100 nF 100 V capacitor comes first, so no DC flows from the terminals. Then 100k into a node held at 1.65 V by 15k/15k: 36 Vpp becomes 2.5 Vpp, under the PCM1808's 3 Vpp full scale. 1 nF, a BAT54S clamp and 1 µF follow. J8 has no ground pin on purpose: grounding a speaker terminal would short an output.
- **One I2S port, full duplex.** U5 and U6 share BCK, LRCK and MCLK; U6 runs as a slave. Firmware must use 32-bit slots (64 BCK per frame) because the PCM1808 doesn't accept 32 BCK per frame.
- **Audio is about 6 dB hotter than the old DAC.** Firmware caps the volume at -6 dB. The DAC outputs have 470R + 2.2 nF (TI's filter), then 1k in series, which also protects the DAC if a misplugged ribbon puts J1-14 on +14VA. A 1k shunt pad per channel (not fitted) makes a fixed pad.
- **ESP32: a plug-in DevKit** (Chris, 15 Dec 2026), so a fried ESP32 costs a swap, not a board. Use an **ESP32-S3-DevKitC-1-N16R8** (16 MB flash, 8 MB octal PSRAM, the current version) or an N8R8; squeezelite-esp32 and the ESPHome / Music Assistant builds want the PSRAM. A -1U version has a u.FL socket for an antenna outside the case. **Don't use an N32R16V or any other "V" version:** its GPIO47/48 run at 1.8 V, and this board puts 3.3 V pull-ups on them. Under the DevKit's PCB antenna the board has no copper at all.

## Review answers (self-review, 15 Dec 2026)

The outside review didn't happen, so each question was worked through against the datasheets.

1. **Power path.** The LM66100 in its "always-on" mode (CE to VOUT) only blocks reverse current after about 0.5 A flows backwards (TI's datasheet, reverse current blocking threshold), so USB could have kept the amp's 5 V rail alive through it. Replaced by **JP1, a 3-pin source jumper** (AMP / the DevKit's USB) feeding F1: no back-feed either way, the full 5 V on the 5 V parts, and the LM66100, SS14 and TVS are gone (three fewer extended parts). D6 feeds the DevKit from the board's 5 V.
2. **LDO dissipation.** The ESP32 and its Wi-Fi current now run from the DevKit's own regulator, so U3 only feeds this board's parts (a few tens of mA, under 0.1 W). U9 feeds the DAC's analog supply alone. Both are AP2112K-3.3, well inside their 600 mA rating.
3. **Speaker-sense front end.** Yes, cap first (100 nF, 100 V, X7R 0805). The terminals then see only ~108k AC load and no DC, so the speaker-detect lines J1-17/18 shouldn't notice it; check at bring-up anyway. The node is biased mid-supply by 15k/15k so the swing stays inside the clamp.
4. **Clocks.** 33R source resistors at the ESP32 are enough for 12.288 MHz MCLK over a few cm. The DAC sits under the DevKit, a few mm from its I2S pins, and BCK, data and LRCK are assigned to GPIO12-14 in the DAC's own pin order so the three lines don't cross.
5. **Grounding.** JP2 sits right next to J1, so the amp's ground group joins ours at the connector, as the old board did (0.1 Ω). Pulling JP2 kills the sound (the amp needs it), so it isn't a hum test; it can take an ammeter to see the current in that link. Hum or crackle risk is low: the ribbon has five wires in the amp's ground group and two logic grounds, and they carry only this board's own supply current (a few hundred mA).
6. **Audio through the patch panel.** Fine for a debug board: the neighbouring lines are slow, the DAC output is low impedance (1.5k), and the jumpers are 2.54 mm apart.
7. **Ribbon reversal.** Solved in the circuit rather than hoped for: one 5 V pin and two ground pins that never meet another rail when the plug is flipped, and the polarity LEDs. The middle board's header is a keyed box header (photo), and so is J1, so a keyed IDC cable can't go in backwards at either end. A plug shifted by a row is not protected: check the cable before the first power-up.
8. **Added:** a logic-analyser header (J11, not fitted) on the I2S and I2C lines, the 1 nF filters fitted on all inputs, 100k pull-downs on IN11/IN12, the TCA6416A (in stock) instead of the PCAL6416A (113 left at LCSC), and 1k series resistors on the DAC outputs. Then, at Chris's request, the soldered ESP32 module became a plug-in DevKit; its USB ports, buttons and RGB status LED replace the board's own.

## Board

- **2 layers, 100 × 100 mm, 1.6 mm, four M3 holes at the corners.** Every SMD part on the top side. Ground pours on both layers with stitching vias.
- **Signal flow from bottom to top.** J1 sits on the bottom edge. The J1 lines fan out to the J4 test row and the J3 patch panel, which line up column for column, and the panel's upper row feeds the row of 12 input channels and the drivers. The silkscreen names every J3 column twice: the J1 pin under it and the default function above it.
- **Blocks:** the DevKit plugs in across the top left, its antenna end over a copper-free area at the left edge and its USB ports facing right. The DAC, its LDO and the I2S resistors sit under it; it stands 11 mm clear of them on its headers. Power (JP1, F1, U3) and the rail LEDs (AMP, 5V, 3V3) are by its left end, the mic header on the left edge, the speaker-sense ADC next to J8 below them. The expander and the 5 V buffer sit right of the DevKit, with the front panel J2/J10 on the right edge; the drivers and their LEDs (a labelled row) fill the middle right.
- **Rules:** 0.25 mm signal tracks, 0.4 mm power, 0.6 mm for the 5 V feed, 0.2 mm clearance, 0.5 mm around the speaker-sense inputs (up to 36 V), 0.6/0.3 mm vias (0.8/0.4 mm on the power nets). Well inside JLCPCB's and PCBWay's standard 2-layer process.
- **Routing:** Freerouting 1.9 with a few hand pre-routes (GND fan-out vias, the LDOs' enable straps, the +14VA test pad, the ADC's 5 V feed through its ferrite bead). Freerouting left 4 short links open; a small grid router (`generator/maze.py`) joins them with the same clearances. KiCad's DRC: 0 errors, 0 warnings, 0 unconnected items ([`fab/debugboard-revB-drc-report.txt`](fab/debugboard-revB-drc-report.txt)).
- **Silkscreen:** every label is at least 0.8 mm tall with a 0.15 mm stroke, so it prints legibly. Part references that had no free spot next to their part are on the assembly (fab) layer only. The DevKit's outline, its pin 1 and "USB PORTS TO THE RIGHT" are printed, so it can't go in the wrong way round unnoticed.
- J1's footprint and the DevKit sockets are drawn in the project library (`kicad/debugboard.pretty`), because KiCad 7 has no 2.0 mm IDC box header. A plain 2.0 mm 2x16 pin header fits the same holes.

## Ordering (Chris approves first)

Two ways to get it made. Both use the same gerber zip, `fab/debugboard-revB-gerbers.zip` (RS-274X + Excellon drill).

**JLCPCB, Economic PCBA, top side:** upload the gerber zip, then `debugboard-revB-jlc-bom.csv` and `debugboard-revB-jlc-cpl.csv`, and pick **Economic** as the PCBA type. The board fits every Economic limit (one side, 2 layers, 1.6 mm, 2 to 50 boards, through-hole allowed) and JLC lists every part here as Economic-capable; Standard cost about $64 more for the same 5 boards (see the cost table). Three things on JLC's site (15 Dec 2026): pick the **HASL (with lead)** finish (or lead-free HASL or ENIG), because JLC's new default finish, OSP, only goes with Standard assembly; if the parts page leaves the U1A,U1B row unticked ("there may be multiple types of parts"), tick it; and in the dialog that opens when Confirm Parts Placement is set to Yes, tick "Do not confirm automatically", so nothing is built before you have seen the placement. J1 is the YIXINYING box header C56524906, because JLC takes the Kinghelm one (C53058878) for Standard assembly only. JLC draws that part's footprint after payment, which adds a day to the build. JLC fits every part, the through-hole sockets, headers and the screw terminal included (169 joints a board), so nothing needs soldering. U1 is listed as U1A and U1B, the DevKit's two 1x22 sockets. Through-hole parts are placed at the centre of their pads. In JLC's placement preview, check that J1's notch is on the side of the notch printed on the board (the bottom edge) and that J8's wire openings face the left board edge; turn them there if not. JLC's preview has no model for J1 yet, so it shows a placeholder there. Ticking "Confirm Parts Placement" has a JLC engineer check them as well, and JLC shows the final placement for you to confirm before it builds. Economic assembles all 5 boards or just 2 of them; the rest come bare.

The placement file's rotations were checked part by part against JLC's preview of 15 Dec 2026 (the pin-1 dot of every IC, transistor and diode on its pad 1). That check found the two AP2112K regulators (U3, U9, SOT-23-5) turned 90° on their pads; `fab.py` now turns SOT-23-5 parts by -90° instead of the 3-pin SOT-23's 180°.

**PCBWay or any other assembler:** upload the gerber zip, `debugboard-revB-assembly-bom.xlsx` (or the `.csv`) and `debugboard-revB-centroid.csv`. The BOM uses PCBWay's template columns and gives every part's maker and maker part number (the LCSC number is in the last column). Through-hole parts are marked THT, with a note asking for them to be fitted. The centroid lists the same parts with KiCad's own rotations, in the gerbers' coordinates; through-hole parts sit at the centre of their pads, and U1 is its two sockets U1A and U1B. The DNP pads (optional 10k pull-ups, the DAC's -6 dB shunts, the logic header J11) stay empty on purpose and are in neither file; the full BOM lists them.

**Don't mix the two sets.** JLC's BOM goes with JLC's CPL, the assembly BOM with the centroid. The PCBWay BOM uploaded to JLCPCB, for example, makes JLC report parts "missing from the CPL file".

**Through-hole parts** (fitted by the assembler, one set per board; all in stock at LCSC on 15 Dec 2026):

| Ref | Part | LCSC |
|---|---|---|
| U1A, U1B | 2.54 mm 1x22 female socket header, 8.5 mm (the DevKit's sockets) | C7499337 (Megastar ZX-PM2.54-1-22PY; JLC had no Hong Cheng C41376161 left) |
| J1 | 2.0 mm 2x16 shrouded IDC box header, vertical | C56524906 (YIXINYING YXY-JN2.0-32PIN-DIP-H5.7). The Kinghelm KH-2.0DC3-2X16P-H5.7 (C53058878) fits too, but JLC fits it only with Standard assembly; a plain 2.0 mm 2x16 pin header also fits the same holes |
| J3 | 2.54 mm 2x18 pin header | C168945 (Ckmtw B-2100S36P-B110) |
| J4 | 2.54 mm 1x20 pin header | C50981 |
| J5, J9 | 2.54 mm 1x6 pin header | C37208 |
| J7 | 2.54 mm 2x4 pin header | C124386 (Ckmtw B-2100S08P-B110) |
| J8 | 5.08 mm 2-pin screw terminal | C8465 |
| J10 | 2.54 mm 1x10 pin header | C57369 |
| JP1 | 2.54 mm 1x3 pin header | C49257 |
| JP2 | 2.54 mm 1x2 pin header | C53055672 (LXWCONN 254PZ-1x2P-V) |

The 20 jumper shunts (18 on J3, one each on JP1 and JP2) just push on, so they are bought separately.

**Also needed:** the DevKit, an Espressif ESP32-S3-DevKitC-1-N16R8 (or N8R8; not a "V" version), about US$15-20 from Espressif's distributors, two if you want a spare; a 2.0 mm 32-way IDC ribbon, socket to socket, pin 1 to pin 1 (for example Samtec TCSD-16-D, or two 2.0 mm 2x16 IDC sockets crimped onto 1.0 mm grey ribbon); an INMP441 microphone module; 4 M3 standoffs; about 20 jumper shunts. A 2.4 GHz antenna with a u.FL lead only for a -1U DevKit.

**Cost** for 5 boards fully assembled at JLCPCB, through-hole connectors included (USD). Both columns are JLC quotes of 15 Dec 2026 for the same order: Standard as Chris first got it, Economic after the changes above. JLC showed the Economic one in Australian dollars (A$154.97 in all); it is converted here at JLC's own rate (1 USD = 1.548 AUD), and JLC charges in USD.

| Item | Standard (quoted) | Economic (quoted) |
|---|---|---|
| Setup and stencil | $34.02 | $9.79 |
| Part loading | $52.70 (all 34 SMD part types at $1.55) | $21.63 (only the 7 extended SMD types at $3.09; basic and preferred parts load free) |
| Parts (44 BOM lines, through-hole parts included) | $46.39 | $44.01 |
| SMD joints (446 a board) | $4.77 | $3.83 |
| Through-hole joints (169 a board) and the per-order soldering fee | $15.49 | $15.49 |
| Confirm parts placement | $0.45 | $0.45 |
| Nitrogen reflow (optional) | | $0.91 |
| Packaging | $0.51 | free |
| **Assembly** | **$154.33** | **$96.11** |
| Bare PCB (5 boards) | $9.30 | $4.00 |
| **Total before shipping and GST** | **$163.63** | **$100.11** |

Shipping to Australia (about $20-25 by courier) and 10% GST come on top: **about $135 in all with Economic (about $27 a board)**, against about $202 with Standard.

- The 7 extended SMD types left are the PTC fuse, the AP2112K regulators, the DAC, the ADC, the I/O expander, the '244 driver and the PicoBlade socket. None has a basic or preferred drop-in. The LEDs (red, and white for RIBBON OK) and the BAT54S (a preferred part) were picked to load free; the earlier yellow-green LEDs and the other BAT54S brand cost about $6 more in loading fees.
- Assembling only 2 of the 5 boards (Economic's smallest batch; the other 3 come bare): JLC quoted $60.81 for assembly and $64.81 with the PCB (A$100.33), so about $95 in all with shipping and GST. Setup, stencil and loading fees stay the same; the parts drop to $18.05 and the joints to $6.41. Each extra assembled board therefore costs about $12 in the same order, while ordering more later pays those fixed fees (about $31) again.
- Leaving the through-hole parts off saves about $20, but then they have to be soldered by hand.
- Not included: the DevKits (about $15-20 each), and the shunts, ribbon and mic (about $20-30 together).
- PCBWay quotes assembly by hand after the files are uploaded. It advertises prototype assembly from $29 (labour, up to 20 boards), with the parts, the PCB and shipping on top, so expect a total in the same range as JLC or somewhat higher.

## Bring-up plan (after the board is built)

1. **Board alone on USB** (no ribbon). Plug the DevKit in with its USB ports to the right, as printed, JP1 on USB, and a USB cable in either of the DevKit's ports. The 5V and 3V3 LEDs light. Flash through the DevKit's USB, then check that the expander answers at 0x20, a DAC test tone (a meter on AC volts, or a scope, at J3's DAC R and DAC L pins), the mic and the ADC.
2. **Ribbon check, amp mains on, JP1 off, JP2 off, USB power.** The white RIBBON OK LED lights if the ribbon is the right way round, the red one if it is reversed. A reversed ribbon shorts nothing on this board: unplug and turn the cable.
3. **Mains off, then JP2 on and JP1 on AMP, speakers off, mains on.** The firmware starts in the safe state. Log every input, then work through the known sequence: rail on while muted, then play and unmute, with test tones at -20 dBFS or quieter. A USB cable in the DevKit is fine now (for logs): D6 keeps it off the amp's 5 V.
4. **Speaker sense and mic:** compare the speaker-present readings with and without J8 clipped on, then calibrate the gain with a known tone.

Turn the mains off between sessions. With the amp off, don't enable the drivers while the board runs from USB: they would push 5 V into an unpowered amp. With JP1 on AMP and the amp off, a USB cable powers only the DevKit; the rest of the board stays dark.

## Still open

- Check J2 (PicoBlade, C564042) against the original front-panel cable. The red wire is pin 10. J10 has the same pins on 2.54 mm as a fallback.
- Check a clone DevKit before buying one: its pin rows must be 22.86 mm (0.9 in) apart with Espressif's pin order, like the original.
- Chris still picks the music app (squeezelite vs ESPHome / Music Assistant); the board works for both.

## Rebuilding

```
cd generator && ./build.sh
```

This needs Python 3 and KiCad 7 (`kicad-cli` and its `pcbnew` Python module). The build stops if KiCad's netlist differs from the drawing record (`kicad/intent.json`) or breaks a rule in `design.py`. It writes the placed board and its Specctra DSN; `build.sh` lists the routing and order-file steps that follow (Freerouting, `ses_import.py`, `fab.py`, `render.py`). The routed result is committed as `kicad/debugboard-routed.ses`, so the board can be rebuilt without running the router again.
