# Carrier board, rev A (draft for review)

A simple replacement for the old CPU board, built from two ready-made modules:

- **U1:** an ESP32-S3-DevKitC-1U (Wi-Fi, USB-C, its own 3.3V regulator);
- **U2:** a PCM5102A I2S DAC breakout;

plus two 74LVC244 buffers, four 2N7002 MOSFETs and some resistors. It replaces the explorer board (rev 1, on hold).

- [`block-diagram.png`](block-diagram.png): start here.
- [`carrier-revA-schematic.pdf`](carrier-revA-schematic.pdf): block diagram plus 5 schematic sheets (A3).
- [`bom.csv`](bom.csv): parts list.
- `schematic/*.svg`: the same sheets as SVG.
- `generator/`: `design.py` holds the pin and GPIO tables, and `sheets.py` draws the sheets. Run `python3 sheets.py ../schematic`.

The schematic is drawn for people to read. It is not a KiCad project yet. Once the design is agreed, it gets entered into KiCad for layout.

## What each header pin does

| J1 pin | Treated as | Carrier circuit |
|---|---|---|
| 7, 8 | +5V from the amp board | F1 → D1 → +5V → U1 5V pin, U2 VIN |
| 9, 10, 15, 16, 20, 23, 24, 25 | Ground | GND pour |
| 12, 14 | Audio A / B (confirmed) | U2 L/R → 1k → pin. The middle board's film caps do the DC blocking |
| 4, 5 | CPU outputs, open-drain (confirmed) | 2N7002 open-drain, off at boot |
| 29, 31 | PSU control (36V enable, PSU reset; order unknown) | 2N7002 open-drain, off at boot |
| 1, 6 | Status inputs (confirmed) | 1k + 100k → 74LVC244 → GPIO |
| 3, 30, 32 | PSU status (open-collector) | Same, plus a 10k pull-up to 3.3V |
| 2, 11, 13, 17, 18, 21, 22 | Unknown | Same as the inputs: read-only, safe whatever they are |
| 19 | +14VA (old op-amps) | Not connected |
| 26, 27, 28 | Amp board's 3.3V rail | Not connected (U1 makes its own 3.3V) |

## GPIO map

| GPIO | Net | | GPIO | Net |
|---|---|---|---|---|
| 4 | CTL_P4 (Q1) | | 8, 9, 10, 11 | STAT_P1, P2, P3, P6 |
| 5 | CTL_P5 (Q2) | | 12, 13, 14, 18 | STAT_P11, P13, P17, P18 |
| 6 | CTL_P29 (Q3) | | 21, 1, 2, 3 | STAT_P21, P22, P30, P32 |
| 7 | CTL_P31 (Q4) | | 35–42, 47, 48 | Front panel FP1–FP10 |
| 15, 16, 17 | I2S BCK, LRCK, DIN | | 46 | Spare |

Left free: GPIO0 and 45 (straps), 19 and 20 (native USB), 43 and 44 (UART console).

## Design choices

- **Same electrical interface as the old board.** Pins 4 and 5 were driven by a 74LVC06 (open-drain), and pins 1 and 6 were read through a 74LVC06 used as a 5V-tolerant buffer. The carrier does the same thing with 2N7002s and 74LVC244s, so the amp sees what it was built for. No 5V signal can reach an ESP32 pin.
- **Everything starts off.** The gate pull-downs keep all four control FETs off while the ESP32 boots or resets. The control GPIOs avoid strapping and JTAG pins, which have internal pulls at reset.
- **Unknown pins are read, never driven.** The seven unmapped pins go to buffer inputs only. The firmware can watch them during the first powered test to find out what they do.
- **Front panel is mapped in software.** Its 10 wires each go to a GPIO through 330R. A "panel learn" routine finds the buttons, LED and ground.
- **Audio is about 6 dB hotter than the original.** The PCM5102A gives 2.1 Vrms full scale, while the old AK4626A gave about 3.0 Vpp. Firmware caps the volume at −6 dB. R3 and R4 are spare pads for a fixed pad if that's not enough.

## Firmware rules (from the datasheets)

- Power-up: keep the amp muted, turn the 36V on, wait until the undervoltage flags clear plus ≥200 ms, then unmute.
- Power-down: mute, wait ~100 ms, then turn the 36V off.
- If the TC2001 latches an over-current fault, toggle mute to clear it. Give up after a few tries and report the fault instead of looping.

## First powered test (plan)

Disconnect the speakers first. Then:

1. With all outputs off, log every status pin.
2. Pull each control pin low in turn, one at a time, for a few seconds, and log what changes.

This finds which of 4 and 5 mutes the amp and which powers it, which of 29 and 31 turns on the 36V, and what the unknown status lines report.

## Open questions before layout

1. **Height.** The old board sits component-side down. J1 has to stay on the bottom side, so the modules go on top. How much room is there above the old CPU board, up to the lid? The DevKit on female headers stands about 20 mm tall.
2. **Antenna.** If the case is metal, the u.FL antenna on the -1U DevKit needs a path out, for example through the old Wi-Fi antenna's route.
3. **Front-panel LED drive.** The old board has four PNP drivers next to J15007. If the LED needs 5V or more than ~10 mA, the 330R-to-GPIO lines won't light it properly. Rev B would add drivers.

Mechanical: same outline, mounting holes and tab cutout as rev 1, on a 2-layer board.
