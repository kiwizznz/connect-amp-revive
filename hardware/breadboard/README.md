# Breadboard test rig

A quick way to answer the open pin questions **without ordering a board**. Your existing ESP32 dev board sits on a breadboard, and jumper wires go straight onto the middle board's 32-pin header where the old CPU board used to plug in. A test sketch then works out what the unknown pins do.

It needs no chips: just 4 small transistors, 22 resistors and a pack of special jumper wires. The order-ready carrier ([`../carrier/`](../carrier/)) stays on hold until this rig has answered the questions.

![Overview](overview.svg)

> **Safety.** The amp's case has mains voltage inside (the power supply on the amp board and the middle board). Plug and unplug every wire with the amp's **mains lead pulled out**. Keep the breadboard outside the case, and keep your hands out of the case while it is plugged in. Disconnect the speakers for the mapping run.

## What it answers

- Which of pins **4 and 5** mutes the amp and which powers it, and which way round.
- Which of pins **29 and 31** turns the 36V supply on, and which resets it.
- What the status and unknown pins (**1, 2, 3, 6, 11, 13, 17, 18, 21, 22, 30, 32**) do: their idle levels, whether they're driven or just pulled, and what changes when each control pin moves.
- Later, with the DAC module: that audio on pins 12 and 14 really reaches the speakers, and which is left.

## Parts list

| Qty | Part | Notes | Where (AU) |
|---|---|---|---|
| 1 pack | **2.0 mm to 2.54 mm female-female jumper wires** (Adafruit 1919, 40 × 17 cm) | The key part. The 2.0 mm end fits the middle board's header, the 2.54 mm end fits a normal pin strip | [Core Electronics ADA1919](https://core-electronics.com.au/female-female-2-54-to-2-0mm-jumper-wires-x-40.html), about A$16 |
| 1 | 2.54 mm male pin strip, about 24 pins (break-away) | Plugs into the breadboard. The jumper wires' 2.54 mm ends push onto it | Core, Jaycar, Altronics, or your parts drawer |
| 4 | **BC547** NPN transistor (BC548 or BC337 also fine) | Legs, flat face toward you, legs down: **C, B, E**. A 2N3904 also works but its legs run E, B, C | Jaycar, Altronics |
| 4 | 4.7 kΩ resistor | Transistor base | |
| 4 | 10 kΩ resistor | Base to ground: keeps the transistor off while the ESP32 boots | |
| 12 | **22 kΩ** resistor (20 kΩ is just as good) | In series with each input. Protects the ESP32 even if a pin sits at 14V | Core's 600-resistor pack (CE05092, A$2.95) has 1k, 4.7k, 10k and 20k |
| 2 | 1 kΩ resistor | Audio, later | |
| 1 | PCM5102A I2S DAC module (the common purple board with a 3.5 mm jack) | **Later and optional**, only for the sound test. Not needed for mapping | AliExpress or eBay, about A$5 to 8 |
| — | Breadboard (830 holes) and male-male jumper wires | You probably have these | |
| — | Your ESP32 dev board and a USB cable | ESP32-S3 DevKitC-1 or a classic ESP32 DevKitC both work | |

Total: about A$25 without the DAC module.

### The connector

The middle board's 32-pin header is a **2 × 16 shrouded box header, 2.0 mm pitch**. The old CPU board's socket J15503 plugs onto it, and its 2.0 mm pitch was confirmed by caliper (16 pins over 32 mm). The 2.0 mm ends of the jumper wires are the same width as one pin space (2 mm), so they sit side by side on the header like a socket would.

Uncertain: the box header's shroud may be a tight fit around a full row of jumper housings. Only 21 of the 32 pins get a wire, so there are gaps. If the shroud still won't take them, the fallback is a 2 × 16, 2.0 mm IDC ribbon socket (about A$3 on AliExpress) with the wires soldered to the ribbon's far end. Try the jumpers first.

## Wiring

### Which header pins get a wire

![Header map](header-map.svg)

