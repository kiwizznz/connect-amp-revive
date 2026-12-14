# Debug board, rev B (draft for review)

> 🚧 **Schematic draft, out for review.** Not laid out, not routed, nothing ordered. Please review the schematic and the block diagram before layout starts. This board replaces carrier rev A ([`../carrier/`](../carrier/)) as the next board to build.

The first board to plug into the amp. Its job is to finish mapping the 32-pin header in software and to let the firmware learn the amp safely. It is meant to be easy to change, not final:

- **It sits outside the case on standoffs** and reaches the middle board through a 32-way ribbon. The outline, height and connector position don't matter yet.
- **Every amp signal line goes through a jumper patch panel.** 18 jumpers give the known pin map. Pull one and a jumper lead moves that line to any other driver or input.
- **General drivers and inputs, not one circuit per pin:** 4 pull-low drivers, 4 drive-high (5 V) drivers and 12 protected input channels.
- **It can hear the amp.** A speaker-sense ADC clips onto the speaker terminals, and a socket takes an I2S microphone on a cable.
- **LEDs and test points everywhere:** rails, every driver command, every amp line on a test pin, plus an expansion header.

| File | What |
|---|---|
| [`debugboard-revB-block-diagram.png`](debugboard-revB-block-diagram.png) ([SVG](debugboard-revB-block-diagram.svg)) | **Start here** |
| [`debugboard-revB-schematic.pdf`](debugboard-revB-schematic.pdf) | The KiCad schematic: a cover page and 6 sheets, each with notes |
| [`debugboard-revB-bom.csv`](debugboard-revB-bom.csv) | Parts list. Every SMD part has an LCSC number; connectors are picked at order time |
| [`kicad/`](kicad/) | KiCad 7 project, schematic only. Open `kicad/debugboard.kicad_pro` |
| [`generator/`](generator/) | The Python that writes the KiCad files. `design.py` holds the pin and GPIO tables, `build_kicad.py` draws the sheets, `netcheck.py` compares KiCad's own netlist with both, `build.sh` runs everything |

![Block diagram](debugboard-revB-block-diagram.png)

## The sheets

