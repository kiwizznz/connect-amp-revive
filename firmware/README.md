# Firmware (to come)

ESP32-S3 firmware for the [carrier board](../hardware/carrier/README.md).

## Breadboard probe (now)

[`breadboard-probe/`](breadboard-probe/) is a small Arduino sketch for the [breadboard test rig](../hardware/breadboard/README.md). It runs on an ESP32-S3 or classic ESP32 dev board, logs every unknown pin and pulls one control pin at a time.

## First job: a bring-up and mapping tool

Run it with the speakers disconnected. It will:
1. read every status pin with all outputs off;
2. pull each control pin low in turn, one at a time, and log what changes;
3. walk the ten front-panel lines to find the buttons, the LED and ground.

## Then: the audio receiver

This is I2S into the PCM5102A, with the receiver stack still to be chosen. The amp's power-up and power-down sequence, mute handling and volume cap are in [docs/datasheet-notes.md](../docs/datasheet-notes.md#design-rules-for-any-replacement-board).

## Recovery

The ESP32-S3 boot ROM can't be overwritten. To recover a board:
1. Hold **BOOT**, tap **RESET**, then release BOOT.
2. Re-flash over USB with esptool.

Never burn eFuses (secure boot, USB disable).
