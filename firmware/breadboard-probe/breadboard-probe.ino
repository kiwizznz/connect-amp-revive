// breadboard-probe.ino: map the unknown pins of the Connect:Amp 32-pin interconnect (J1)
// from a breadboard rig. See hardware/breadboard/README.md for the wiring.
//
// Arduino IDE, board package "esp32" by Espressif, version 3.x.
// Works on an ESP32-S3 DevKitC-1 or a classic ESP32 DevKitC (WROOM-32); the pin table
// is picked automatically. Serial Monitor at 115200 baud, line ending "Newline".
//
// Commands (type then Enter):
//   s          snapshot: every input pin's level, strong/weak, and voltage where the pin has an ADC
//   w          watch on/off: print every input change with a timestamp (on at start)
//   p4 p5 p29 p31   pull that J1 control pin LOW for 3 seconds, then let it go
//   h4 h5 h29 h31   hold that J1 control pin LOW until you type r
//   r          release all control pins (back to the safe state)
//   tl tr tb   play a quiet 440 Hz tone on the left, right or both DAC outputs
//   t0         stop the tone
//
// Safe state = every control transistor OFF = exactly as if the old CPU board were unplugged.
// The amp board's own pull-ups then hold pins 4 and 5 high.

#include <ESP_I2S.h>
#include <math.h>

struct InPin  { uint8_t j1; int8_t gpio; bool pulls; bool adc; };
struct OutPin { uint8_t j1; int8_t gpio; };

#if CONFIG_IDF_TARGET_ESP32S3
// ESP32-S3 DevKitC-1 (same GPIOs as the carrier board design)
const OutPin OUTS[] = { {4, 4}, {5, 5}, {29, 6}, {31, 7} };
const InPin  INS[]  = {
  {1, 8, true, true},   {2, 9, true, true},   {3, 10, true, true},  {6, 11, true, true},
  {11, 12, true, true}, {13, 13, true, true}, {17, 14, true, true}, {18, 18, true, true},
  {21, 21, true, false},{22, 1, true, true},   {30, 2, true, true},  {32, 3, true, true},
};
const int I2S_BCK = 15, I2S_LRCK = 16, I2S_DIN = 17;
const char *BOARD = "ESP32-S3";
#elif CONFIG_IDF_TARGET_ESP32
// Classic ESP32 DevKitC (WROOM-32). GPIO34-39 are input-only and have no internal pulls.
const OutPin OUTS[] = { {4, 32}, {5, 33}, {29, 21}, {31, 23} };
const InPin  INS[]  = {
  {1, 34, false, true}, {2, 35, false, true}, {3, 36, false, true}, {6, 39, false, true},
  {11, 4, true, true},  {13, 13, true, true}, {17, 14, true, true}, {18, 27, true, true},
  {21, 16, true, false},{22, 17, true, false},{30, 18, true, false},{32, 19, true, false},
};
const int I2S_BCK = 26, I2S_LRCK = 25, I2S_DIN = 22;
const char *BOARD = "ESP32 (classic)";
#else
#error "This sketch supports ESP32-S3 and classic ESP32 only"
#endif

const int N_OUT = sizeof(OUTS) / sizeof(OUTS[0]);
const int N_IN  = sizeof(INS) / sizeof(INS[0]);

I2SClass i2s;
bool watching = true;
int lastLevel[N_IN];
bool outOn[N_OUT];            // true = that control transistor is on (J1 pin pulled low)
char toneMode = '0';          // '0' off, 'l', 'r', 'b'
uint32_t releaseAt = 0;       // millis() when a timed pull ends (0 = none)
String line;

void releaseAll() {
  for (int i = 0; i < N_OUT; i++) { digitalWrite(OUTS[i].gpio, LOW); outOn[i] = false; }  // transistor off
  releaseAt = 0;
}

int findOut(int j1) {
  for (int i = 0; i < N_OUT; i++) if (OUTS[i].j1 == j1) return i;
  return -1;
}

// Strong or weak? Try the internal pull-down, then the pull-up. A pin that follows the
// internal pull is floating or only weakly pulled (about 100k or more, through the 22k
// series resistor). A pin that keeps its level is actively driven or strongly pulled.
const char *strength(const InPin &p, int &level) {
  level = digitalRead(p.gpio);
  if (!p.pulls) return "n/a ";
  pinMode(p.gpio, INPUT_PULLDOWN); delay(5); int lo = digitalRead(p.gpio);
  pinMode(p.gpio, INPUT_PULLUP);   delay(5); int hi = digitalRead(p.gpio);
  pinMode(p.gpio, INPUT);          delay(5);
  level = digitalRead(p.gpio);
  if (lo == hi) return "strong";
  return "weak  ";
}

