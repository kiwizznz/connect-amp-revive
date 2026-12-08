# Chips on the amp side, and the design rules they set

These are the chips the replacement board has to talk to, read against their datasheets. The PDFs aren't in this repo because of the vendors' licences. Use the links.

## Datasheets

| Chip | Where | Role | Datasheet |
|---|---|---|---|
| Tripath TC2001 | amp board underside, U16007 | Class-T amp controller; takes the analog audio | [TK2150 kit (TC2001 + TP2150)](https://eu.profusion.uk/media/assets/product/documents/tk2150.pdf) |
| ST STA508 | amp board, under the heatsink | Quad half-bridge output stage, driven by the TC2001 | [st.com](https://www.st.com/resource/en/datasheet/sta508a.pdf) |
| onsemi MC34067 | middle board | Resonant controller for the 36V supply | [onsemi](https://www.onsemi.com/download/data-sheet/pdf/mc34067-d.pdf) |
| LM339 ×2 | middle board | Quad comparator (supply monitoring) | [TI](https://www.ti.com/lit/ds/symlink/lm339.pdf) |
| LM324 | middle board | Quad op-amp | [TI](https://www.ti.com/lit/ds/symlink/lm324.pdf) |
| 74LVC06 | old CPU board, U15508 | Hex open-drain inverter on the control lines | [TI](https://www.ti.com/lit/ds/symlink/sn74lvc06a.pdf) |
| LM393 | old CPU board, U15002 | Dual comparator (beside a thermistor) | [TI](https://www.ti.com/lit/ds/symlink/lm393.pdf) |
| MMBT2907A ×4 | old CPU board, Q15000/4/5/6 | PNP drivers, probably for the front-panel LED | [onsemi](https://www.onsemi.com/download/data-sheet/pdf/mmbt2907alt1-d.pdf) |
| AK4626A | old CPU board | Codec (the old DAC) | [AKM (viewer)](https://html.alldatasheet.com/html-pdf/136837/AKM/AK4626A/54/1/AK4626A.html) |
| NE5532 | old CPU board | Audio output buffers | [TI](https://www.ti.com/lit/ds/symlink/ne5532.pdf) |
| PC817 | amp board | Optocoupler in the standby supply | [Sharp](https://mm.digikey.com/Volume0/opasdata/d220001/medias/docus/8886/PC817X.pdf) |

## Pins that matter

**TC2001 (SOIC-28):**
- 23 IN1 and 28 IN2: single-ended inputs, biased at ~2.4 V, ~1.5 V input range.
- 24 MUTE: ≥3.5 V or floating mutes, ≤1.0 V plays. It needs 5V logic, so a 3.3V pin can't drive it.
- 8 HMUTE: 5V push-pull output, high when muted or faulted.
- 18 OVRLDB: low on input overload (clipping).
- 17/19: supply under/over-voltage sense. This gives a non-latched mute of about 200 ms.
- An over-current fault latches until MUTE is toggled.

**STA508 (PowerSO36):**
- 25 PWRDN, 26 TRI-STATE.
- 27 FAULT and 28 TH-WAR: open-collector outputs.
- Logic pins are 5.5 V max.
- ST's reference circuit loops FAULT back to TRI-STATE, so short-circuit recovery is probably handled on the amp board.

**MC34067 (DIP-16):**
- 9 Enable/UVLO: pulling it low turns the supply off, and a short low pulse clears the fault latch.
- 10 Fault input.
- It drives the power stage through a gate-drive transformer, so pin 9 may sit on the low-voltage side.

**74LVC06:** outputs are open-drain and tolerate 5.5 V. The old CPU used it both to drive 5V control lines (pins 4 and 5) and to read 5V status lines (pins 1 and 6).

## Design rules for any replacement board

- **No 5V on an ESP32 pin.** Status lines are pulled up to 5V on the amp side, so read them through 5V-tolerant buffers or level shifters.
- **Drive control lines open-drain**, as the old board did. The amp side has its own pull-ups.
- **Hold MUTE high until the 36V supply is up.** Power-up order: muted → 36V on → wait until the undervoltage flags clear plus ≥200 ms → unmute. Power-down: mute → ~100 ms → 36V off.
- **The 36V supply and the amp stay off by default**, during boot and reset as well.
- **Over-current latch:** toggle MUTE to clear it. Give up after a few tries rather than looping.
- **Audio level:** the PCM5102A's 2.1 Vrms full scale is about 6 dB hotter than the old AK4626A (~3.0 Vpp). Cap the volume at −6 dB, or fit a divider. Keep the middle board's film coupling caps, since the TC2001 biases its own inputs.
- **Never wire pin 19 (+14VA)** to anything, and don't tie a second 3.3V regulator onto pins 26–28.
