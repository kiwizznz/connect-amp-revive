# Probe log (unpowered unit)

All readings were taken with the unit unplugged from mains, on a UNI-T UT61E meter. Pin numbers follow [pin-map.md](pin-map.md).

**A lesson learned:** beep and Ω readings on supply pins are unreliable, because the meter is charging the board's capacitors. Use Ω on signal pins only, and cross-check any rail claim.

## 5 Dec: whole unit assembled, header pins vs ground and 5V

- **Beep to ground pad:** 23, 24, 25.
- **Beep to 3.3V pad:** 26, 27, 28.
- **Beep to 5V pad:** 8 (7 = 0 Ω to 8).
- **Beep to +14VA pad:** 19.
- **Ω to 5V:**
  - 1 and 2: 13.8 k
  - 3: 36 M
  - 4: 5.83 k
  - 5: 11.42 k
  - 6: 16.7 M
  - 9, 10, 15, 16, 20: 1.3 k
  - 11 and 13: 540 k
  - 17 and 18: 35 M
  - 29 and 31: 111 k
  - 30: 1.18 M
  - 32: 27 M
- **Ω to ground:** everything climbs (capacitors), except 21 = 8.86 k.

## 7 Dec: middle board on its own

- 32-pin *n* beeps to 36-pin *37 − n* for every pass-through pin.
- 12 and 14 go through two blue film caps to 36-pin 25 and 23. **Audio confirmed.**
- 3, 29, 30, 31 and 32 reach no 36-pin joint. They go into the power-supply circuit.
- 9, 10, 15, 16, 19 and 20 are all joined. Pin 19 beeps to +14VA, so we first labelled the whole group +14V. **That turned out to be wrong** (see check 22).

## 8 Dec: old CPU board

| Check | Probe points | Result | Meaning |
|---|---|---|---|
| 16 | Two of the four PNP collectors (T1, T2) → every socket pin | open | The four PNPs drive something local, probably the front-panel LED |
| 17 | 74LVC06 pin 2 (1Y) → socket | beeps to **4** | Pin 4 is a CPU open-drain output |
| 18 | 74LVC06 pin 4 (2Y) → socket | beeps to **5** | Pin 5 is a CPU open-drain output |
| 19–21 | 74LVC06 pins 6, 8, 10, 12 → socket | none | Gates 3–6 drive local signals |
| 21 | 74LVC06 pin 9 (4A), pin 11 (5A) | beep to **1** and **6** | Pins 1 and 6 are status inputs, buffered by the 74LVC06 |
| 22 | socket 9 → socket 23, Ω | **0.10 Ω** | 9, 10, 15, 16, 20 are **ground**, not +14V |
| 23 | socket 19 → 23 | ~100 MΩ and climbing | 19 is a real supply (+14VA) |

## 8 Dec: middle and amp boards

| Check | Probe points | Result | Meaning |
|---|---|---|---|
| 24 | MC34067 pin 9 (Enable) → 32-pin 29 / 31 / 30 / 3 / 32 | 114.8 k / 114.5 k / 2.0 M / 39.5 M / open | 29 and 31 each drive Enable through a transistor: 36V enable and PSU reset |
| 25 | TC2001 pin 24 (MUTE) → 32-pin 4 / 5 (via J16003 33/32) | ~20.8 MΩ each | Neither is wired straight to MUTE; there's a stage in between |