void snapshot() {
  Serial.println();
  Serial.println("J1 pin  GPIO  level  drive   voltage at GPIO");
  for (int i = 0; i < N_IN; i++) {
    int level;
    const char *s = strength(INS[i], level);
    Serial.printf("  %2d     %2d     %s    %s  ", INS[i].j1, INS[i].gpio, level ? "HIGH" : "low ", s);
    if (INS[i].adc) {
      uint32_t mv = analogReadMilliVolts(INS[i].gpio);
      if (mv > 3000) Serial.printf("%4lu mV (3 V or more: clamped)\n", (unsigned long)mv);
      else Serial.printf("%4lu mV\n", (unsigned long)mv);
    } else {
      Serial.println("(no ADC on this GPIO)");
    }
    lastLevel[i] = level;
  }
  Serial.print("Control transistors ON: ");
  bool any = false;
  for (int i = 0; i < N_OUT; i++) if (outOn[i]) { Serial.printf("J1-%d ", OUTS[i].j1); any = true; }
  Serial.println(any ? "" : "none (safe state)");
}

void watchInputs() {
  for (int i = 0; i < N_IN; i++) {
    int v = digitalRead(INS[i].gpio);
    if (v != lastLevel[i]) {
      Serial.printf("[%8lu ms] J1-%d changed to %s\n", (unsigned long)millis(), INS[i].j1, v ? "HIGH" : "low");
      lastLevel[i] = v;
    }
  }
}

// Quiet 440 Hz tone, about -20 dBFS: the PCM5102 is louder than the old DAC.
void pumpTone() {
  static float phase = 0;
  static int16_t buf[256 * 2];
  if (toneMode == '0') return;
  const float step = 2.0f * (float)M_PI * 440.0f / 44100.0f;
  for (int i = 0; i < 256; i++) {
    int16_t s = (int16_t)(3277.0f * sinf(phase));      // 3277 = 10% of full scale
    phase += step; if (phase > 2.0f * (float)M_PI) phase -= 2.0f * (float)M_PI;
    buf[2 * i]     = (toneMode == 'l' || toneMode == 'b') ? s : 0;
    buf[2 * i + 1] = (toneMode == 'r' || toneMode == 'b') ? s : 0;
  }
  i2s.write((const uint8_t *)buf, sizeof(buf));
}

void command(String c) {
  c.trim(); c.toLowerCase();
  if (c.length() == 0) return;
  char k = c.charAt(0);
  if (c == "s") { snapshot(); return; }
  if (c == "w") { watching = !watching; Serial.printf("watch %s\n", watching ? "on" : "off"); return; }
  if (c == "r") { releaseAll(); Serial.println("All control pins released (safe state)."); return; }
  if (k == 't' && c.length() == 2 && strchr("lrb0", c.charAt(1))) {
    toneMode = c.charAt(1);
    if (toneMode == '0') {                          // flush silence so the DMA doesn't loop the tone
      static const int16_t zeros[256 * 2] = {0};
      for (int i = 0; i < 8; i++) i2s.write((const uint8_t *)zeros, sizeof(zeros));
    }
    Serial.printf("tone: %s\n", toneMode == '0' ? "off" : toneMode == 'l' ? "left" : toneMode == 'r' ? "right" : "both");
    return;
  }
  if ((k == 'p' || k == 'h') && c.length() > 1) {
    int idx = findOut(c.substring(1).toInt());
    if (idx < 0) { Serial.println("Control pins are 4, 5, 29 and 31."); return; }
    releaseAll();                                   // only ever one control pin at a time
    digitalWrite(OUTS[idx].gpio, HIGH);             // transistor on = J1 pin pulled low
    outOn[idx] = true;
    Serial.printf("[%8lu ms] J1-%d pulled LOW%s\n", (unsigned long)millis(), OUTS[idx].j1,
                  k == 'p' ? " for 3 s" : " (type r to release)");
    if (k == 'p') releaseAt = millis() + 3000;
    return;
  }
  Serial.println("Commands: s, w, p4/p5/p29/p31, h4/h5/h29/h31, r, tl/tr/tb/t0");
}

void setup() {
  for (int i = 0; i < N_OUT; i++) { pinMode(OUTS[i].gpio, OUTPUT); digitalWrite(OUTS[i].gpio, LOW); outOn[i] = false; }
  for (int i = 0; i < N_IN; i++) pinMode(INS[i].gpio, INPUT);
  Serial.begin(115200);
  delay(1500);
  Serial.printf("\nbreadboard-probe on %s. All control pins released (safe state).\n", BOARD);

  i2s.setPins(I2S_BCK, I2S_LRCK, I2S_DIN);
  if (!i2s.begin(I2S_MODE_STD, 44100, I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_STEREO))
    Serial.println("I2S did not start (the DAC is optional for mapping).");

  snapshot();
  Serial.println("Type s for a snapshot, p4 to pull J1 pin 4 low for 3 s, r to release everything.");
}

void loop() {
  while (Serial.available()) {
    char ch = Serial.read();
    if (ch == '\n' || ch == '\r') { command(line); line = ""; }
    else if (line.length() < 16) line += ch;
  }
  if (releaseAt && (int32_t)(millis() - releaseAt) >= 0) {
    releaseAll();
    Serial.printf("[%8lu ms] released\n", (unsigned long)millis());
  }
  if (watching) watchInputs();
  pumpTone();
  if (toneMode == '0') delay(2);
}
