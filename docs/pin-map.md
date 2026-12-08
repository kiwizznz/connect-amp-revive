# The 32-pin interconnect: what we know (8 Dec 2026)

The old CPU board (DA0AG5CB8D0) plugs onto a 32-pin header on the **middle board** (DAAG5TH11D0). The middle board then plugs into a 36-pin socket (J16003) on the **amp board** (DA0AG5TH2D0). Every finding below comes from **unpowered** meter readings (continuity, diode and Ω) and from photos. Nothing has been measured with the unit powered yet.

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
| 9, 10, 15, 16, 20 | Ground | confirmed | 0.10 Ω to pin 23 on the old CPU board; all joined on the middle board |
| 23, 24, 25 | Ground (logic ground, isolated from chassis) | confirmed | Beep to the amp board's CPU_GND pad |
| 19 | +14VA analog supply | probable | Charges like a capacitor to ground; beeps to the +14VA pad. Feeds the old board's op-amps |
| 26, 27, 28 | 3.3V rail | probable | Beep to the amp board's 3.3V pad (capacitor charging) |
| 12, 14 | **Audio**, line level, single-ended | confirmed | Traced through two film caps on the middle board to 36-pin 25/23. The TC2001 inputs are biased at ~2.4 V |
| 4 | CPU output, open-drain (amp mute or amp power) | confirmed (output), guess (which) | Traced to a 74LVC06 output on the old board; 5.83 k pull-up to 5V on the amp side |
| 5 | CPU output, open-drain (amp power or amp mute) | confirmed (output), guess (which) | Traced to a 74LVC06 output; 11.4 k pull-up to 5V on the amp side |
| 1, 6 | Status inputs to the CPU | confirmed (input) | Traced to 74LVC06 inputs, used as a 5V-tolerant buffer |
| 29, 31 | Power-supply control: 36V enable and PSU reset (order unknown) | probable | Stop on the middle board; matched ~115 k to the MC34067's Enable pin |
| 3, 30, 32 | Power-supply status: fault, 36V undervoltage, 14V undervoltage | guess | Stop on the middle board near the LM339 comparators; near-open readings |
| 11, 13 | Maybe I2C to temperature sensors | guess | Matched pair, 540 k to 5V |
| 2 | Status line | guess | 13.8 k to 5V, matching pin 1 |
| 17, 18 | Unknown | — | Matched pair, ~35 MΩ (effectively open) |
| 21 | Unknown | — | The only pin with a pull-down (8.86 k to ground) |
| 22 | Unknown | — | Reads like a capacitor both ways |

Pins 4 and 5 are **not** wired straight to the TC2001's MUTE pin (~21 MΩ), so a transistor stage sits between them. Which level mutes is still unknown.

## Still open

- The exact job of 2, 11, 13, 17, 18, 21 and 22.
- Which of 4/5 is mute, which of 29/31 is the 36V enable, and their polarity.
- The pinout of the 10-pin front-panel ribbon (J15007): 3 buttons and a status LED.

The carrier board reads every unknown pin and never drives one. The first powered test then answers most of these in software. See [`hardware/carrier/README.md`](../hardware/carrier/README.md).

The full measurement log is in [probe-log.md](probe-log.md).
