# connect-amp-revive

A replacement "brain" for the 2012-era Sonos **ZP120 / Connect:Amp**. The aim is to swap out the original CPU board for a simple ESP32-based board, and to keep the unit's own amplifier, power supply and front buttons. The result should be a working networked amp again, without Sonos's servers.

> **Not affiliated with, endorsed by or connected to Sonos, Inc.** "Sonos", "ZP120" and "Connect:Amp" are trademarks of Sonos, Inc., used here only to say which hardware this fits. This repository contains no Sonos firmware, software or documents.

![Carrier board block diagram](hardware/carrier/block-diagram.png)

> 🚧 **Work in progress.** Nothing here has been built or tested yet. The carrier board is a draft for review: its schematic is complete, but the PCB is only roughly placed and **not routed**.
>
> **[Project page with an interactive pin map](https://kiwizznz.github.io/connect-amp-revive/)** · **[View the KiCad schematic and board in your browser (KiCanvas)](https://kicanvas.org/?github=https%3A%2F%2Fgithub.com%2Fkiwizznz%2Fconnect-amp-revive%2Ftree%2Fmain%2Fhardware%2Fcarrier%2Fkicad)**. No install needed.

## Where it's up to (8 Dec 2026)

| Stage | State |
|---|---|
| Identify the boards and chips | ✅ Done ([hardware overview](#the-hardware)) |
| Map the 32-pin header between the CPU board and the amp | 🟡 Mostly done. Power, ground, audio and the 4 control outputs are known; 7 pins are still unknown ([pin map](docs/pin-map.md)) |
| **Breadboard test rig** to map the last pins with an ESP32 dev board and jumper wires | 🟡 Guide and test sketch ready, not built yet ([breadboard rig](hardware/breadboard/README.md)) |
| Read the amp-side datasheets and set design rules | ✅ Done ([datasheet notes](docs/datasheet-notes.md)) |
| Rev 1 "explorer" board | ⏸ On hold, won't be made: too complex ([why](hardware/rev1/README.md)) |
| **Carrier board rev A**: block diagram, schematic, KiCad project | 🟡 Draft, out for review ([carrier](hardware/carrier/README.md), [KiCad project](hardware/carrier/kicad/)) |
| Carrier PCB layout | 🟡 Outline, holes and connectors fixed; parts placed roughly; not routed. Module footprints to be measured |
| Firmware | ⬜ Not started |
| Final board (dual-band Wi-Fi, Ethernet, RCA line-in at the original jacks) | ⬜ Later |

### The current plan

Build a **carrier board** from proven modules:
- an ESP32-S3 DevKitC-1U;
- a PCM5102A DAC breakout;
- a pair of 74LVC244 buffers to read the amp's 5V status lines;
- four MOSFETs to drive its open-drain control lines.

It plugs in where the old CPU board was, on the same 32-pin header and front-panel ribbon. Unknown pins are only ever read, never driven, so the first powered test can identify them safely in software.

## Where help is wanted

If you can help with any of these, please open an issue.

1. **Review the carrier schematic.** It comes as [an overview PDF](hardware/carrier/carrier-revA-schematic.pdf), [the KiCad schematic as a PDF](hardware/carrier/carrier-revA-kicad-schematic.pdf), and [the KiCad 7 project](hardware/carrier/kicad/). The design questions are listed in [its README](hardware/carrier/README.md#open-questions-before-layout).
2. **Do you know the ZP120 / ZP100 / Connect:Amp internals?** No public schematic or interconnect pinout seems to exist. Notes, photos or measurements from another unit would settle the unknown pins (2, 11, 13, 17, 18, 21, 22), and also which of 4/5 is mute and which of 29/31 is the 36V enable.
3. **Measurements on a working unit.** DC voltages on the 32-pin header, idle and while playing, would answer most open questions in one go.
4. **The front-panel ribbon pinout** (10-pin J15007: three buttons and a status LED).
5. **KiCad layout.** The carrier is a simple 2-layer board, but the outline is tight.
6. **Firmware.** ESP32-S3 with I2S out. The receiver stack (AirPlay, Squeezelite, Snapcast, Spotify Connect, …) is undecided, and opinions are welcome.

## The hardware

The unit has three boards:

- **CPU board** (DA0AG5CB8D0, being replaced). It carries:
  - an MPC8247 CPU, RAM and flash;
  - an AK4626A codec with NE5532 buffers;
  - Ethernet PHYs and a mini-PCI Wi-Fi card.
  
  It talks to the rest of the unit through a 2x16 2.0 mm socket (J15503) and a 10-pin 1.25 mm front-panel ribbon (J15007).
- **Middle board** (DAAG5TH11D0, kept). It carries the 36V resonant supply controller (MC34067, LM339 ×2, LM324) and the interconnect. Its 32-pin header takes the CPU board, and its 36-pin header plugs into the amp board.
- **Amp board** (DA0AG5TH2D0, kept). It carries:
  - a Tripath TC2001 class-T controller with analog, single-ended inputs;
  - an ST STA508 output stage;
  - the standby supply;
  - the speaker terminals.
  
  Its test pads are labelled 36V, +14VA, 5V, 3.3V, 5V_SW and CPU_GND.

**Mechanics** (measured with calipers):
- The old CPU board is 130 mm long and 1.4 mm thick, and mounts component-side down.
- Mounting-hole centres: H1–H2 126 mm, H2–H3 71.5 mm, H3–H1 114.6 mm.
- J15503 is 32 mm long and 4.2 mm tall.

The board outline, holes and tab cutout are in the rev 1 design and are reused for the carrier.

## Repository layout

```
docs/
  pin-map.md            what each of the 32 header pins does, with confidence and evidence
  probe-log.md          the meter readings behind it
  datasheet-notes.md    amp-side chips, datasheet links, design rules
  images/               annotated photos of each connector, with pin numbers
hardware/
  breadboard/           breadboard test rig: wiring guide and figures
  carrier/              current design: block diagram, schematic PDF/SVG, BOM, notes
  rev1/                 on-hold explorer board (KiCad, fab files, sims, fit-check model)
firmware/               (to come)
```

## Licences

- Hardware (everything under `hardware/`) is under the **CERN-OHL-S-2.0** licence. See `LICENSE-HARDWARE`.
- Software and firmware (scripts, `firmware/`) are under the **MIT** licence. See `LICENSE-SOFTWARE`.
- Photos and docs under `docs/` follow the hardware licence.
