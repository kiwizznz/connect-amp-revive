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
| 31 | Power-supply control, role unknown | — | Stops on the middle board. Released it floats at ~0 V. Pulling it low does not drop the 36V rail, and a 1 s low pulse does not clear the mute latch. Only visible effect: J1-3 shifts slightly |
| 3 | Status: tracks amp on/mute | probable (powered) | Stops on the middle board near the LM339 comparators. HIGH (≥3 V) while playing; ~0.6–1.6 V otherwise. Rises from ~1.16 to ~1.61 V while 31 is pulled low |
| 30 | **36V rail status** (HIGH = rail up) | probable (powered) | Stops on the middle board near the LM339s. Strong low with the rail off, weak HIGH with it on; unaffected by mute |
| 32 | Power-supply status, maybe 14V undervoltage | guess | Stops on the middle board near the LM339s. Reads weak HIGH in every powered test so far |
| 11, 13 | Maybe I2C to temperature sensors | guess | Matched pair, 540 k to 5V. Powered: weak HIGH with the 36V rail on, weak low in standby |
| 2 | Status line | guess | 13.8 k to 5V, matching pin 1 |
| 17 | Status: tracks amp on/mute (strong low = playing) | probable (powered) | ~35 MΩ unpowered. Powered: strong low while playing, weak HIGH when muted or with 4 released |
| 18 | Unknown | — | ~35 MΩ unpowered (matched with 17). Strong low in every powered test so far |
| 21 | Unknown | — | The only pin with a pull-down (8.86 k to ground) |
| 22 | Unknown | — | Reads like a capacitor both ways |

Pins 4 and 5 are **not** wired straight to the TC2001's MUTE pin (~21 MΩ), so a transistor stage sits between them. Which level mutes is still unknown.

## Still open

- The exact job of 2, 11, 13, 21 and 22.
- The job of 31 (it neither drops the 36V rail nor clears the mute latch), 18 and 32.
- The pinout of the 10-pin front-panel ribbon (J15007): 3 buttons and a status LED.

The carrier board reads every unknown pin and never drives one. The first powered test then answers most of these in software. See [`hardware/carrier/README.md`](../hardware/carrier/README.md).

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
- **Background crackle:** a faint crackle is audible whenever the amp is unmuted, even with no tone, and stops when muted. That points to noise picked up on the breadboard audio wiring (likely from the ESP32's Wi-Fi), not a fault in the amp.
- The channel map (12 → right, 14 → left) holds with the 36V rail on.
- **Standby:** with the 1k pull-up fitted, the probe pulling 29 low puts the amp in standby (terminals 6.6 V, 30 low); releasing it restores the 36V rail (18.2 V). Note that the amp powers up with the rail on, before the ESP32 boots; a carrier board should default 29 to standby.

The day-by-day tone-test log is kept outside the repo, in `dac-picture/tonetest-2026-12-12.log`.

The full measurement log is in [probe-log.md](probe-log.md).
