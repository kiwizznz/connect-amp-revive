# Carrier board, rev A

> 🚧 **Work in progress.** The board is routed and passes KiCad's design-rule check, and the JLCPCB order files are in [`fab/`](fab/). **It has not been ordered or built yet**, so treat it as untested. **[Open it in the browser with KiCanvas](https://kicanvas.org/?github=https%3A%2F%2Fgithub.com%2Fkiwizznz%2Fconnect-amp-revive%2Ftree%2Fmain%2Fhardware%2Fcarrier%2Fkicad)**.

A simple replacement for the old CPU board. Everything is soldered on the board, so JLCPCB can assemble the whole thing:

- **U1:** ESP32-S3-WROOM-1U-N8R2 module (Wi-Fi, u.FL antenna socket);
- **U2:** PCM5102A I2S DAC, wired as in TI's datasheet;
- **U5:** AP2112K-3.3 regulator (3.3 V from the amp's 5 V);
- **J3:** USB-C straight to the ESP32's own USB, for flashing and a serial console, plus BOOT and RESET buttons;

plus two 74LVC244 buffers, four 2N7002 MOSFETs and resistors. It replaces the explorer board (rev 1, on hold).

- [`block-diagram.png`](block-diagram.png): start here.
- [`kicad/`](kicad/): **the KiCad 7 project.** Open `kicad/carrier.kicad_pro`. A 6-sheet schematic and the routed 2-layer board.
- [`carrier-revA-kicad-schematic.pdf`](carrier-revA-kicad-schematic.pdf): the KiCad schematic as a PDF.
- [`fab/`](fab/): JLCPCB files: `carrier-revA-gerbers.zip`, `carrier-revA-bom.csv` (every part has an LCSC number) and `carrier-revA-cpl.csv` (placement).
- [`routed-top.png`](routed-top.png) and [`routed-bottom.png`](routed-bottom.png): the copper, top and bottom.
- `generator/`: `design.py` holds the pin and GPIO tables. `build.sh` regenerates the KiCad project, checks KiCad's netlist against those tables (`netcheck.py`), places the board and writes a Specctra DSN. The board was routed with Freerouting 1.9 (`kicad/carrier-routed.ses`), then `ses_import.py` adds the routes and ground stitching and `fab.py` writes the order files.

### Board facts

| | |
|---|---|
| Size, layers | 84.3 × 133.8 mm (rev 1 outline, holes and tab cutout), 2 layers, 1.6 mm |
| Tracks, vias | 0.25 mm signal, 0.4 mm power; 0.6/0.3 mm vias (JLC standard, no extra cost options) |
| Ground | Ground pour on both sides, ground routed as tracks too, stitching vias |
| DRC | 0 errors, 0 unconnected. Warnings: silkscreen overlaps only |
| Parts side | All on the top (F) side, which faces down in the unit like the old board's chips |

Before ordering, check the part rotations in JLCPCB's placement preview. The CPL uses the corrections that rev 1's preview needed.

## What each header pin does

| J1 pin | Treated as | Carrier circuit |
|---|---|---|
| 7, 8 | +5V from the amp board | F1 → D1 → +5V → U5 (3.3V regulator) |
| 9, 10, 15, 16, 20, 23, 24, 25 | Ground | GND pour |
| 12, 14 | Audio A / B (confirmed) | U2 L/R → 470R + 2.2nF → pin. The middle board's film caps do the DC blocking |
| 4, 5 | CPU outputs, open-drain (confirmed) | 2N7002 open-drain, off at boot |
| 29, 31 | PSU control (36V enable, PSU reset; order unknown) | 2N7002 open-drain, off at boot |
| 1, 6 | Status inputs (confirmed) | 1k + 100k → 74LVC244 → GPIO |
| 3, 30, 32 | PSU status (open-collector) | Same, plus a 10k pull-up to 3.3V |
| 2, 11, 13, 17, 18, 21, 22 | Unknown | Same as the inputs: read-only, safe whatever they are |
| 19 | +14VA (old op-amps) | Not connected |
| 26, 27, 28 | Amp board's 3.3V rail | Not connected (U5 makes our own 3.3V) |

## GPIO map

| GPIO | Net | | GPIO | Net |
|---|---|---|---|---|
| 4 | CTL_P4 (Q1) | | 8, 9, 10, 11 | STAT_P1, P2, P3, P6 |
| 5 | CTL_P5 (Q2) | | 12, 13, 14, 18 | STAT_P11, P13, P17, P18 |
| 6 | CTL_P29 (Q3) | | 21, 1, 2, 3 | STAT_P21, P22, P30, P32 |
| 7 | CTL_P31 (Q4) | | 35–42, 47, 48 | Front panel FP1–FP10 |
| 15, 16, 17 | I2S BCK, LRCK, DIN | | 46 | DAC soft-mute (XSMT), pulled low = muted |

Other pins: GPIO0 = BOOT button, 19/20 = USB-C, 43/44 = UART pads (J4, not fitted), 45 left open (strap).

## Design choices

- **Same electrical interface as the old board.** Pins 4 and 5 were driven by a 74LVC06 (open-drain), and pins 1 and 6 were read through a 74LVC06 used as a 5V-tolerant buffer. The carrier does the same thing with 2N7002s and 74LVC244s, so the amp sees what it was built for. No 5V signal can reach an ESP32 pin.
- **Everything starts off.** The gate pull-downs keep all four control FETs off while the ESP32 boots or resets. The control GPIOs avoid strapping and JTAG pins, which have internal pulls at reset.
- **Unknown pins are read, never driven.** The seven unmapped pins go to buffer inputs only. The firmware can watch them during the first powered test to find out what they do.
- **Front panel is mapped in software.** Its 10 wires each go to a GPIO through 330R. A "panel learn" routine finds the buttons, LED and ground.
- **Audio is about 6 dB hotter than the original.** The PCM5102A gives 2.1 Vrms full scale, while the old AK4626A gave about 3.0 Vpp. Firmware caps the volume at −6 dB. R3 and R4 (not fitted) make a fixed −6 dB pad if that's not enough.

## Firmware rules (from the datasheets)

- Power-up: keep the amp muted, turn the 36V on, wait until the undervoltage flags clear plus ≥200 ms, then unmute.
- Power-down: mute, wait ~100 ms, then turn the 36V off.
- If the TC2001 latches an over-current fault, toggle mute to clear it. Give up after a few tries and report the fault instead of looping.

## First powered test (plan)

Disconnect the speakers first. Then:

1. With all outputs off, log every status pin.
2. Pull each control pin low in turn, one at a time, for a few seconds, and log what changes.

This finds which of 4 and 5 mutes the amp and which powers it, which of 29 and 31 turns on the 36V, and what the unknown status lines report.

## Open questions

1. **Antenna.** The -1U module has a u.FL socket, so it needs a u.FL-to-SMA pigtail and an antenna outside the case (for example through the old Wi-Fi antenna's route).
2. **Front-panel LED drive.** The old board has four PNP drivers next to J15007. If the LED needs 5V or more than ~10 mA, the 330R-to-GPIO lines won't light it properly. Rev B would add drivers.
3. **USB-C access.** The port sits on the left edge. It's for the bench; once the board is in the unit, updates would go over Wi-Fi.

Mechanical: same outline, mounting holes and tab cutout as rev 1, which fit-checked in the unit.
