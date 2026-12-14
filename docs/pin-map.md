# The 32-pin interconnect: what we know (8 Dec 2026)

The old CPU board (DA0AG5CB8D0) plugs onto a 32-pin header on the **middle board** (DAAG5TH11D0). The middle board then plugs into a 36-pin socket (J16003) on the **amp board** (DA0AG5TH2D0). Most findings below come from **unpowered** meter readings (continuity, diode and Ω) and from photos. The powered results from 12–13 Dec 2026 are in [Powered findings](#powered-findings-1213-dec-2026).

## Pin numbering

The numbers are the ones printed on the old CPU board's socket, J15503. Pin 1 is at the mounting-hole end, odd pins are on the row nearer the chips, and 31/32 are at the far end. A beep test confirmed that the middle board's 32-pin header uses the same numbers.

| Board | Picture |
|---|---|
| Old CPU board, chip side up | [cpu-board-J15503.jpg](images/cpu-board-J15503.jpg) |
| Middle board, solder side (32-pin at the top, 36-pin at the bottom) | [middle-board-solder-side.jpg](images/middle-board-solder-side.jpg) |
| Amp board, J16003 socket (middle board removed) | [amp-board-J16003.jpg](images/amp-board-J16003.jpg) |
| Amp board underside, TC2001 amp controller | [amp-board-TC2001.jpg](images/amp-board-TC2001.jpg) |
| Overview drawing | [socket-pin-numbers.png](images/socket-pin-numbers.png) |

**32-pin to 36-pin:** most pins pass straight through the middle board, with 32-pin *n* landing on 36-pin *37 − n*. Five pins don't pass through: **3, 29, 30, 31 and 32** stop at the middle board's power-supply circuit. The audio pins pass through film caps (12 → 25, 14 → 23).

## Pin table

Confidence: **confirmed** = traced or measured directly; **probable** = strong indirect evidence; **guess** = plausible only.

| Pin | Function | Confidence | Evidence |
|---|---|---|---|
| 7, 8 | +5V from the amp board | confirmed | Beeps to the amp board's 5V pad; 0 Ω to each other |
| 9, 10, 15, 16, 20 | Ground (second group) | confirmed | 0.10 Ω to pin 23 on the old CPU board; all joined on the middle board. **Must be tied to logic ground** when the CPU board is absent: the amp stays silent until it is |
| 23, 24, 25 | Ground (logic ground, isolated from chassis) | confirmed | Beep to the amp board's CPU_GND pad |
| 19 | +14VA analog supply | probable | Charges like a capacitor to ground; beeps to the +14VA pad. Feeds the old board's op-amps |
| 26, 27, 28 | 3.3V rail | probable | Beep to the amp board's 3.3V pad (capacitor charging) |
| 12, 14 | **Audio**, line level, single-ended | confirmed | Traced through two film caps on the middle board to 36-pin 25/23. The TC2001 inputs are biased at ~2.4 V |
| 4 | CPU output, open-drain: **pulled low = amp on / unmuted** | confirmed | Traced to a 74LVC06 output on the old board; 5.83 k pull-up to 5V on the amp side. Powered: holding it low plays audio |
| 5 | CPU output, open-drain: **pulled low = mute (latching)** | confirmed (powered) | Traced to a 74LVC06 output; 11.4 k pull-up to 5V on the amp side. Powered: pulling it low while 4 is low kills the sound, and the mute stays latched after 5 is released. Releasing 4 for ~1 s and pulling it low again clears it |
| 1 | Status to the CPU: **mute-latch flag** (low = latched) | confirmed (powered) | Traced to a 74LVC06 input. HIGH while playing; drops to ~0.23 V when a mute from 5 has latched; HIGH again once the latch is cleared |
| 6 | Status to the CPU: tracks amp on/mute | confirmed (powered) | Traced to a 74LVC06 input. HIGH (≥3 V) while playing, ~0.14 V when muted or with 4 released |
| 29 | **36V rail enable, active-high** (low = standby) | confirmed (powered) | Stops on the middle board; ~115 k to the MC34067's Enable pin. Released it floats at ~0 V, so it needs a pull-up (the old CPU board supplied one). With 1k to 5V, all four speaker terminals sit at ~18.2 V (half of 36 V); pulling it low against the 1k drops them to 6.6 V (standby) and 30 goes low; releasing it brings the rail back |
| 31 | Power-supply control, role unknown | — | Stops on the middle board. Released it floats at ~0 V. Powered: held high (5V via 1k, from power-up) or pulled low, it changes nothing we can see: the 36V rail, the other pins and the sound stay the same. A 1 s low pulse does not clear the mute latch |
| 3 | Status: tracks amp on/mute | probable (powered) | Stops on the middle board near the LM339 comparators. HIGH (≥3 V) while playing. Otherwise it drifts by itself, anywhere from ~0.14 to ~1.6 V, with no clear link to the 36V rail or to 31 |
| 30 | **36V rail status** (HIGH = rail up) | probable (powered) | Stops on the middle board near the LM339s. Strong low with the rail off, weak HIGH with it on; unaffected by mute |
| 32 | Power-supply status, maybe 14V undervoltage | guess | Stops on the middle board near the LM339s. Metered ~2.26 V with the rail on (one reading) and jumping around in standby, so it seems to float when the rail is off. Weakly driven |
| 11, 13 | Unknown; I2C not shown | guess | Matched pair, 540 k to 5V. Powered: ~1.8 V with the 36V rail on, low in standby, high impedance in both (the ESP32's ~45k pull-up overrides them). No device answered an I2C scan (0x08–0x77, both ways round, rail on and standby), through 20k or 1k. That makes I2C less likely but does not rule it out: a sensor may not accept these levels, or may need another signal first |
| 2 | Status line | guess | 13.8 k to 5V, matching pin 1 |
| 17 | Status: **left speaker connected** while muted (weak HIGH = connected, strong low = out) | probable (powered) | ~35 MΩ unpowered. Tested with the speakers unplugged one at a time (see below). Valid only while muted: it also goes strong low whenever the amp is unmuted |
| 18 | Status: **right speaker connected** while muted (strong low = connected, weak HIGH = out) | probable (powered) | ~35 MΩ unpowered (matched with 17). Opposite sense to 17. Tested with the speakers unplugged one at a time (see below). Strong low when unmuted with both speakers in |
| 21 | Unknown | — | The only pin with a pull-down (8.86 k to ground) |
| 22 | Unknown | — | Reads like a capacitor both ways |

Pins 4 and 5 are **not** wired straight to the TC2001's MUTE pin (~21 MΩ), so a transistor stage sits between them. Which level mutes is still unknown.

## Still open

- The exact job of 2, 11, 13, 21 and 22.
- The job of 31 (no visible effect high or low) and 32.
- Whether 17 and 18 react to a speaker being plugged or unplugged while the amp is on (every test so far used a power cycle), and what 18 does when unmuted with a speaker missing.
- Front-panel ribbon J15007: what ribbon 10 (red wire) does, and the LED series resistors on the old board.

The carrier board reads every unknown pin and never drives one. The first powered test then answers most of these in software. See [`hardware/carrier/README.md`](../hardware/carrier/README.md).

## Front-panel ribbon J15007 (14 Dec 2026, unpowered)

10-pin, ~1.25 mm pitch, on the CPU board next to J15503. With the CPU board chip side up and J15503 pin 31/32 at the top, ribbon pin 1 is the top pin (by the white silkscreen dot) and 10 is the bottom pin (by the mounting hole).

![J15007 and J15503 pin numbers](images/cpu-board-J15007.jpg)

| Ribbon pin | Role | Confidence | Evidence |
|---|---|---|---|
| 1 | **Mute button** (closes to ground) | confirmed | Front-panel cable: beeps to 6 when mute is pressed. 6.9 k to ground on the CPU-board side |
| 2 | **Green LED** behind the mute button (anode) | confirmed | Diode mode to 6: 1.85 V, glows green. Collector of PNP T1 |
| 3 | **Orange LED**, front status LED (anode) | confirmed | Glows orange in diode mode (reads OL). Collector of PNP T2 |
| 4 | **White LED**, front status LED (anode) | confirmed | Glows white in diode mode (reads OL). Collector of PNP T3 |
| 5 | **Red LED** (anode) | confirmed | Diode mode to 6: 1.71 V, glows red. Collector of PNP T4 |
| 6, 7 | Ground | confirmed | Beep to J15503 9, 10, 15, 16, 20, 23, 24, 25 and to the 74LVC06 ground |
| 8 | **Volume up button** (closes to ground) | confirmed | Beeps to 6 when pressed |
| 9 | **Volume down button** (closes to ground) | confirmed | Beeps to 6 when pressed |
| 10 | Unknown, probably unused | — | Open to ground and 3.3V on the CPU board. This is the cable's **red** wire |

No ribbon pin reaches J15503 except ground, and none reaches the 74LVC06 (U15508). The buttons and LEDs go to the CPU on inner layers.

The buttons are active low: each one shorts its line to ground, so the new board needs pull-ups (the ESP32's internal ones work). The LEDs are common-cathode to ground; the old board drives each anode from 3.3V through a PNP high-side switch (and presumably a series resistor), so the new board drives each LED line high through a resistor, from a GPIO or a small high-side switch.

For the carrier: route ribbon 1, 8 and 9 to GPIOs with pull-ups, 10 to a spare GPIO or a test pad, and 2 to 5 through series resistors (start around 330R to 1k, check brightness).

## Powered findings (12–13 Dec 2026)

Tested with the ESP32 breadboard probe in place of the CPU board, and a PCM5102 DAC feeding a test tone into 12 and 14.

- **Audio plays** with: the second ground group (9, 10, 15, 16, 20) tied to logic ground, and 4 pulled low.
- With 29 released, the speaker terminals idle at ~6.6 V, and the tone plays quietly from the low-voltage supply.
- With 29 pulled to 5V via 1k, the 36V rail comes up: all four terminals read ~18.2 V. With 4 also pulled low, the tone plays cleanly.
- 12 → **right** speaker, 14 → **left** speaker.
- Pulling 31 low, or driving 21 high, changed nothing audible. 31 low does not drop the 36V rail.
- **Mute latch:** with 4 low and the tone playing, pulling 5 low mutes; releasing 5 does *not* unmute (1 goes low as the latch flag). Releasing 4 for ~1 s and pulling it low again restores the sound. Same behaviour with the rail on or off.
- Pulling 3 high (5V via 1k) changed nothing.
- **Start-up / shut-down order (pops):** turning the 36V rail on while unmuted gave a couple of pops; turning it on while muted, then unmuting ~3 s later, gave one pop. Muting gave a slight pop; going to standby while muted gave none. Firmware should therefore: rail on (release 29) while muted → wait → unmute (4 low); and mute (release 4) → standby (29 low). The rail-status line 30 goes HIGH within ≤0.4 s of releasing 29 and drops within a few seconds of pulling it low.
- **Background crackle:** a faint crackle is audible whenever the amp is unmuted, even with no tone, and stops when muted. We first blamed the breadboard audio wiring; the 14 Dec checks below don't support that as the main cause.
- The channel map (12 → right, 14 → left) holds with the 36V rail on.
- **Standby:** with the 1k pull-up fitted, the probe pulling 29 low puts the amp in standby (terminals 6.6 V, 30 low); releasing it restores the 36V rail (18.2 V). Note that the amp powers up with the rail on, before the ESP32 boots; a carrier board should default 29 to standby.

### 14 Dec 2026

- **I2C scan of 11/13:** no device answered (details in the pin table).
- **31 held high:** rail still 18.2 V at the speaker terminals, tone plays as before.
- **17 and 18 report which speakers are connected.** Muted, 36V rail on, with a mains power cycle between steps:

  | Speakers | 17 | 18 |
  |---|---|---|
  | Both in | weak HIGH | strong low |
  | Left out | strong low | strong low |
  | Right out | weak HIGH | weak HIGH |
  | Both out | strong low | weak HIGH |

  The levels went back to normal once both speakers were reconnected. Firmware can use this to warn about a missing speaker, but only while muted.
- **Crackle checks** (unmuted, no tone, judged by ear):
  - A second ground jumper from 10 to the breadboard ground made no clear difference.
  - With the audio jumpers unplugged from 12 and 14 at the header, the crackle was still there, though quiet. So it does not come mainly through the DAC or its wires.
  - Still possible: noise from the amp or its power supply, noise through the shared ground or control wires, or pickup on the open inputs. Next check: 12 and 14 joined to ground at the header, which removes input pickup.

The day-by-day tone-test log is kept outside the repo, in `dac-picture/tonetest-2026-12-12.log`.

The full measurement log is in [probe-log.md](probe-log.md).
