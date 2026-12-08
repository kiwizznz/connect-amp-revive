# connect-amp-revive

A replacement "brain" board for the 2012-era Sonos **ZP120 / Connect:Amp**. It swaps out the original CPU board and keeps the unit's own amplifier, power supply and front buttons.

> **Not affiliated with, endorsed by or connected to Sonos, Inc.** "Sonos", "ZP120" and "Connect:Amp" are trademarks of Sonos, Inc., used here only to say which hardware this fits. This repository contains no Sonos firmware, software or documents.

## Status

**Rev 1, the "explorer" board, is on hold and won't be made.** It was more complex than the job needs. The current design is the simpler **carrier board, rev A** (draft): an ESP32-S3 DevKit and a PCM5102A DAC module on a 2-layer board. See [`hardware/carrier/`](hardware/carrier/README.md).

Rev 1 (kept for reference) was the "explorer" design:

The 32-pin board-to-board header between the CPU board and the amplifier is undocumented. Rev 1 maps it in software. Each unknown pin gets a pull-low driver, a pull-high driver, and a voltage readback through analog multiplexers into the ESP32's ADC. Fifteen candidate audio pins can also be fed a test tone from the on-board DAC through audio multiplexers. Every switch is off at power-up.

Rev 2, the final board, will add Ethernet and RCA line-in at the original jack positions.

## Rev 1 at a glance

- **MCU:** ESP32-S3-WROOM-1U (external antenna). It is powered from the header's 5V, or from USB-C for bench work.
- **I/O:** three MCP23017 I/O expanders drive the per-pin switches.
- **Audio:** a PCM5102A I2S DAC feeds two CD74HC4067 audio multiplexers.
- **Readback:** two CD74HC4067 multiplexers, behind 1M series resistors, read every header pin from 0 to 36V.
- **Power:** a TLV62569 3.3V buck. The 5V input has a polyfuse and TVS diode.
- **Connectors:**
  - a 2x16 2.0 mm SMD socket in place of the original J15503;
  - a PicoBlade 10-pin socket for the front-panel ribbon, in place of J15007.
- **PCB:** 6 layers. Tracks and clearances are 0.15/0.14 mm, vias are 0.45/0.3 mm, and there is one via-in-pad (epoxy-filled).

## Layout

```
hardware/rev1/
  kicad/        KiCad 7 schematic, PCB and netlist
  fab/          JLCPCB gerbers zip, BOM, CPL (rotations already corrected for JLC), DRC report
  generator/    Python scripts that generate the schematic, PCB placement, routing clean-up and fab files
  sim/          ngspice simulations and RESULTS.md
  fitcheck/     3D-printable fit-check model (STL/3MF), with real-position part blocks and socket pin holes
  review/       per-layer PNGs for reviewing the layout
  sonos-brain-rev1-schematic.pdf
docs/           header pin measurements and notes
firmware/       explorer firmware (to come)
```

The generator scripts were written for a scratch build environment, so some hard-coded paths such as `/tmp/hw/...` need adjusting. Routing was done with Freerouting 1.9, then finished and checked with `fixroute.py` and KiCad's DRC.

## Recovering a board

The ESP32-S3 boot ROM can't be overwritten. To recover, hold **BOOT**, tap **RESET**, then release BOOT. The board can then be re-flashed over USB-C with esptool. Don't burn eFuses (secure boot, USB disable).

## Licences

- Hardware (everything under `hardware/`) is under the **CERN-OHL-S-2.0** licence. See `LICENSE-HARDWARE`.
- Software and firmware (scripts, `firmware/`) are under the **MIT** licence. See `LICENSE-SOFTWARE`.