| Sheet | Contents |
|---|---|
| 1. Amp connector | J1 keyed 2x16 2.0 mm box header (ribbon to the middle board), J3 patch panel (2x18, 18 jumpers), J4 test row (all 18 lines), J5 spare drivers, JP2 amp-ground link, test pads for the amp's +14VA and 3.3 V |
| 2. Power | JP1 (5 V feed jumper) → F1 PTC → D2 TVS → U2 LM66100 ideal diode → +5V. U3 AP2112K-3.3 → +3V3. A LED on each rail |
| 3. ESP32 | U1 ESP32-S3-WROOM-1U-N8R8, USB-C to the native USB (with ESD), BOOT/RESET, 33R series resistors on the I2S lines, J7 expansion header |
| 4. Audio | U5 PCM5102A DAC (TI's reference circuit), U6 PCM1808 ADC for speaker sense through J8, J9 I2S mic socket |
| 5. Drivers | U7 PCAL6416A I/O expander, Q1-Q4 pull-low drivers (2N7002), U8 74AHCT244 on 5 V for the drive-high drivers and the front-panel LEDs |
| 6. Inputs and front panel | IN1-IN12 input channels (20k + BAT54S clamp), J2 front-panel socket (PicoBlade, the original cable) and J10 (the same pins on 2.54 mm), button pull-ups |

## Patch panel defaults

Each J3 row joins one J1 line (left pin) to a function (right pin). Power and ground are wired directly: 7/8 = +5V from the amp, 23-25 = ground, 9/10/15/16/20 = the amp's ground group (joined to ours by JP2), 19 and 26 = test pads only, 27/28 = open. Evidence for each line is in [`docs/pin-map.md`](../../docs/pin-map.md).

| J1 pin | What we know | Default jumper to |
|---|---|---|
| 1 | Fault flag: low only when the amp latched a fault | IN11 (expander) |
| 2 | Unknown | IN1 (GPIO1, ADC) |
| 3 | Follows play, floats otherwise | IN2 (GPIO2) |
| 4 | Pull low = play / unmute | PL1 |
| 5 | Pull low = mute (latches) | PL2 |
| 6 | Follows play | IN3 (GPIO3) |
| 11 | Unknown, high-Z pair with 13 | IN4 (GPIO4) |
| 12 | Audio right in | DAC_R |
| 13 | Unknown | IN5 (GPIO5) |
| 14 | Audio left in | DAC_L |
| 17 | Left speaker present (read while muted) | IN6 (GPIO6) |
| 18 | Right speaker present (read while muted) | IN7 (GPIO7) |
| 21 | ~8.9k to ground, maybe a thermistor | IN8 (GPIO8, 10k pull-up fitted) |
| 22 | Unknown | IN9 (GPIO9) |
| 29 | Drive high = 36 V rail on | DH1 |
| 30 | High when the 36 V rail is on | IN12 (expander) |
| 31 | Unknown PSU control; driving it high changed nothing | DH2 |
| 32 | 2.26 V with the rail on, floats in standby | IN10 (GPIO10) |

Spare on J5: PL3, PL4, DH3, DH4.

## ESP32 pins

| GPIO | Use | | GPIO | Use |
|---|---|---|---|---|
| 0 | BOOT button | | 21 | Expander interrupt |
| 1-10 | IN1-IN10 (ADC1 only; ADC2 stops while Wi-Fi is on) | | 35-37 | Open (octal PSRAM) |
| 11 | I2S MCLK (to U6) | | 38, 39 | I2C SDA, SCL |
| 12, 13 | I2S BCK, LRCK (U5 and U6) | | 40, 41, 42, 47 | Front-panel LEDs green, orange, white, red (via U8) |
| 14 | I2S data out (U5) | | 43, 44 | UART0 TX, RX (J7) |
| 15 | I2S data in (U6) | | 45 | Open (strap) |
| 16, 17, 18 | Mic SCK, WS, SD (I2S1) | | 46 | DAC soft mute (100k pull-down = muted; a strap that must be low for download mode) |
| 19, 20 | USB D-, D+ | | 48 | Spare (J7) |

U7 (PCAL6416A, I2C address 0x20): P0_0-P0_3 = PL1-PL4, P0_4-P0_7 = DH1-DH4, P1_0 = DH enable (active low, pulled up = off), P1_1-P1_3 = mute, volume up, volume down, P1_4/P1_5 = IN11/IN12, P1_6/P1_7 = spare (J7).

## Design choices

- **Off at power-up and reset.** Gate pull-downs hold Q1-Q4 off. U8's drive-high half stays high-Z until firmware pulls its enable low, so J1-29 is held low by the amp's own ~110k and the 36 V rail stays off. U8's inputs have 100k pull-downs. The DAC's soft mute is pulled on. U7 resets with the ESP32's EN line. A software reset doesn't reset U7, so firmware sets it to the safe state first thing.
- **Pull-low drivers** copy the old board's 74LVC06 open-drain outputs: 2N7002 with 220R in the drain. Pulling J1-4 against its 5.83k pull-up gives under 0.2 V. The 220R limits the current if a driver is patched onto a line that is driven high.
- **Drive-high drivers** are a 74AHCT244 on 5 V with 1k in series. On the breadboard rig, 5 V through 1k on pin 29 turned the rail on. 3.3 V was never tried, so the board drives a full 5 V. The chip's TTL inputs take 3.3 V logic.
- **Input channels** copy the breadboard rig: 20k series, BAT54S clamp to 0/3.3 V, then an ADC pin. Firmware switches the ESP32's own pull-up or pull-down (~45k) and reads weak and strong levels, as on the rig. Each channel has a 10k pull-up pad and a 1 nF filter pad, not fitted except the pull-up on IN8.
- **Speaker sense.** The amp's outputs are bridged (BTL): both terminals of a channel sit at about 18 V with the rail on and swing 0-36 V. 100k/8.2k divides that to 2.7 Vpp, under the PCM1808's 3 Vpp full scale. 1 nF gives a 21 kHz low-pass, a BAT54S clamps the node and 1 µF blocks the DC. J8 has no ground pin on purpose: grounding a speaker terminal would short an output.
- **One I2S port, full duplex.** U5 and U6 share BCK, LRCK and MCLK; U6 runs as a slave. Firmware must use 32-bit slots (64 BCK per frame) because the PCM1808 doesn't accept 32 BCK per frame.
- **Power.** The LM66100 ideal diode (CE tied to VOUT, TI's always-on reverse-blocking mode) gives the 5 V parts a full 5 V and stops USB power from back-feeding the amp's 5 V rail. USB comes in through an SS14, so the board runs on the bench with the amp off. JP1 also works as a current-measuring point. There's no switching regulator on the board.
- **Audio is about 6 dB hotter than the old DAC.** Firmware caps the volume at -6 dB, or fit R16/R18 for a fixed pad.
- **Module:** ESP32-S3-WROOM-1U-N8R8 (8 MB octal PSRAM, as squeezelite-esp32 and the ESPHome / Music Assistant builds want), with a u.FL socket so the antenna can sit outside the case.

## Questions for the review

1. **Power path:** the LM66100 in always-on reverse-blocking mode, ORed with USB through a Schottky. Is that sound?
2. **LDO dissipation:** AP2112K-3.3 from 5 V in SOT-23-5 is about 0.25 W at a typical Wi-Fi average. Is that OK, or should it be a SOT-89 / SOT-223 part?
3. **Speaker-sense front end:** is a divider straight off the BTL terminals (about 108k to our ground per terminal) safe for the amp? Would you put the coupling cap first? Could it upset the amp's speaker-detect on J1-17/18? (We'll check that at bring-up.)
4. **Clocks:** MCLK (12.288 MHz), BCK and LRCK go from the ESP32 to two chips through 33R. Is that fine, or does it need anything else?
5. **Grounding:** our ground joins the amp's ground group through JP2 (the old board joined them at 0.1 Ω). Return currents run through the ribbon's ground wires: 23-25 (logic) and 9/10/15/16/20 (amp group). Where should JP2 sit, and is there a hum or crackle risk?
6. **Patch panel:** the two audio lines run through 2.54 mm jumpers next to slow digital lines. Is that OK for a debug board?
7. **Ribbon reversal:** a reversed plug shorts the amp's 5 V to ground. Our end is a keyed box header. The middle-board end may not be keyed. Ideas?
8. **Anything missing** that you'd want on a debug board?

## Bring-up plan (after the board is built)

1. **Board alone on USB** (no ribbon, JP1 off): +5V reads about 4.6 V and +3V3 is up. Flash, then check that the expander answers at 0x20, a DAC test tone (on a scope), the mic and the ADC.
2. **Ribbon on, amp unplugged from the mains, JP1 off, USB only.** First, with a meter, check that J1-7/8 aren't shorted to ground. Then check the ribbon orientation in firmware: IN8 (J1-21) reads about 1.5 V through its 10k pull-up only if the ribbon is the right way round.
3. **Speakers off, mains on, JP1 fitted:** the firmware starts in the safe state. Log every input, then work through the known sequence: rail on while muted, then play and unmute, with test tones at -20 dBFS or quieter.
4. **Speaker sense and mic:** compare the speaker-present readings with and without J8 clipped on, then calibrate gain with a known tone.

Turn the mains off between sessions.

## Still to do before ordering

- Review (this step), then fix what comes back.
- Pick the connectors and their LCSC numbers: J1 (2x16 2.0 mm shrouded box header) and a matching 32-way 2.0 mm IDC cable, J8 screw terminal, pin headers and shunts. Check J2 (PicoBlade, C564042) against the original cable. The red wire is pin 10.
- Check that the middle board's header is 2.0 mm pitch and see whether a keyed IDC plug fits it.
- U7: PCAL6416APW stock is low (193 at the last check). TI's TCA6416APWR (C130203) uses the same pins but has no programmable pulls, which only matters for IN11/IN12.
- J9 follows no particular INMP441 breakout's pin order. Wire it by the module's pin labels.
- Layout: 2 layers, free outline, four M3 holes. Keep the audio corner (U5, U6, J8) away from the module antenna and USB. Generate the order files, then Chris approves the order.

## Rebuilding

```
cd generator && ./build.sh
```

This needs Python 3 and KiCad 7 (`kicad-cli`). The build stops if KiCad's netlist differs from the drawing record (`kicad/intent.json`) or breaks a rule in `design.py`.
