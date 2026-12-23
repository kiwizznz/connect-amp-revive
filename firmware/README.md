# Firmware (to come)

ESP32-S3 firmware for the [debug board](../hardware/debug-board/README.md), the next board to be built. It replaces the carrier board that this page was first written for.

## Breadboard probe (now)

[`breadboard-probe/`](breadboard-probe/) is a small Arduino sketch for the [breadboard test rig](../hardware/breadboard/README.md). It runs on an ESP32-S3 or classic ESP32 dev board, logs every unknown pin and pulls one control pin at a time. Don't flash it on the debug board: the pins there are different.

## Next: the test firmware for the debug board

Not written yet. What it has to do, command by command and register by register, is in [`TEST-FIRMWARE.md`](../hardware/debug-board/TEST-FIRMWARE.md). The [first power-up](../hardware/debug-board/README.md#first-power-up) of the board needs it from step 3 on.

## Then: the audio receiver

This is I2S into the PCM5102A, with the receiver stack still to be chosen. The amp's power-up and power-down sequence, mute handling and volume cap are in [docs/datasheet-notes.md](../docs/datasheet-notes.md#design-rules-for-any-replacement-board).

## Recovery

The ESP32-S3 boot ROM can't be overwritten. To recover a board:
1. Hold **BOOT**, tap **RESET**, then release BOOT.
2. Re-flash over USB with esptool.

Never burn eFuses (secure boot, USB disable).
