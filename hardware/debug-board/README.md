# Debug board, rev B2

> 🚧 **Laid out, routed and reviewed. Not ordered.** 2 layers, 100 × 100 mm, every part on the top side, KiCad's DRC clean. The ESP32 is a plug-in ESP32-S3-DevKitC-1, so a fried one is swapped, not repaired. Rev B2 is rev B with everything fixed that a pre-order review found on 23 Dec 2026 ([what changed](#what-changed-from-rev-b)); rev B was never made. Nothing gets ordered until Chris approves the order. This board replaces carrier rev A ([`../carrier/`](../carrier/)) as the next board to build.

The first board to plug into the amp. Its job is to finish mapping the 32-pin header in software and to let the firmware learn the amp safely. It is meant to be easy to change, not final:

- **It sits outside the case on standoffs** and reaches the middle board through a [32-way cable](#the-amp-cable).
- **Every amp signal line goes through a jumper patch panel.** 18 jumpers give the known pin map. Pull one and a jumper lead moves that line to any other driver or input.
- **General drivers and inputs, not one circuit per pin:** 4 pull-low drivers, 4 drive-high (5 V) drivers and 12 protected input channels.
- **The ESP32 plugs in.** An Espressif ESP32-S3-DevKitC-1 sits in two 1x22 sockets. It brings its own USB ports, BOOT and RESET buttons and 3.3 V regulator. If an experiment kills it, a new one goes in.
- **It can hear the amp.** A speaker-sense ADC clips onto the speaker terminals, and a header takes an I2S microphone module.
- **LEDs and test points everywhere:** rails, a cable check, every driver command, every amp line on a test pin, plus an expansion header.

| File | What |
|---|---|
| [`debugboard-revB2-block-diagram.png`](debugboard-revB2-block-diagram.png) ([SVG](debugboard-revB2-block-diagram.svg)) | **Start here** |
| [`debugboard-revB2-schematic.pdf`](debugboard-revB2-schematic.pdf) | The KiCad schematic: a cover page and 6 sheets, each with notes |
| [`debugboard-revB2-cable.png`](debugboard-revB2-cable.png) ([SVG](debugboard-revB2-cable.svg)) | The amp cable: which hole gets a wire, and how to test it |
| [`debugboard-revB2-bom.csv`](debugboard-revB2-bom.csv) | Full parts list with maker part numbers, including the through-hole connectors and DNP pads |
| [`debugboard-revB2-top.png`](debugboard-revB2-top.png), [`debugboard-revB2-bottom.png`](debugboard-revB2-bottom.png) | Renders of the routed board |
| [`fab/`](fab/) | **Order files** and [how to upload them](fab/HOW-TO-UPLOAD.txt): gerbers + drill (zip), JLCPCB BOM and CPL, an assembler-neutral BOM (CSV and Excel) and centroid for PCBWay or anyone else, DRC report |
| [`debugboard-revB2-jlc-check.png`](debugboard-revB2-jlc-check.png) | How JLC's placement preview has to look |
| [`TEST-FIRMWARE.md`](TEST-FIRMWARE.md) | What the test firmware for the first power-up has to do (not written yet) |
| [`kicad/`](kicad/) | KiCad 7 project: schematic and routed board. Open `kicad/debugboard.kicad_pro` |
| [`generator/`](generator/) | The Python that writes everything. `design.py` holds the pin and GPIO tables, `build_kicad.py` draws the sheets, `netcheck.py` compares KiCad's own netlist with both, `build_pcb.py` places the board, `ses_import.py` brings in the routing, `fab.py` writes the order files, `render.py`, `cable_diagram.py` and `jlc_check.py` the pictures, `build.sh` runs it all |

![Block diagram](debugboard-revB2-block-diagram.png)

## What changed from rev B

Eight reviewers with one subject each (power, amp interface, audio, connectors, footprints, layout, order files, first power-up) went through rev B, and every finding was checked against datasheets, photos of the old boards and JLC's own preview before it was accepted. Six fresh reviewers then went through the corrected board. They found no fault in its copper; the last three rows come from them.

| Found in rev B | What it would have meant | Rev B2 |
|---|---|---|
| J2, the front-panel socket, was wired in mirror image: Molex counts the pads from the other end than the old board's print does | No button and no LED would have worked | Wire n of the old cable lands on pad 11 − n |
| J8, the screw terminal, lay turned by 180° in JLC's placement file | The speaker leads would have had to come in across the board | 90° instead of 270° |
| J2 lay 0.95 mm off in the placement file | Its legs half off their pads | Placed at the middle of its pads |
| The ribbon sockets named here were 36 mm long; the amp's header takes 33 mm | The cable wouldn't have gone into the amp | A cable of ready-crimped Molex leads that fits both ends |
| J1 was a box header, about 4.4 mm wide inside; the plug that fits the amp is 4.8 mm wide | The cable wouldn't have gone into the board | A plain 2.0 mm pin header, with the plug's outline and key printed around it |
| J1-30 ("36 V rail is on") only ever pulls low, and the board had a pull-down there | It would have read "off" for ever | 10k pull-up fitted, 1M pull-down |
| The 3.3 V regulators sat behind JP1 | With USB in and the amp off, the ESP32 would have fed the unpowered chips through their signal pins | Both regulators run from the DevKit's 5V pin |
| The DAC was 6 dB hotter than the old board's | One firmware slip away from very loud | A 1k/1.5k divider: 1.06 Vrms full scale, as before |
| IN8's 10k pull-up held an ESP32 ADC pin at 1.6 V during start-up; Espressif wants those pins below 1.4 V or above 2.0 V then | Now and then the ESP32 might not have started | 100k: 0.27 V |
| The amp's 14 V, 3.3 V and three more ground pins reached test pads and ground | A cable wired one hole off could have shorted the amp's supplies | Those 7 pins go nowhere and stay out of the cable |
| J7 had 3.3 V and 5 V side by side | One stray jumper would have killed the DAC and the ADC | They sit diagonally, each next to a ground |
| 100 nF at the DAC's and ADC's digital supply pins, far from the regulator's capacitors | A weak supply when the DAC starts | 2.2 µF |
| Copper under the end of the DevKit's antenna; its outline printed 3-4 mm off | Weaker Wi-Fi, and a DevKit that looks as if it doesn't fit | No copper there up to the board edge, true outline |
| 0.8 mm letters | Below JLC's 1.0 mm minimum | 1.0 mm |
| Open ADC inputs drift to about 1.65 V, inside that same start-up band | As above | 1M pull-ups on the other nine: about 3 V when open |
| The red front-panel LED's control line had a 100k pull-down, weaker than the ESP32's own pull-up on that pin | A red light at every start | 10k |
| J8's holes were 1.3 mm, and its maker's pin size couldn't be confirmed | The screw terminal might not have gone in | 1.4 mm holes in the same pads |

## The sheets

| Sheet | Contents |
|---|---|
| 1. Amp connector | J1 2x16 2.0 mm pin header (cable to the middle board), J3 patch panel (2x18, 18 jumpers), J4 test row (all 18 lines), J5 spare drivers, JP2 amp-ground link, cable-check LEDs |
| 2. Power | JP1 picks the 5 V source (the amp or the DevKit's USB) → F1 PTC → +5V. D6 feeds the DevKit's 5V pin, which feeds U3 AP2112K-3.3 → +3V3 for this board's parts. A LED on each rail, test pads |
| 3. ESP32 | U1: two 1x22 sockets for an ESP32-S3-DevKitC-1, 33R series resistors on the I2S lines, the expander's reset from the DevKit's EN, J7 expansion header, J11 logic-analyser header (not fitted) |
| 4. Audio | U5 PCM5102A DAC (TI's reference circuit) with its own LDO U9, U6 PCM1808 ADC for speaker sense through J8, J9 I2S mic header |
| 5. Drivers | U7 TCA6416A I/O expander, Q1-Q4 pull-low drivers (2N7002), U8 74AHCT244 on 5 V for the drive-high drivers and the front-panel LEDs |
| 6. Inputs and front panel | IN1-IN12 input channels (20k + BAT54S clamp + 1 nF, and their pull-ups), J2 front-panel socket (PicoBlade, the original cable) and J10 (the same wires on 2.54 mm), button pull-ups |

## Patch panel defaults

Each J3 row joins one J1 line (lower pin) to a function (upper pin); the silkscreen names both. Power and ground are wired directly: 7 = +5V from the amp, 23/24 = ground, 15/16 = the amp's ground group (joined to ours by JP2), 8 and 25 = the cable-check LEDs only. 9, 10, 19, 20, 26, 27 and 28 (the amp's other ground pins, its 14 V and its 3.3 V) go nowhere on this board and are left out of the cable. Evidence for each line is in [`docs/pin-map.md`](../../docs/pin-map.md).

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
| 21 | ~8.9k to ground, maybe a thermistor | IN8 (100k pull-up) |
| 22 | Unknown | IN9 |
| 29 | Drive high = 36 V rail on | DH1 |
| 30 | High when the 36 V rail is on | IN12 (expander, 10k pull-up) |
| 31 | Unknown PSU control; driving it high changed nothing | DH2 |
| 32 | 2.26 V with the rail on, floats in standby | IN10 |

Spare on J5: PL3, PL4, DH3, DH4. IN1-IN7, IN9 and IN10 have a 1M pull-up, so an open input or a floating line reads about 3 V.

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

### Notes for the firmware

The full list, with every register and command, is in [`TEST-FIRMWARE.md`](TEST-FIRMWARE.md). The ones that matter most:

- **Don't flash the breadboard sketch on this board.** Its pins are different; it would drive GPIO15 against the ADC's output.
- **Expander first, clocks later.** Wait until U7 answers at 0x20, then write 0x02 = 0x00, 0x03 = 0x01, 0x06 = 0x00, 0x07 = 0x3E, in that order. Its outputs wake up as ones, so setting the directions first would switch PL1-PL4 on for a moment. A software reset of the ESP32 doesn't reset U7. (0x07 = 0xFE if something on J7 drives P16 or P17.)
- **Amp order,** as measured on the breadboard rig: DH1 high with the amp still muted, wait for J1-30 and about 3 s, then GPIO46 high, then PL1 on. To stop: PL1 off, GPIO46 low, then DH1 low. Never DH1 without JP2: nobody has tried the 36 V rail without the ground link.
- **J1-30 (IN12) also reads high with the cable out,** because of its pull-up. Trust it only after it has been seen low. **J1-2 (IN1) low** means that the amp's 5 V is gone: put U7 back to the safe state.
- **Read each ADC input three times:** without a pull, with the ESP32's pull-down (~45k) and with its pull-up. Still above 1.9 V with the pull-down on is driven high, still below 1.6 V with the pull-up on is driven low, and anything that follows the pull is weak or floating. The ADC tops out at about 3.1 V. IN11 and IN12 are only 0 or 1.
- **I2S0** runs the DAC and the speaker-sense ADC in full duplex: 48 kHz, 32-bit slots, MCLK = 256 fs. **I2S1** takes the mic (left slot). In ESPHome that needs `full_duplex: true` on `i2s_audio` (2026.11 or newer), and the expander is a `tca9555` at 0x20.
- **Stop the amp before you press RESET or flash, and flash through the DevKit's UART port.** RESET and that port's auto-reset also reset U7, so every driver lets go. Flashing through the other USB port doesn't, and the drivers would stay on.

## The amp cable

![Amp cable](debugboard-revB2-cable.png)

25 leads in a 32-way plug at each end, the same hole number in both plugs. Nothing to crimp or solder. The picture shows both sides of the plug: the wire side for filling it, the front for testing it.

| Buy | Pieces | From |
|---|---|---|
| Molex 79758-1096 (order code 0797581096): 300 mm lead with a crimped contact on both ends | 35 (25 needed) | [DigiKey](https://www.digikey.com.au/en/products/detail/molex/0797581096/10483008) |
| Molex 51110-3251 (order code 0511103251): 32-way housing with centre key | 3 (2 needed) | [DigiKey](https://www.digikey.com.au/en/products/detail/molex/0511103251/3262516) |

About A$74 with GST at DigiKey Australia on 23 Dec 2026, delivery included. element14 has both (3289587 and 3051180), but sells them only in tens.

- **Measure before you buy:** the amp's header, inside, between its two long walls, right at the rim and away from the slot. It has to be **4.9 mm or more** there; the photos say about 5.1 mm. A little further down it narrows to about 4.5-4.8 mm. That is normal.
- **The sure test:** before you fill a plug, push it empty into the amp's header (mains plug out). It has to go all the way in. The two small bumps beside the key have nothing to click into there, so the plug holds by friction. If it is too tight, shave those two bumps off with a knife, never the key.
- **At the amp** the header has walls and a slot, so the plug fits only one way. **At J1** there are no walls: put the plug inside the printed box with its key over the printed tab, look from both ends that no pin is left outside, test the cable ([step 2](#first-power-up)), then fix the plug with hot glue. From then on unplug it only at the amp.
- **If plug B ever comes off J1 again:** mains plug out, JP1 on USB, JP2 off. Put it back, mains on, and look for the white OK LED and the red AMP LED. Only then, with the mains plug out again, JP2 goes back on.
- **Why the 7 empty holes matter:** with them empty, JP2 off and JP1 on USB, no wrong position of the plug on J1 joins two of the amp's supplies. With all 32 wires fitted, several do.
- **What doesn't fit:** ordinary 2.0 mm IDC ribbon sockets (Samtec TCSD, "FC-2.0-32P") are 36 mm long, and the amp's header takes 33 mm. The Molex ribbon socket for this header (87568-3294) is no longer sold.
- **Without the cable,** single 2.0 mm to 2.54 mm female leads (Adafruit 1919, as on the breadboard rig) reach the same points for a bench test: amp pins 1-6, 11-14, 17, 18, 21, 22 and 29-32 to the J4 pin with the same number, 23 and 24 to J4's two G pins, 7 to JP1's AMP pin (its jumper stays on the middle and USB pins), 15 to JP2's right pin (no jumper on JP2). Nothing else. The white OK LED stays dark then.

**The front-panel cable** is short: only about 5 cm of it is free. Leave it unplugged for the first power-ups. Later either put the board right at the rim of the case, or extend it with a 10-way PicoBlade extension (for example Molex 218113-1001, 150 mm). Check first that the red wire still comes out at J2's RED WIRE end: some extensions cross over. J10 carries the same wires on ordinary pins, but leads on it are in the way of the DevKit's USB plugs: use J2, or pull J10's leads off before you plug in USB. J10's NC pin is the red wire; it only goes to the round pad FP10.

## Design choices

- **Off at power-up and reset.** Gate pull-downs hold Q1-Q4 off. U8's drive-high half stays high-Z until firmware pulls its enable low, so J1-29 is held low by the amp's own ~110k and the 36 V rail stays off. U8's inputs have pull-downs (100k, and 10k on the red LED's, because the ESP32 starts with its own pull-up on that pin). The DAC's soft mute is pulled on. U7 sits in reset while the DevKit's EN is low, and also while no DevKit is plugged in (1M pull-down on its reset). A software reset doesn't reset U7, so firmware sets it to the safe state first thing.
- **Pull-low drivers** copy the old board's 74LVC06 open-drain outputs: 2N7002 with 220R in the drain. Pulling J1-4 against its 5.83k pull-up gives under 0.2 V. The 220R limits the current if a driver is patched onto a line that is driven high.
- **Drive-high drivers** are a 74AHCT244 on 5 V with 1k in series. On the breadboard rig, 5 V through 1k on pin 29 turned the rail on. The chip's TTL inputs take 3.3 V logic. DH1-DH4 share one enable: once it is on, each of them drives high or low, none floats.
- **Input channels** do what the breadboard rig did, a series resistor into an ADC pin, with protection added: 20k, BAT54S clamp to 0/3.3 V, 1 nF. Firmware switches the ESP32's own pull-up or pull-down (~45k) and reads weak and strong levels, as on the rig. Each channel has a pull-up on the amp side of its 20k, except IN11: 100k on IN8 (a small bias for the thermistor), 10k on IN12 (J1-30 is an open-collector output) and 1M on the other nine. The 1M keeps an open or floating line out of the 1.4-2.0 V band in which Espressif doesn't want an ADC pin while the ESP32 starts, and moves J1-11 and 13 out of it too: 1.2 V in standby, 2.3 V with the rail on. The 1 nF keeps Wi-Fi picked up by the cable out of the clamp and the ADC. IN11/IN12 go to expander inputs, which have no pulls of their own, so they get pull-downs (100k and 1M).
- **Power.** JP1 picks where +5V comes from: the amp (J1-7) or the DevKit's USB port. It is one jumper, so only one source at a time: USB can never back-feed the amp's 5 V rail, and the amp can never back-feed a PC. F1 (1.1 A PTC) follows the jumper. With JP1 on AMP, the DevKit runs from +5V through D6, a Schottky into its 5V pin, so a USB cable left in the DevKit can't push current into the amp. The DevKit's own regulator powers the ESP32. U3 makes +3V3 for this board's parts (both audio chips' digital sides, expander, mic, clamps, pull-ups), and U9, a second AP2112K, makes +3V3A for the DAC's analog supply alone. Both run from the DevKit's 5V pin, so these parts are powered whenever the ESP32 is, also on USB with the amp off. The DevKit's 3V3 pins stay open so the regulators never fight. No switching regulator on the board. Each carries well under 100 mA of its 600 mA.
- **Cable polarity.** +5V is taken from J1-7 only and ground from J1-23/24 only. A plug turned end for end maps pin n to pin 33 − n, so with this choice no two amp rails meet through the board. J1-8 (5 V) and J1-25 (ground) only feed a white/red LED pair through 1k: white = right way round, red = reversed. The amp's 14 V and 3.3 V pins reach nothing here.
- **Amp ground.** The middle board ties 9, 10, 15, 16 and 20 together; 15 and 16 carry that ground to JP2, right next to J1, as the old board did (0.1 Ω). Pulling JP2 kills the sound, so it isn't a hum test, and pulling it while the amp plays gives a loud thump: mains off first.
- **Speaker sense.** The amp's outputs are bridged (BTL): both terminals of a channel sit at about 18 V with the rail on and swing 0-36 V. A 100 nF 100 V capacitor comes first, so no DC flows from the terminals. Then 100k into a node held at 1.65 V by 15k/15k: 36 Vpp becomes about 2.3 Vpp, under the PCM1808's 3 Vpp full scale. 1 nF, a BAT54S clamp and 1 µF follow. J8 has no ground pin on purpose: grounding a speaker terminal would short an output.
- **One I2S port, full duplex.** U5 and U6 share BCK, LRCK and MCLK; U6 runs as a slave. Firmware must use 32-bit slots (64 BCK per frame) because the PCM1808 doesn't accept 32 BCK per frame. The I2S lines have 33R at the source, and the DAC sits under the DevKit, a few mm from those pins.
- **Audio level: the same as the old DAC.** 470R + 2.2 nF (TI's filter), then 1k and 1.5k to ground take the PCM5102A's 2.1 Vrms down to 1.06 Vrms (3.0 Vpp), the old AK4626A's full scale, so firmware needs no volume cap. The 1k also limits the current if a wrong cable or jumper puts a rail on the line.
- **ESP32: a plug-in DevKit** (Chris, 15 Dec 2026), so a fried ESP32 costs a swap, not a board. USB and mains out before you swap it. Use a genuine **ESP32-S3-DevKitC-1-N16R8** (16 MB flash, 8 MB octal PSRAM, the current version) or an N8R8; squeezelite-esp32 and the ESPHome / Music Assistant builds want the PSRAM. A -1U version has a u.FL socket for an antenna outside the case. **Don't use an N32R16V or any other "V" version:** its GPIO47/48 run at 1.8 V, and this board puts 3.3 V pull-ups on them. **Many copies don't fit:** their pin rows are 25.4 mm apart instead of 22.86 mm. The genuine board has two Micro-USB sockets side by side past the end of its pin rows.
- **J11,** a logic-analyser header on the I2S and I2C lines, is on the board but not fitted.

## Board

- **2 layers, 100 × 100 mm, 1.6 mm, four M3 holes at the corners.** Every part on the top side. Ground pours on both layers with stitching vias.
- **Signal flow from bottom to top.** J1 sits on the bottom edge. The J1 lines fan out to the J4 test row and the J3 patch panel, which line up column for column, and the panel's upper row feeds the row of 12 input channels and the drivers. The silkscreen names every J3 column twice: the J1 pin under it and the default function above it.
- **Blocks:** the DevKit plugs in across the top left, its antenna end over a copper-free area that runs to the left board edge and its USB ports facing right. The DAC, the regulators and the I2S resistors sit under it; it stands 11 mm clear of them on its headers. Power (JP1, F1) and the rail LEDs (AMP, 5V, 3V3) are by its left end, the mic header on the left edge, the speaker-sense ADC next to J8 below them. The expander and the 5 V buffer sit right of the DevKit, with the front panel J2/J10 on the right edge; the drivers and their LEDs (a labelled row) fill the middle right.
- **Rules:** 0.25 mm signal tracks, 0.4 mm power, 0.6 mm for the 5 V feed, 1.2 mm for the amp ground, 0.2 mm clearance, 0.5 mm around the speaker-sense inputs (up to 36 V), 0.6/0.3 mm vias (0.8/0.4 mm on the power nets). Well inside JLCPCB's and PCBWay's standard 2-layer process.
- **Routing:** Freerouting 1.9 with a few hand pre-routes did rev B, and a small grid router (`generator/maze.py`) joined the few links it left open. For rev B2 only the tracks of the changed nets were redone. KiCad's DRC: 0 errors, 0 warnings, 0 unconnected items ([`fab/debugboard-revB2-drc-report.txt`](fab/debugboard-revB2-drc-report.txt)). A netlist rebuilt from the copper in the order files alone matches the schematic: no shorts, no breaks.
- **Silkscreen:** letters are 1.0 mm tall with a 0.15 mm stroke. A few part references without a free spot next to their part are on the assembly (fab) layer only. The DevKit's outline, its pin 1 and "USB PORTS TO THE RIGHT" are printed, so it can't go in the wrong way round unnoticed.
- Three footprints are in the project library (`kicad/debugboard.pretty`): the DevKit sockets, J1 (KiCad's 2.0 mm 2x16 header with the cable plug's outline, 32.2 × 4.8 mm, printed around it) and J8 (KiCad's 5.08 mm terminal with 1.4 mm holes).

## Ordering (Chris approves first)

Two ways to get it made. Both use the same gerber zip, `fab/debugboard-revB2-gerbers.zip` (RS-274X + Excellon drill).

**JLCPCB, Economic PCBA, top side.** Step by step in [`fab/HOW-TO-UPLOAD.txt`](fab/HOW-TO-UPLOAD.txt); this is how the placement preview has to look before anyone pays:

![How JLC's preview has to look](debugboard-revB2-jlc-check.png)

JLC fits every part, the through-hole sockets, headers and the screw terminal included (45 BOM lines, 195 parts, 169 through-hole joints a board), so nothing needs soldering. U1 is listed as U1A and U1B, the DevKit's two 1x22 sockets. The board fits every Economic limit (one side, 2 layers, 1.6 mm, 2 to 50 boards, through-hole allowed), and JLC lists every part here as Economic-capable. Parts sit at the middle of their pads in the placement file, with JLC's rotations. Economic assembles all 5 boards or just 2 of them; the rest come bare.

**PCBWay or any other assembler:** upload the gerber zip, `debugboard-revB2-assembly-bom.xlsx` (or the `.csv`) and `debugboard-revB2-centroid.csv`. The BOM uses PCBWay's template columns and gives every part's maker and maker part number (the LCSC number is in the last column). Through-hole parts are marked THT, with a note asking for them to be fitted. The centroid lists the same parts with KiCad's own rotations, in the gerbers' coordinates. PCBWay quotes assembly by hand after the files are uploaded.

**Don't mix the two sets.** JLC's BOM goes with JLC's CPL, the assembly BOM with the centroid. The PCBWay BOM uploaded to JLCPCB, for example, makes JLC report parts "missing from the CPL file". The DNP pads (R38, R43, R48, R53, R95 and J11) stay empty on purpose and are in neither set; the full BOM lists them.

**One part to watch: U5, the DAC.** LCSC, JLC's sister shop, had no C107671 left on 22 Dec 2026. If JLC has none either, C1520792 (the same chip, other packing), C2667024 (PCM5101A) and C131154 (PCM5100A) have the same pins and work the same; `HOW-TO-UPLOAD.txt` says how to pick one.

**Through-hole parts** (fitted by the assembler, one set per board; in stock at LCSC on 15 Dec 2026, J1 on 23 Dec):

| Ref | Part | LCSC |
|---|---|---|
| U1A, U1B | 2.54 mm 1x22 female socket header, 8.5 mm (the DevKit's sockets) | C7499337 (Megastar ZX-PM2.54-1-22PY) |
| J1 | 2.0 mm 2x16 pin header, 4 mm pins, vertical | C2906002 (HCTL PZ200-2-16-Z). Second choice C19191024 (HDGC HDGCPH20-PZ2-16). Not a box header: the cable's plug doesn't fit inside one |
| J3 | 2.54 mm 2x18 pin header | C168945 (Ckmtw B-2100S36P-B110) |
| J4 | 2.54 mm 1x20 pin header | C50981 |
| J5, J9 | 2.54 mm 1x6 pin header | C37208 |
| J7 | 2.54 mm 2x4 pin header | C124386 (Ckmtw B-2100S08P-B110) |
| J8 | 5.08 mm 2-pin screw terminal | C8465 (KANGNEX WJ500V-5.08-2P) |
| J10 | 2.54 mm 1x10 pin header | C57369 |
| JP1 | 2.54 mm 1x3 pin header | C49257 |
| JP2 | 2.54 mm 1x2 pin header | C53055672 (LXWCONN 254PZ-1x2P-V) |

**Also buy** (not part of the board order):

| What | How many | Watch out for |
|---|---|---|
| Espressif ESP32-S3-DevKitC-1-N16R8 (about US$15-20) | 1 per board, 2 for a spare | Genuine, pins already soldered on, not a "V" version |
| USB data cable for it | 1 | Micro-B on the current version |
| The [amp cable](#the-amp-cable) parts | 35 leads, 3 housings | Measure the amp's header first |
| 2.54 mm jumper shunts | 30 | 18 on J3, one each on JP1 and JP2, the rest are spares |
| Female-female 2.54 mm jumper leads | about 20 | Patching, spare drivers, mic |
| Two leads with insulated clips, a small flat screwdriver | 1 set | For J8, the speaker sense |
| INMP441 microphone module | 1 | Pins already soldered on |
| M3 standoffs, 10 mm or more, with screws | 4 | Nylon ones, screw and standoff, at the corner next to the antenna |
| Hot glue | a little | For the plug on J1 |

**Cost.** JLC's quotes of 15 Dec 2026 for rev B, Economic, in USD (shown in Australian dollars there, converted at JLC's own 1.548). Rev B2 has twelve more resistors, a cheaper J1 and the same 7 extra-fee parts, so expect about the same. JLC rounds each line, so a column can be a few cents off its total.

| Item | 5 assembled | 2 assembled, 3 bare |
|---|---|---|
| Setup and stencil | $9.79 | $9.79 |
| Part loading (7 extended SMD types at $3.09; basic and preferred parts load free) | $21.63 | $21.63 |
| Parts | $44.01 | $18.05 |
| SMD joints | $3.83 | $1.56 |
| Through-hole joints and the per-order soldering fee | $15.49 | $8.46 |
| Confirm parts placement, nitrogen reflow | $1.36 | $1.36 |
| Bare PCBs (5) | $4.00 | $4.00 |
| **Total before shipping and GST** | **$100.11** (A$154.97) | **$64.81** (A$100.33) |

Shipping to Australia (about $20-25 by courier) and 10% GST come on top: about $135 for 5, about $95 for 2. The 7 extended types are the PTC fuse, the AP2112K regulators, the DAC, the ADC, the I/O expander, the '244 driver and the PicoBlade socket; none has a basic or preferred drop-in. Standard assembly was quoted at $163.63 for the same 5 boards.

## First power-up

The open amp has live mains parts inside, and its big capacitors stay charged for a while after the plug is out.

- **Mains plugged in:** the debug board stands outside the case, and only the two meter probes touch it. No hand and no probe goes into the case.
- **Mains plug out** before you touch the cable, a jumper or anything in the case. Wait five minutes before you reach into the case.
- **Type `safe` before every "mains off".** The board keeps running on USB while the amp is off, and `safe` switches the tone, the play line and the 36 V rail off.
- The speakers stay unplugged until step 11. For step 6 run the laptop on its battery.
- Do the steps in order. At the first reading that doesn't fit: `safe`, mains plug out, and ask.

Words like `safe` are commands of the [test firmware](TEST-FIRMWARE.md). Volts are DC, with the black lead in COM and on a GND pad. Better still, clip it to one of J4's G pins, so that you hold only one probe. The other names are printed on the board.

### Without the amp

1. **Look for shorts.** Nothing plugged in, no jumpers. Meter on ohms, one probe on a round GND pad, the other on the round pads +5V, 3V3 and AMP5V, then on JP1's USB pin.
   - Good: after a few seconds 3V3 settles somewhere between 1 and 20 kΩ, the others go far higher or show OL.
   - Stop: one of them stays below 200 Ω, also with the probes swapped.
2. **Test the cable.** Plug B on J1, its key over the printed KEY tab. Look at the front of plug A with its key on top, as in the [cable picture](debugboard-revB2-cable.png), and hold a resistor's leg (about 0.5 mm) to the probe to reach into the holes.
   - Good on beep: 1-6, 11-14, 17, 18, 21, 22 and 29-32 to the J4 pin with the same number, 7 to the round pad AMP5V, 23 and 24 to a GND pad, 15 and 16 to JP2's left pin. No beep between a hole and its neighbours, except 15 with 16 and 23 with 24.
   - Good on diode: 8 and 25 don't beep, but with the red probe in 8 and the black one in 25 the white OK LED glows faintly. Swapped, the red REV LED does.
   - Then fix plug B with hot glue. The cable stays on J1 from now on.
3. **DevKit alone,** next to the board, on something that doesn't conduct. Flash the test firmware through the port marked UART.
   - Good: its RGB LED shows the firmware's colour, and its first line appears on the laptop.
4. **DevKit into the board.** Pull its USB plug out first. USB ports to the right, the board supported underneath while you press. **No pin may be left outside a socket: one pin off can kill the DAC and the ADC.** Check it on beep: the DevKit's 5V pin (lower row, second from the USB end) and JP1's USB pin. JP1's jumper goes on the middle and USB pins. The cable's free end lies clear of everything. Then USB in.
   - Good: of the board's own LEDs only 5V and 3V3 are on. Round pad +5V: 4.3-5.1 V. Round pad 3V3: 3.25-3.35 V.
   - Stop: the DevKit's 5V pin doesn't beep, a part gets hot, or one of the two LEDs stays dark. (Both dark but the DevKit alive: its 5V pin gives no power, so it isn't the genuine board.)
   - If the firmware doesn't start, press RESET once.
5. **Try everything, J3 still empty.**
   - Expander: it answers at 0x20.
   - Drivers: switch PL1-PL4 and DH2-DH4 on and off, and each one's LED follows. J5's DH3 pin: about 4.6 V on, 0 V off.
   - Inputs, with `in`: open, IN1-IN10 show about 3 V. With a lead from a G pin to J3's upper pin of that name they show 0 V. IN11 shows 0, and 1 with a lead from J7's 3V3. IN12 shows 1, and 0 with a lead from G. A lead from J5's PL3 to IN8 takes it from 3 V to 0 V when PL3 is on.
   - Sound: a 1 kHz tone at -20 dBFS gives about 0.11 V **AC** at J3's upper pins DAC R and DAC L.
   - Buttons: a lead from J10's GND to MUTE, VOL+ and VOL-, one after the other. Mic: wire it first, USB out (see below).

### Amp connected, still silent

6. **Cable into the amp.** Amp unplugged for five minutes, speakers unplugged, J3 empty, JP2 off, JP1 on USB, USB stays in. Put plug A on the amp's header. Before the mains goes in, on ohms: AMP5V to J4's pin 4 about 6 kΩ, to pin 5 about 11 kΩ, to pins 1 and 2 about 14 kΩ, and GND to pin 21 about 9 kΩ. Then the mains.
   - Good: two new LEDs, the white OK (bottom edge) and the red AMP (left edge). AMP5V: about 5 V. Between JP2's two pins: about 1.7 V.
   - **Mains out at once** if the red REV LED lights or the white one doesn't. REV: plug B's key must point to the board edge; only if it does are leads in the wrong holes, so back to step 2. No OK LED: a plug sits a row or some pins off, or leads 8 or 25 are missing.
7. **Ground link.** Mains out, jumper on JP2, mains in. Measure every J4 pin and write down 17, 18 and 22.
   - Good: 1, 2, 4 and 5 about 5 V. 6: 0.14 V. 11, 13, 21, 29, 30 and 31 about 0 V. 12 and 14 may start near 2 V and sink within a minute or two. 3 and 32 wander.
   - Stop: a pin above 5.5 V.
8. **Listen to the amp.** Mains out, jumpers on J3 for the inputs only: 1, 2, 3, 6, 11, 13, 17, 18, 21, 22, 30, 32. Mains in, then `in`.
   - Good: 1 and 2 high (on J4 now about 4.4 V instead of 5 V), 6 low, 30 low, 21 at 0.27 V, 11 and 13 weak at up to 1.2 V, 3 and 32 floating at about 3 V. 17, 18 and 22: write them down.
9. **Play line, rail still off.** Mains out, jumpers on 4, 5, 12 and 14, mains in. Tone at -40 to -20 dBFS, then `pl1 on`.
   - Good: J4's pin 4 drops to about 0.2 V, pin 6 goes high.

### Sound

10. **36 V rail.** Mains out, jumper on 29 (31 can wait), mains in, `play`. It switches the rail on while muted, waits for J1-30, then unmutes.
    - Good: J4's pin 29 about 4.5 V, pin 30 about 3.3 V. Each speaker terminal, from outside the case and against GND: about 18 V (6.6 V before). After `tone off` the two terminals of one channel sit within a few tenths of a volt of each other. Never bridge two terminals with a probe.
    - Stop: J1-30 stays low, or there is more than 1 V between a channel's two terminals (the amp chip's limit). That would push a steady current through the speaker.
11. **Speakers on.** Mains out, speakers on, mains in, `play`. It starts quietly, at -40 dBFS. Then `tone l` and `tone r`, one side at a time.
    - Good: a clean tone from the right speaker. A faint crackle was there on the breadboard rig too. At the end `mute`, and write down 17 and 18.
12. **Speaker sense.** Mains out. Screw both clip leads into J8 first, then clip L+ to the left speaker's + terminal and R+ to the right one's. The clips must not touch each other, the case or any ground. Mains in, `play`.
    - Good: `sense` shows the tone on both channels. After `mute`, 17 and 18 read as in step 11.

### Only if the board has to run without USB

13. **The amp's 5 V.** On USB, give `soak`. Mains out, USB out, speakers unplugged, JP1's jumper on the middle and AMP pins, mains in. Measure AMP5V at once, after one minute and after ten. Then the same with `soak play`.
    - Good: never more than 0.25 V below step 6, and no longer falling. The DevKit's LED stays green.
    - It sags, or the LED turns red (the ESP32 restarted): put JP1 back on USB and leave it there.

### Good to know

- **JP1 on USB is the normal position.** The amp's 5 V comes from one small regulator that nobody has loaded yet, and this board takes 0.25-0.4 A on average and up to 0.6 A at Wi-Fi peaks. On AMP both plugs of the cable have to be fixed so that they can't lift. With JP1 on AMP, the amp off and USB in, the 5V LED, the panel LEDs and the speaker sense are dead. That is normal.
- **With the amp off,** don't switch the drivers on: they would push 5 V through 1k into an unpowered amp.
- **To measure the board's current:** mains out and USB out, take JP1's jumper off, meter between its middle and AMP pins on the **10 A** socket. Afterwards put the red lead back into the V socket straight away: left in the 10 A socket, the next voltage reading is a dead short.
- **Your own modules** on J7 and J9 can take about 100 mA from 3V3, all together. JP1's names are the ones printed under it; the "3V3" above it belongs to the DevKit's socket, and that pin isn't connected.
- **Mic:** wire the INMP441 module by name: 3V3 to VDD, GND to GND, SCK, WS and SD to the same names, and J9's bottom GND to L/R.
- **The speaker sense's scale follows +5V:** about 0.5 dB more on USB than on the amp's 5 V.

## Still open

- **The amp header's inside width** (before buying the cable): 4.9 mm or more at the rim. The board's order doesn't depend on it.
- **The test firmware** isn't written yet. It is needed from step 3 on and can be ready before the board arrives.
- **Whether the amp's 5 V can carry this board** (step 13). It only matters if the board has to run without USB.
- Chris still picks the music app (squeezelite vs ESPHome / Music Assistant); the board works for both.

## Rebuilding

```
cd generator && ./build.sh
```

This needs Python 3 and KiCad 7 (`kicad-cli` and its `pcbnew` Python module). The build stops if KiCad's netlist differs from the drawing record (`kicad/intent.json`) or breaks a rule in `design.py`. It writes the placed board and its Specctra DSN; `build.sh` lists the routing and order-file steps that follow (`ses_import.py`, `fab.py`, `render.py`, `jlc_check.py`). The routed result is committed as `kicad/debugboard-routed.ses` and the positions of the program-placed parts as `kicad/placement.json`, so the board can be rebuilt without running a router again.