Only these 21 pins get a wire. **Never** put a wire on 7, 8 (5V), 19 (+14V) or 26, 27, 28 (3.3V).

The repo's pin map lists 9, 10, 15, 16 and 20 as ground too, but they're left empty here: 23, 24 and 25 are enough, and they're the ones that beep to the amp board's CPU_GND pad.

### The circuits

![Circuits](circuits.svg)

### Full wiring table

Every connection, from the middle board's 32-pin header (J1) to the ESP32. "Via" is the part on the breadboard between them.

| J1 pin | What it is | Via | ESP32-S3 DevKitC-1 GPIO | Classic ESP32 GPIO |
|---|---|---|---|---|
| 23, 24, 25 | Ground | straight to the breadboard GND rail | GND | GND |
| 4 | Control (mute or amp power) | transistor Q1 collector (circuit A) | 4 | 32 |
| 5 | Control (amp power or mute) | transistor Q2 collector | 5 | 33 |
| 29 | Control (36V enable or PSU reset) | transistor Q3 collector | 6 | 21 |
| 31 | Control (PSU reset or 36V enable) | transistor Q4 collector | 7 | 23 |
| 1 | Status input | 22k (circuit B) | 8 | 34 |
| 2 | Unknown | 22k | 9 | 35 |
| 3 | PSU status? | 22k | 10 | 36 (VP) |
| 6 | Status input | 22k | 11 | 39 (VN) |
| 11 | Unknown (maybe I2C) | 22k | 12 | 4 |
| 13 | Unknown (maybe I2C) | 22k | 13 | 13 |
| 17 | Unknown | 22k | 14 | 14 |
| 18 | Unknown | 22k | 18 | 27 |
| 21 | Unknown (has a pull-down) | 22k | 21 | 16 |
| 22 | Unknown | 22k | 1 | 17 |
| 30 | PSU status? | 22k | 2 | 18 |
| 32 | PSU status? | 22k | 3 | 19 |
| 12 | Audio A (later) | 1k from DAC L out (circuit D) | — | — |
| 14 | Audio B (later) | 1k from DAC R out | — | — |
| — | DAC BCK / LRCK / DIN (later) | wire | 15 / 16 / 17 | 26 / 25 / 22 |
| — | DAC VIN, GND, SCK (later) | VIN to the ESP32's 5V pin; GND and SCK to the GND rail | | |

The ESP32 itself is powered from the laptop over USB. The amp's 5V and 3.3V pins are not used.

The S3 GPIOs are the same as the carrier board design, so the sketch carries over. On a classic ESP32 with a **WROVER** module, GPIO16 and 17 are taken by its PSRAM: say so and the table will be changed.

### Laying it out on the breadboard

1. Push a 21-pin strip of male pins into the breadboard along one edge, one pin per row. Label each row with its J1 pin number (masking tape). This is the landing strip for the jumper wires.
2. Put the ESP32 dev board across the centre channel at the other end.
3. In between, build the 4 transistor stages (circuit A) and the 12 input resistors (circuit B), each going from its landing-strip row to the GPIO in the table.
4. Connect one GND rail to the ESP32's GND pin and to the landing-strip rows for J1 pins 23, 24 and 25.

## Steps

