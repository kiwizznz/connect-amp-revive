# connect-amp-revive

A replacement "brain" for the 2012-era Sonos **ZP120 / Connect:Amp**. The aim is to swap out the original CPU board for a simple ESP32-based board, and to keep the unit's own amplifier, power supply and front buttons. The result should be a working networked amp again, without Sonos's servers.

> **Not affiliated with, endorsed by or connected to Sonos, Inc.** "Sonos", "ZP120" and "Connect:Amp" are trademarks of Sonos, Inc., used here only to say which hardware this fits. This repository contains no Sonos firmware, software or documents.

![Debug board block diagram](hardware/debug-board/debugboard-revB2-block-diagram.png)

> 🚧 **Work in progress.** The header is mapped (on a breadboard rig with a real amp). The next board, a **debug board**, is laid out, reviewed and ready to order: **not ordered yet**.
>
> **[Project page with an interactive pin map](https://kiwizznz.github.io/connect-amp-revive/)** · **[View the debug board schematic in your browser (KiCanvas)](https://kicanvas.org/?github=https%3A%2F%2Fgithub.com%2Fkiwizznz%2Fconnect-amp-revive%2Ftree%2Fmain%2Fhardware%2Fdebug-board%2Fkicad)**. No install needed.

## Where it's up to (23 Dec 2026)

| Stage | State |
|---|---|
| Identify the boards and chips | ✅ Done ([hardware overview](#the-hardware)) |
| Map the 32-pin header between the CPU board and the amp | ✅ Enough to design with. Power, ground, audio, play/mute, 36 V rail, fault, rail-OK and speaker-detect are known. 2, 11, 13, 22, 31 and 32 are still unknown and will be learned in software ([pin map](docs/pin-map.md)) |
| Map the front-panel ribbon (J15007) | ✅ Done: 3 buttons, 4 LEDs, ground ([pin map](docs/pin-map.md)) |
| **Breadboard test rig**: ESP32 dev board and jumper wires on the real amp | ✅ Built and used: tone through the speakers, rail on/off, mute ([breadboard rig](hardware/breadboard/README.md)) |
| Read the amp-side datasheets and set design rules | ✅ Done ([datasheet notes](docs/datasheet-notes.md)) |
| Rev 1 "explorer" board | ⏸ On hold, won't be made: too complex ([why](hardware/rev1/README.md)) |
| Carrier board rev A | ⏸ Superseded by the debug board; won't be ordered ([carrier](hardware/carrier/README.md)) |
| **Debug board rev B2**: schematic, layout, order files | ✅ Laid out, routed and reviewed; not ordered ([debug board](hardware/debug-board/README.md)) |
| Firmware | ⬜ Not started, apart from the breadboard probe. [What the debug board's test firmware has to do](hardware/debug-board/TEST-FIRMWARE.md) is written down |
| Final board (dual-band Wi-Fi, Ethernet, RCA line-in at the original jacks) | ⬜ Later |

### The current plan

Build a **debug board** first. It isn't the final board. It sits outside the case and connects to the middle board's 32-pin header with a 32-way cable:
- a plug-in ESP32-S3-DevKitC-1 (swap it if it gets fried) and a PCM5102A DAC;
- a jumper patch panel on every amp signal line, so any line can be moved to another driver or input;
- 4 pull-low and 4 drive-high drivers, 12 protected input channels;
- a speaker-sense ADC and an I2S microphone socket, so the firmware can hear what the amp does;
- the original front-panel cable, LEDs and test points.

Unknown pins are read, and driven only on purpose, so the firmware can learn them safely. The final board (inside the case, dual-band Wi-Fi, Ethernet, RCA line-in) comes after.

## Where help is wanted

If you can help with any of these, please open an issue.

1. **Another pair of eyes on the debug board.** It comes as [a block diagram](hardware/debug-board/debugboard-revB2-block-diagram.png), [the KiCad schematic as a PDF](hardware/debug-board/debugboard-revB2-schematic.pdf) and [the KiCad 7 project](hardware/debug-board/kicad/) with the routed board. [Its README](hardware/debug-board/README.md) says what the last review found and why the design is as it is.
2. **Do you know the ZP120 / ZP100 / Connect:Amp internals?** No public schematic or interconnect pinout seems to exist. Notes, photos or measurements from another unit would settle the unknown pins (2, 11, 13, 22, 31, 32).
3. **Measurements on a working unit.** DC voltages on the 32-pin header, idle and while playing, would answer most open questions in one go.
4. **Firmware.** First the [test firmware for the debug board](hardware/debug-board/TEST-FIRMWARE.md) (every pin, register and command is listed there), then the receiver. The stack (AirPlay, Squeezelite, Snapcast, Spotify Connect, …) is undecided, and opinions are welcome.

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
  debug-board/          next board (rev B2): schematic, routed layout, order files, cable, notes
  carrier/              rev A carrier, superseded by the debug board
  rev1/                 on-hold explorer board (KiCad, fab files, sims, fit-check model)
firmware/               the breadboard probe sketch; the debug board's firmware is still to come
```

## Licences

- Hardware (everything under `hardware/`) is under the **CERN-OHL-S-2.0** licence. See `LICENSE-HARDWARE`.
- Software and firmware (scripts, `firmware/`) are under the **MIT** licence. See `LICENSE-SOFTWARE`.
- Photos and docs under `docs/` follow the hardware licence.
