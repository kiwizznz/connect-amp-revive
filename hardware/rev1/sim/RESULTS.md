# Rev 1 pre-order simulations (ngspice 42), 2026-12-05

Models: generic public parameter sets for 1N4148, 2N7002, AO3401A, SS14 and the mux clamp diodes. The TLV62569 was checked as its power stage only, because TI's model is a PSpice model that ngspice can't run.

## Pin-driver cell (cell.cir): pull-low 2N7002 + 100R, pull-high AO3401A + 2.2k + 1N4148, readback 1M -> mux -> 82k
| Load on pin | Idle | Pull-low | Pull-high | Both (fault) | Readback reads |
|---|---|---|---|---|---|
| 1.3k to 5V | 4.99V | 0.37V (3.6 mA) | 4.99V | 0.54V | correct (0.378V at ADC = 4.99V) |
| 8.8k to GND | 0V | 0V | 3.56V | 0.20V | correct |
| stiff 14V (100R source) | 14.0V | 7.1V, 69 mA | 14.0V (diode blocks) | 7.1V | correct (1.06V at ADC) |
| open | 0V | 0V | 4.65V | 0.20V | correct |

- Nothing exceeds a transistor or diode rating. The 1N4148 sees 9V reverse at most, and the clamp current into 3.3V is 10 uA from a 14V pin.
- RISK: pulling down a stiff supply puts 0.25W (5V rail) or 0.47W (14V) into the 0603 100R, which is rated 0.1W. Firmware rule: before pulling a pin low, read it; while pulling, re-read it. If it stays above about 1V, release within 50 ms. (Pin 19, the 14V pin, has no driver; it is readback only.)

## Audio path (audio.cir), assuming the amp input is 10k biased to 2.4V
- At 1 kHz: -2.2 dB loss through 470R/2.2k into 10k. Response is flat to 20 kHz (-0.1 dB more). Bass is -2.7 dB at 20 Hz relative to 1 kHz.
- At full DAC scale (2.1 Vrms) the 3.3V mux clips: THD 8.5%. At -12 dB, THD < 0.001%. Firmware must cap the digital level at -12 dB, as already planned.
- Clamp current at full scale is limited by 470R to about 1.5 mA, so nothing is damaged.

## 3.3V buck (buck2.cir + hand calculation)
- 4.5V in, 3.33V out, 1.5 MHz, 2.2uH, 2x22uF (derated to about 24uF total).
- Inductor ripple is 0.26 A pp, so the peak is 1.63 A at a 1.5 A load. That is under the inductor's 3.2 A saturation and the chip's current limit.
- Calculated output ripple is about 2 mV pp. The open-loop sim adds LC ringing that TI's internal loop damps.
- Real board load is about 0.6 A peak (ESP32 Wi-Fi bursts), well inside the 2 A rating.