1. **Before you remove the CPU board,** put a dab of marker or tape on the end of the middle board's header that sits under the CPU board's **pin 1** (the end by the CPU board's mounting hole and the white J15007 connector). Then unplug the mains, remove the CPU board and disconnect the speakers.
2. **Orientation check (mains unplugged, meter on Ω).** Plug jumper wires onto the four pins of columns 12 and 13 (counting from the marked end), and put the meter probes on the wires' far ends, using a male pin in each so the fat probes have something to hold:
   - the two pins of column 12 (23 and 24) read about 0 Ω to each other;
   - in column 13, **exactly one** pin reads about 0 Ω to column 12. That one is **pin 25**, so its row is the odd row.

   If neither pin of column 13 reads 0 Ω, the marked end is the wrong end. Recheck before going on.
3. **Build the breadboard** (circuits A and B, plus ground) and flash the sketch [`firmware/breadboard-probe/`](../../firmware/breadboard-probe/) from the Arduino IDE (board package "esp32" by Espressif, 3.x). Open the Serial Monitor at 115200 baud with "Newline". With nothing connected to the amp yet, type `s`: every input should read `weak`.
4. **Connect the 21 jumper wires** to the header, mains still unplugged, following the header map.
5. **First power-up.** If you can, run the laptop on battery. Plug in the amp's mains lead, wait 10 seconds, and type `s`. Copy the whole Serial Monitor output into the project thread.
6. **One control pin at a time.** Type `p4`, wait for "released", then `s`. Repeat with `p5`, `p29` and `p31`. Each one pulls that pin low for 3 seconds, and the log shows every input that changes. Listen and look too: a relay click, a fan, or the power LED changing are all worth noting. Paste the log into the thread.
7. **Unplug the mains** before you touch any wire again.

The log from steps 5 and 6 should settle which control pin does what, and narrow down most of the unknown pins. Copy it into the thread as-is; there's no need to interpret it.

### Later: the sound test

Once step 6 has shown which pin unmutes the amp, wire the DAC module (circuit D) and connect one cheap speaker. The sketch plays a quiet 440 Hz tone with `tl`, `tr` or `tb`, and `t0` stops it. The exact command order for unmuting will follow from the step 6 log. The tone is at about −20 dB on purpose, because the PCM5102A is about 6 dB louder than the old DAC.

## The test sketch

[`firmware/breadboard-probe/breadboard-probe.ino`](../../firmware/breadboard-probe/breadboard-probe.ino) picks the right pin table for an ESP32-S3 or a classic ESP32 on its own.

| Command | What it does |
|---|---|
| `s` | Snapshot of every input: level, whether it's **strong** (driven) or **weak** (floating or only weakly pulled), and its voltage where the GPIO has an ADC |
| `w` | Turns the change log on or off (on at start). Every input change is printed with a timestamp |
| `p4`, `p5`, `p29`, `p31` | Pulls that J1 pin low for 3 seconds, then lets it go |
| `h4`, `h5`, `h29`, `h31` | Holds that pin low until `r` |
| `r` | Releases all control pins (the safe state) |
| `tl`, `tr`, `tb`, `t0` | Tone on the left, right or both DAC outputs, or off |

It only ever pulls one control pin low at a time. At boot and after `r`, every transistor is off, which is the same as having no CPU board plugged in. The sketch has been syntax-checked but not yet run on hardware.

How "strong or weak" works: the sketch reads each input with the ESP32's internal pull-down on, then with the pull-up on. If the reading follows the internal pull, the line is floating or only weakly pulled (about 100 kΩ or more). If it doesn't change, something on the amp side is driving it. The classic ESP32's GPIO34 to 39 have no internal pulls, so they show `n/a`.

## Why these parts

- **Transistors on the control pins.** The amp side already has pull-ups to 5V on pins 4 and 5 (5.8 kΩ and 11.4 kΩ) and on 29 and 31 (about 111 kΩ). The old board pulled these lines low with an open-drain chip, and a transistor does the same thing. The amp's mute input needs at least 3.5 V to mute, which a 3.3 V ESP32 pin can't give, but the amp's own 5V pull-up does it when the transistor is off. So "off" is always the safe state.
- **22 kΩ in series on every input.** None of the unknown pins can push more than about 0.5 mA into the ESP32 even at 14V, and 22 kΩ is still low enough for the strong/weak test and the voltage reading to work.
- **No regulator, buffer chip or level shifter.** The ESP32 runs from USB, and the resistors and transistors do the level handling.
- **Grounds.** The amp's logic ground doesn't connect to the chassis, and the standby supply that makes it uses an isolating transformer and an optocoupler, so it should be isolated from mains. Tying it to the ESP32's ground is then fine. Running the laptop on battery for the first power-up removes any doubt.
