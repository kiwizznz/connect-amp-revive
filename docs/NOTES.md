# Header measurements (unpowered unit, our own meter readings)

Pin numbers are as printed on the old CPU board's J15503 socket (`socket-pin-numbers.png`). Pins 1 and 2 are at the mounting-hole end; odd pins are the row nearer the chips.

| Pins | Finding |
|---|---|
| 7, 8 | 5V (tied together on the middle board) |
| 23, 24, 25 | Ground (logic ground, isolated from the chassis) |
| 26, 27, 28 | 3.3V |
| 19 | +14VA |
| 9, 10, 15, 16, 20 | about 1.3k to 5V (likely open-drain control lines) |
| 4 / 5 | 5.83k / 11.42k to 5V |
| 21 | 8.86k to ground |
| 1 & 2, 11 & 13, 29 & 31 | matched pairs to 5V (13.8k, 540k, 111k) |
| 12, 14, 22 | capacitive both ways (audio candidates) |
| 3, 6, 17, 18, 30, 32 | near open |

The amplifier is a Tripath TC2001 class-T controller with analog, single-ended inputs biased around 2.4V. The middle board (DAAG5TH11D0) carries the power-supply controller and the interconnect.

## Mechanics (calipers)

- The old CPU board is 130 mm long and 1.4 mm thick, and mounts component-side down.
- Mounting-hole centre distances: H1-H2 126 mm, H2-H3 71.5 mm, H3-H1 114.6 mm.
- The J15503 socket is 2.0 mm pitch, 32 mm long and 4.2 mm tall.
- The front-panel connector J15007 is 1.25 mm pitch PicoBlade-style, right-angle SMT.
