# Test firmware for the debug board: what it has to do

> **Not written yet.** This is the list it has to meet. The [first power-up](README.md#first-power-up) uses these commands from step 3 on. It isn't the breadboard sketch (`firmware/breadboard-probe`): that one uses other pins and would drive GPIO15 against the ADC's output.

One text command per line, over the DevKit's UART port and its native USB. Every command answers with one line that says what was done or why not.

## Pins and registers

| What | Where |
|---|---|
| IN1-IN10 | GPIO 1, 2, 4, 5, 6, 7, 8, 3, 9, 10 (all ADC1) |
| I2C to U7 | SDA 47, SCL 21, interrupt 48 (pull-ups are on the board), up to 400 kHz |
| DAC mute | GPIO46: high = sound |
| Panel LEDs | red 39, white 40, orange 41, green 42: high = on |
| The DevKit's RGB LED | GPIO38 (GPIO48 on the older v1.0) |
| I2S0, DAC and speaker sense | MCLK 11, BCK 12, data out 13, LRCK 14, data in 15 |
| I2S1, mic | SCK 16, WS 17, SD 18 |
| Hands off | 0, 19, 20, 35, 36, 37, 43, 44, 45 |

U7 (TCA6416A) sits at address 0x20. Outputs and directions wake up as FF.

| Register | Bits |
|---|---|
| 0x02, outputs of port 0 | 0-3 = PL1-PL4 (1 = pull low), 4-7 = DH1-DH4 (1 = drive 5 V) |
| 0x03, outputs of port 1 | 0 = enable for DH1-DH4 (**1 = off**) |
| 0x01, inputs of port 1 | 1 = mute, 2 = volume up, 3 = volume down (0 = pressed), 4 = IN11, 5 = IN12 |
| 0x06, 0x07, directions | 0 = output. 0x06 = 0x00, 0x07 = 0x3E (0xFE if something on J7 drives P16 or P17) |

## Always

1. **At every start, before anything else:** GPIO46 low, GPIO39-42 low, GPIO1-10 inputs without pulls. Never go back to an earlier state by itself.
2. **When U7 answers:** write 0x02 = 0x00, 0x03 = 0x01, 0x06 = 0x00, 0x07 = 0x3E, in that order, and read all four back. Outputs first: the other way round switches PL1-PL4 on for a moment. No answer must not hang or restart the ESP32 (in step 3 there is no U7). Try again every second.
3. **Check those four registers ten times a second.** U7 has its own 3.3 V and can reset alone. If one differs: `safe`, and say so.
4. **Watch J1-2** (IN1) with the pull-down on: about 2.8 V = the amp has its 5 V, 0 V = the amp is off. Start watching only after it has been high for a second, because J3 is still empty in step 5. Low for 50 ms: `safe`, and stay there until the next command.
5. **Trust IN12** (J1-30) only while J1-2 is high, and only after it has been seen low once: its pull-up makes it read high with no cable too.
6. **Never DH1 without JP2.** The amp's 36 V has never been on without its ground link. The firmware can't see JP2, so `rail on` prints a reminder the first time.

## Commands

| Command | For step | What it does |
|---|---|---|
| (start) | 3 | RGB LED one fixed colour; one line with the version, the reason for the last reset and the number of starts |
| `safe` | all | PL1 off, GPIO46 low, tone off, then 0x02 = 0x00 and 0x03 = 0x01. Also runs on any error |
| `pl1`-`pl4` `on`/`off` | 5, 9 | One bit in 0x02. PL2 never together with PL1: J1-5's mute latches (PL1 off for a second clears it) |
| `dh3` `on`/`off`, `dh4`, `dh2` | 5 | On: set the bit in 0x02, then 0x03 = 0x00. Off: clear the bit and leave the enable on, so that the pin is really pulled to 0 V. DH1 only through `rail` |
| `in` | 5-8 | Reads IN1-IN10 three times each (below), IN11, IN12 and the buttons. Prints volts, a word, and what step 8 should show |
| `tone l`/`r`/`both` and a level, `tone off` | 5, 9-11 | 1 kHz sine. Starts at -40 dBFS when no level is given. More than -20 dBFS only with the word `force`. GPIO46 goes high after the clocks run, and low before they stop |
| `mic` | 5 | Prints the level of the left slot |
| `rail on`/`off` | 10 | On: only while muted and with IN12 = 0. DH1 on, wait for IN12 = 1 (0.4 s on the breadboard rig; give up after 2 s with `safe` and "J1-30 stays low"), then 3 s. Off: DH1 low, wait for IN12 = 0, then 0x03 = 0x01 |
| `play`, `mute`, `stop` | 10-12 | `play` = `rail on`, the tone at -40 dBFS on both sides, GPIO46 high, PL1 on. `tone` changes it from there. `mute` = PL1 off, rail stays on. `stop` = PL1 off, 100 ms, GPIO46 low, `rail off` |
| `sense` | 12 | Level of the two speaker channels at 1 kHz in dBFS, and how often they clipped. Throw away the first 200 ms after the clocks start |
| `soak`, `soak play` | 13 | Given on USB, kept in flash, runs once at the next start: ten minutes of Wi-Fi sending in `safe`; `soak play` does the same with the rail on and a tone at -40 dBFS. RGB LED green while the first start still runs, red if it had to start again. Prints the reset reasons at the next USB connection |

With the enable on, all four of DH1-DH4 drive: the ones that are off pull their line to 0 V. J1-31 (DH2) pulled low did nothing on the breadboard rig.

## Reading an amp line

Three readings per input, 5 ms after each change, with the ADC's 12 dB range and its calibration: no pull, the ESP32's pull-down (~45k), its pull-up.

| Reading | Word |
|---|---|
| Pull-down on, still above 1.9 V | driven high |
| Pull-up on, still below 1.6 V | driven low |
| Anything that follows the pull | weak or floating |

The ADC tops out at about 3.1 V, so print "3.1 V or more" there. IN1-IN7, IN9 and IN10 have a 1M pull-up on the board, so an open or floating line rests at about 3 V. IN11 and IN12 go through U7 and are only 0 or 1.

What good boards show (calculated from the parts and the amp's measured values):

| Line | No pull | Pull-down | Pull-up |
|---|---|---|---|
| Open input, or a floating line | about 3 V | 0.1 V | 3.1 V or more |
| Lead to ground | 0 V | 0 V | 1.0 V |
| Lead to 3V3 | 3.1 V or more | 2.3 V | 3.1 V or more |
| Lead from DH3 (on) | 3.1 V or more | 3.1 V or more | 3.1 V or more |
| IN8 open | 3.1 V or more | 0.9 V | 3.1 V or more |
| J1-2 | 3.1 V or more | 2.8 V | 3.1 V or more |
| J1-6, muted | 0.14 V | 0.1 V | 1.1 V |
| J1-6, playing | about 3 V | 2.1 V | 3.1 V or more |
| J1-11, J1-13, standby | 1.2 V | 0.1 V | 3.1 V |
| J1-11, J1-13, rail on | 2.3 V | 0.3 V | 3.1 V or more |
| J1-21 (IN8) | 0.27 V | 0.17 V | 1.4 V |

J1-3 and J1-32 float in standby. J1-17, 18 and 22 haven't been measured in standby: write them down.

## I2S

- I2S0 is one full-duplex port and the master: 48 kHz, Philips format, 32-bit slots, MCLK = 256 fs = 12.288 MHz. The ADC doesn't accept 16-bit slots.
- I2S1 is a master too, 32-bit slots, left slot for the mic.

## In ESPHome

The same rules hold there. `tca9555` needs `address: 0x20` (its default is 0x21), the DH enable needs `inverted: true`, and every switch `restore_mode: ALWAYS_OFF`. `full_duplex: true` on `i2s_audio` exists from 2026.11 on and wants the same sample rate, bits and MCLK multiple for speaker and microphone.
