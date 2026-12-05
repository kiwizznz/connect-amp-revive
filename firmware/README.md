# Explorer firmware (to come)

ESP32-S3 firmware that drives the rev 1 explorer board to map the header.

Safety rules from the simulations (see `hardware/rev1/sim/RESULTS.md`):
- **Pull-low:** read a pin before pulling it low, then keep reading it while pulling. If it stays above about 1V, release it within 50 ms, because the 100R 0603 resistor overheats against a stiff supply rail.
- **Audio level:** cap the DAC's digital level at -12 dB. The 3.3V audio multiplexers clip above that.
- **Power-up:** release `EXP_RESET_N` only after the expanders have been configured. Every switch is off at power-up.
