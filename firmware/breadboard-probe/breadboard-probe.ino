// breadboard-probe.ino: map the unknown pins of the Connect:Amp 32-pin interconnect (J1)
// from a breadboard rig. See hardware/breadboard/README.md for the wiring.
//
// Arduino IDE or arduino-cli, board package "esp32" by Espressif, version 3.x.
// Works on an ESP32-S3 DevKitC-1 or a classic ESP32 DevKitC (WROOM-32); the pin table
// is picked automatically. No extra libraries.
//
// Two ways to drive it:
//   USB serial  115200 baud, line ending "Newline"
//   Wi-Fi       the board joins your home network and answers at http://amp-probe.local/
//               (or its IP address, printed on serial at start):
//                 /cmd?c=s        run a command, plain-text reply
//                 /log            watch events (input changes) since start, plain text
//                 /log?since=N    only events after number N
//                 /update         upload a new firmware .bin (over the air)
//
// Wi-Fi setup: on first start (or if your network can't be reached for 20 s, or if you
// hold BOOT while pressing EN) the board makes its own network "amp-probe-setup"
// (password "ampprobe"). Join it from a phone, open http://192.168.4.1/, pick your
// network, type its password and press Save. The board stores it and restarts.
// The password stays on the board; it is never printed.
//
// Commands:
//   s          snapshot: every input pin's level, strong/weak, and voltage where the pin has an ADC
//   w          watch on/off: log every input change with a timestamp (on at start)
//   p4 p5 p29 p31   pull that J1 control pin LOW for 3 seconds, then let it go
//   h4 h5 h29 h31   hold that J1 control pin LOW until r (auto-release after 60 s)
//   r          release all control pins (back to the safe state)
//   c4 c5 c29 c31   combine: pull that pin LOW as well, keeping the others (auto-release after 120 s)
//   u4 u5 u29 u31   un-pull just that pin
//   d21 (any input pin with a normal GPIO)  drive that input GPIO HIGH, i.e. 3.3 V through the
//              pin's 20-22k series resistor into J1 (auto-release after 120 s)
//   x21        stop driving it (back to a plain input); r also stops every drive
//   tl tr tb   play a quiet 440 Hz tone on the left, right or both DAC outputs
//   v-40       tone level in dBFS, -60 to -10 (start: -40, about 20 mV at the DAC output)
//   t0         stop the tone
//   f          raw flip count per input pin since start (spots floating or busy pins)
//   q          I2C scan on J1-11 and J1-13 (bit-banged, about 5 kHz, through the 20-22k series
//              resistors with the ESP32's internal pull-ups). Tries both ways round (SDA on 11
//              and on 13), lists every address that answers, and reads a temperature from any
//              LM75-style sensor at 0x48-0x4F. Never drives either line HIGH, only low or released.
//   i          info: board, IP address, Wi-Fi signal, uptime
//   wifi-reset forget the stored Wi-Fi network and restart into setup
//
// Safe state = every control transistor OFF = exactly as if the old CPU board were unplugged.
// The amp board's own pull-ups then hold pins 4 and 5 high.

#include <ESP_I2S.h>
#include <WiFi.h>
#include <WebServer.h>
#include <ESPmDNS.h>
#include <Preferences.h>
#include <Update.h>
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
// Only ADC1 pins report voltages: ADC2 (GPIO4, 13, 14, 27...) can't be read while Wi-Fi is on.
const OutPin OUTS[] = { {4, 32}, {5, 33}, {29, 21}, {31, 23} };
const InPin  INS[]  = {
  {1, 34, false, true}, {2, 35, false, true}, {3, 36, false, true}, {6, 39, false, true},
  {11, 4, true, false}, {13, 13, true, false},{17, 14, true, false},{18, 27, true, false},
  {21, 16, true, false},{22, 17, true, false},{30, 18, true, false},{32, 19, true, false},
};
const int I2S_BCK = 26, I2S_LRCK = 25, I2S_DIN = 22;
const char *BOARD = "ESP32 (classic)";
#else
#error "This sketch supports ESP32-S3 and classic ESP32 only"
#endif

const int N_OUT = sizeof(OUTS) / sizeof(OUTS[0]);
const int N_IN  = sizeof(INS) / sizeof(INS[0]);
const int BOOT_BUTTON = 0;
const char *HOSTNAME = "amp-probe";
const char *SETUP_SSID = "amp-probe-setup";
const char *SETUP_PASS = "ampprobe";
const uint32_t HOLD_LIMIT_MS = 60000;

I2SClass i2s;
WebServer web(80);
Preferences prefs;
bool setupMode = false;
bool watching = true;
int lastLevel[N_IN];
const uint32_t DEBOUNCE_MS = 30;
int candLevel[N_IN];
uint32_t candSince[N_IN];
uint32_t flips[N_IN];
bool outOn[N_OUT];            // true = that control transistor is on (J1 pin pulled low)
bool drvOn[N_IN];             // true = that input GPIO is being driven HIGH by the probe (d command)
uint32_t drvReleaseAt = 0;    // millis() when the drives end (0 = none)
float toneAmp = 327.7f;       // -40 dBFS
char toneMode = '0';          // '0' off, 'l', 'r', 'b'
uint32_t releaseAt = 0;       // millis() when a pull ends (0 = none)
String line;
void i2cScan();

// ---- output: everything goes to serial, and to a reply buffer while a web command runs ----
String *capture = nullptr;
void out(const char *fmt, ...) {
  char b[200];
  va_list ap; va_start(ap, fmt); vsnprintf(b, sizeof(b), fmt, ap); va_end(ap);
  Serial.print(b);
  if (capture) *capture += b;
}

// ---- event log for watch mode, readable over Wi-Fi ----
const int LOG_N = 200;
String logLine[LOG_N];
uint32_t logCount = 0;        // total events ever; event k is in logLine[k % LOG_N]
void event(const char *fmt, ...) {
  char b[120];
  va_list ap; va_start(ap, fmt); vsnprintf(b, sizeof(b), fmt, ap); va_end(ap);
  Serial.print(b);
  logLine[logCount % LOG_N] = b;
  logCount++;
}

void releaseDrives() {
  for (int i = 0; i < N_IN; i++) if (drvOn[i]) { pinMode(INS[i].gpio, INPUT); drvOn[i] = false; }
  drvReleaseAt = 0;
}

void releaseAll() {
  for (int i = 0; i < N_OUT; i++) { digitalWrite(OUTS[i].gpio, LOW); outOn[i] = false; }  // transistor off
  releaseAt = 0;
  releaseDrives();
}

int findIn(int j1) {
  for (int i = 0; i < N_IN; i++) if (INS[i].j1 == j1) return i;
  return -1;
}

int findOut(int j1) {
  for (int i = 0; i < N_OUT; i++) if (OUTS[i].j1 == j1) return i;
  return -1;
}

// Strong or weak? Try the internal pull-down, then the pull-up. A pin that follows the
// internal pull is floating or only weakly pulled (about 100k or more, through the 20-22k
// series resistor). A pin that keeps its level is actively driven or strongly pulled.
const char *strength(const InPin &p, int &level) {
  pinMode(p.gpio, INPUT); delay(2);               // an earlier analog read leaves the pin in ADC mode
  level = digitalRead(p.gpio);
  if (!p.pulls) return "n/a   ";
  pinMode(p.gpio, INPUT_PULLDOWN); delay(5); int lo = digitalRead(p.gpio);
  pinMode(p.gpio, INPUT_PULLUP);   delay(5); int hi = digitalRead(p.gpio);
  pinMode(p.gpio, INPUT);          delay(5);
  level = digitalRead(p.gpio);
  if (lo == hi) return "strong";
  return "weak  ";
}

void snapshot() {
  out("\nJ1 pin  GPIO  level  drive   voltage at GPIO\n");
  for (int i = 0; i < N_IN; i++) {
    if (drvOn[i]) { out("  %2d     %2d     DRIVEN HIGH by the probe (x%d to stop)\n", INS[i].j1, INS[i].gpio, INS[i].j1); continue; }
    int level;
    const char *s = strength(INS[i], level);
    out("  %2d     %2d     %s    %s  ", INS[i].j1, INS[i].gpio, level ? "HIGH" : "low ", s);
    if (INS[i].adc) {
      uint32_t mv = analogReadMilliVolts(INS[i].gpio);
      pinMode(INS[i].gpio, INPUT);                  // back to digital for the watch loop
      out(mv > 3000 ? "%4lu mV (3 V or more: clamped)\n" : "%4lu mV\n", (unsigned long)mv);
    } else {
      out("(no voltage reading on this GPIO)\n");
    }
    lastLevel[i] = level; candLevel[i] = level; candSince[i] = millis();
  }
  out("Control transistors ON: ");
  bool any = false;
  for (int i = 0; i < N_OUT; i++) if (outOn[i]) { out("J1-%d ", OUTS[i].j1); any = true; }
  for (int i = 0; i < N_IN; i++) if (drvOn[i]) { out("(input J1-%d driven HIGH) ", INS[i].j1); any = true; }
  out(any ? "\n" : "none (safe state)\n");
}

// Only log a change once the new level has held for DEBOUNCE_MS, so a floating pin
// picking up mains hum doesn't flood the log. Each pin's flip count is kept as well.

void watchInputs() {
  uint32_t now = millis();
  for (int i = 0; i < N_IN; i++) {
    if (drvOn[i]) continue;
    int v = digitalRead(INS[i].gpio);
    if (v != candLevel[i]) { candLevel[i] = v; candSince[i] = now; flips[i]++; continue; }
    if (v != lastLevel[i] && now - candSince[i] >= DEBOUNCE_MS) {
      event("[%8lu ms] J1-%d changed to %s\n", (unsigned long)now, INS[i].j1, v ? "HIGH" : "low");
      lastLevel[i] = v;
    }
  }
}

void flipReport() {
  out("Raw flips per pin since start (high count = floating or a busy signal):\n");
  for (int i = 0; i < N_IN; i++) out("  J1-%-2d %lu\n", INS[i].j1, (unsigned long)flips[i]);
}

// Quiet 440 Hz tone, -40 dBFS by default (v command changes it).
void pumpTone() {
  static float phase = 0;
  static int16_t buf[256 * 2];
  if (toneMode == '0') return;
  const float step = 2.0f * (float)M_PI * 440.0f / 44100.0f;
  for (int i = 0; i < 256; i++) {
    int16_t s = (int16_t)(toneAmp * sinf(phase));
    phase += step; if (phase > 2.0f * (float)M_PI) phase -= 2.0f * (float)M_PI;
    buf[2 * i]     = (toneMode == 'l' || toneMode == 'b') ? s : 0;
    buf[2 * i + 1] = (toneMode == 'r' || toneMode == 'b') ? s : 0;
  }
  i2s.write((const uint8_t *)buf, sizeof(buf));
}

void info() {
  out("%s, firmware built %s %s\n", BOARD, __DATE__, __TIME__);
  if (setupMode) out("Wi-Fi: setup mode, network \"%s\", http://192.168.4.1/\n", SETUP_SSID);
  else if (WiFi.status() == WL_CONNECTED)
    out("Wi-Fi: connected, IP %s, http://%s.local/, signal %d dBm\n",
        WiFi.localIP().toString().c_str(), HOSTNAME, WiFi.RSSI());
  else out("Wi-Fi: not connected\n");
  out("Uptime %lu s, %lu watch events logged\n", (unsigned long)(millis() / 1000), (unsigned long)logCount);
}

void command(String c) {
  c.trim(); c.toLowerCase();
  if (c.length() == 0) return;
  char k = c.charAt(0);
  if (c == "s") { snapshot(); return; }
  if (c == "i") { info(); return; }
  if (c == "f") { flipReport(); return; }
  if (c == "w") { watching = !watching; out("watch %s\n", watching ? "on" : "off"); return; }
  if (c == "q") { i2cScan(); return; }
  if (c == "r") { releaseAll(); out("All control pins released (safe state).\n"); return; }
  if (c == "wifi-reset") {
    prefs.begin("wifi", false); prefs.clear(); prefs.end();
    out("Wi-Fi network forgotten. Restarting into setup mode.\n");
    releaseAll(); delay(500); ESP.restart();
  }
  if (k == 't' && c.length() == 2 && strchr("lrb0", c.charAt(1))) {
    toneMode = c.charAt(1);
    if (toneMode == '0') {                          // flush silence so the DMA doesn't loop the tone
      static const int16_t zeros[256 * 2] = {0};
      for (int i = 0; i < 8; i++) i2s.write((const uint8_t *)zeros, sizeof(zeros));
    }
    out("tone: %s\n", toneMode == '0' ? "off" : toneMode == 'l' ? "left" : toneMode == 'r' ? "right" : "both");
    return;
  }
  if (k == 'v' && c.length() > 1) {
    float db = c.substring(1).toFloat();
    if (db < -60) db = -60;
    if (db > -10) db = -10;                         // never louder than -10 dBFS
    toneAmp = 32767.0f * powf(10.0f, db / 20.0f);
    out("tone level %.0f dBFS\n", db);
    return;
  }
  if ((k == 'c' || k == 'u') && c.length() > 1) {
    int idx = findOut(c.substring(1).toInt());
    if (idx < 0) { out("Control pins are 4, 5, 29 and 31.\n"); return; }
    digitalWrite(OUTS[idx].gpio, k == 'c' ? HIGH : LOW);
    outOn[idx] = (k == 'c');
    bool any = false;
    for (int i = 0; i < N_OUT; i++) any |= outOn[i];
    releaseAt = any ? millis() + 2 * HOLD_LIMIT_MS : 0;
    event("[%8lu ms] J1-%d %s\n", (unsigned long)millis(), OUTS[idx].j1,
          k == 'c' ? "pulled LOW (combined; r releases all, auto-release after 120 s)" : "released");
    if (capture) *capture += logLine[(logCount - 1) % LOG_N];
    return;
  }
  if ((k == 'd' || k == 'x') && c.length() > 1) {
    int idx = findIn(c.substring(1).toInt());
    if (idx < 0 || !INS[idx].pulls) { out("d/x work on input pins with a normal GPIO: 11, 13, 17, 18, 21, 22, 30, 32.\n"); return; }
    if (k == 'd') { pinMode(INS[idx].gpio, OUTPUT); digitalWrite(INS[idx].gpio, HIGH); drvOn[idx] = true; }
    else          { pinMode(INS[idx].gpio, INPUT); drvOn[idx] = false; }
    bool any = false;
    for (int i = 0; i < N_IN; i++) any |= drvOn[i];
    drvReleaseAt = any ? millis() + 2 * HOLD_LIMIT_MS : 0;
    event("[%8lu ms] J1-%d %s\n", (unsigned long)millis(), INS[idx].j1,
          k == 'd' ? "driven HIGH by the probe (x or r stops it, auto-stop after 120 s)" : "no longer driven (input again)");
    if (capture) *capture += logLine[(logCount - 1) % LOG_N];
    return;
  }
  if ((k == 'p' || k == 'h') && c.length() > 1) {
    int idx = findOut(c.substring(1).toInt());
    if (idx < 0) { out("Control pins are 4, 5, 29 and 31.\n"); return; }
    releaseAll();                                   // only ever one control pin at a time
    digitalWrite(OUTS[idx].gpio, HIGH);             // transistor on = J1 pin pulled low
    outOn[idx] = true;
    releaseAt = millis() + (k == 'p' ? 3000 : HOLD_LIMIT_MS);
    event("[%8lu ms] J1-%d pulled LOW%s\n", (unsigned long)millis(), OUTS[idx].j1,
          k == 'p' ? " for 3 s" : " (r to release, auto-release after 60 s)");
    if (capture) *capture += logLine[(logCount - 1) % LOG_N];
    return;
  }
  out("Commands: s, i, f, w, p4/p5/p29/p31, h4/h5/h29/h31, c4.., u4.., d21.., x21.., q, r, tl/tr/tb/t0, v-40, wifi-reset\n");
}


// ---- I2C scan on two input pins (open-drain emulation: drive LOW, or release to the pull-up) ----
// The lines reach J1 through 20-22k, so a device pulling low shows about 1 V at the GPIO with the
// internal ~45k pull-up. The ESP32 reads that as LOW in practice; if every address "answers",
// the reading is not trustworthy and the scan says so.
int i2cSda, i2cScl;
const int I2C_HALF_US = 100;
void lineLow(int g)  { pinMode(g, OUTPUT); digitalWrite(g, LOW); }
void lineRel(int g)  { pinMode(g, INPUT_PULLUP); }
bool sclHigh() {                                     // release SCL, allow clock stretching up to 2 ms
  lineRel(i2cScl);
  uint32_t t = micros();
  while (!digitalRead(i2cScl)) { if (micros() - t > 2000) return false; }
  delayMicroseconds(I2C_HALF_US);
  return true;
}
void i2cStart() { lineRel(i2cSda); sclHigh(); lineLow(i2cSda); delayMicroseconds(I2C_HALF_US); lineLow(i2cScl); delayMicroseconds(I2C_HALF_US); }
void i2cStop()  { lineLow(i2cSda); delayMicroseconds(I2C_HALF_US); sclHigh(); lineRel(i2cSda); delayMicroseconds(I2C_HALF_US); }
bool i2cWrite(uint8_t b) {                           // true = ACK
  for (int i = 7; i >= 0; i--) {
    if (b & (1 << i)) lineRel(i2cSda); else lineLow(i2cSda);
    delayMicroseconds(I2C_HALF_US); sclHigh(); lineLow(i2cScl);
  }
  lineRel(i2cSda); delayMicroseconds(I2C_HALF_US);
  sclHigh();
  bool ack = !digitalRead(i2cSda);
  lineLow(i2cScl); delayMicroseconds(I2C_HALF_US);
  return ack;
}
uint8_t i2cRead(bool ack) {
  uint8_t b = 0;
  lineRel(i2cSda);
  for (int i = 7; i >= 0; i--) {
    delayMicroseconds(I2C_HALF_US); sclHigh();
    if (digitalRead(i2cSda)) b |= (1 << i);
    lineLow(i2cScl);
  }
  if (ack) lineLow(i2cSda); else lineRel(i2cSda);
  delayMicroseconds(I2C_HALF_US); sclHigh(); lineLow(i2cScl); lineRel(i2cSda);
  return b;
}
void i2cScanOne(int sdaJ1, int sclJ1) {
  int a = findIn(sdaJ1), b = findIn(sclJ1);
  i2cSda = INS[a].gpio; i2cScl = INS[b].gpio;
  out("\nSDA = J1-%d, SCL = J1-%d\n", sdaJ1, sclJ1);
  lineRel(i2cSda); lineRel(i2cScl); delay(5);
  int ids = digitalRead(i2cSda), idc = digitalRead(i2cScl);
  out("  idle with pull-ups: SDA %s, SCL %s\n", ids ? "HIGH" : "LOW", idc ? "HIGH" : "LOW");
  if (!ids || !idc) { out("  a line is held low, so no I2C bus can work this way round. Skipped.\n"); }
  else {
    int found[120], nf = 0; bool stuck = false;
    for (int ad = 0x08; ad <= 0x77; ad++) {
      i2cStart();
      bool ack = i2cWrite(ad << 1);
      i2cStop();
      if (!digitalRead(i2cScl)) { stuck = true; break; }
      if (ack && nf < 120) found[nf++] = ad;
      delayMicroseconds(300);
    }
    if (stuck) out("  SCL stuck low during the scan (something holds the clock). Stopped.\n");
    else if (nf == 0) out("  no address answered.\n");
    else if (nf > 30) out("  %d addresses 'answered': the reading is not trustworthy (the low level through 20k is too weak).\n", nf);
    else {
      out("  answered:");
      for (int i = 0; i < nf; i++) out(" 0x%02X", found[i]);
      out("\n");
      for (int i = 0; i < nf; i++) if (found[i] >= 0x48 && found[i] <= 0x4F) {
        i2cStart(); bool ok = i2cWrite(found[i] << 1) && i2cWrite(0x00);   // pointer = temperature
        i2cStart(); ok = ok && i2cWrite((found[i] << 1) | 1);
        uint8_t hi = ok ? i2cRead(true) : 0, lo = ok ? i2cRead(false) : 0;
        i2cStop();
        if (ok) out("  0x%02X temperature register: %02X %02X = %.1f C (if it is an LM75-style sensor)\n",
                    found[i], hi, lo, ((int16_t)((hi << 8) | lo) >> 7) * 0.5f);
        else    out("  0x%02X did not answer the temperature read.\n", found[i]);
      }
    }
  }
  lineRel(i2cSda); lineRel(i2cScl); delay(2);
  pinMode(i2cSda, INPUT); pinMode(i2cScl, INPUT);      // back to plain inputs
}
void i2cScan() {
  int a = findIn(11), b = findIn(13);
  if (a < 0 || b < 0 || !INS[a].pulls || !INS[b].pulls) { out("J1-11/13 need normal GPIOs with pull-ups.\n"); return; }
  if (drvOn[a] || drvOn[b]) { out("Stop the d-drive on 11/13 first (x11, x13).\n"); return; }
  out("I2C scan on J1-11 and J1-13, both ways round:\n");
  i2cScanOne(11, 13);
  i2cScanOne(13, 11);
}

// ---- web pages ----
void sendText(const String &s) { web.send(200, "text/plain; charset=utf-8", s); }

void handleRoot() {
  if (setupMode) {
    String h = F("<!doctype html><meta name=viewport content='width=device-width'>"
                 "<h2>amp-probe Wi-Fi setup</h2><form method=post action=/save>"
                 "<p>Network<br><select name=s>");
    int n = WiFi.scanNetworks();
    for (int i = 0; i < n; i++) {
      String ss = WiFi.SSID(i);
      ss.replace("&", "&amp;"); ss.replace("<", "&lt;"); ss.replace("'", "&#39;");
      h += "<option value='" + ss + "'>" + ss + " (" + WiFi.RSSI(i) + " dBm)</option>";
    }
    h += F("</select><p>or type it<br><input name=t><p>Password<br><input name=p type=password>"
           "<p><button>Save</button></form>");
    web.send(200, "text/html; charset=utf-8", h);
    return;
  }
  String s;
  capture = &s; info(); s += "\n"; snapshot(); capture = nullptr;
  s += F("\nUse /cmd?c=<command> (s, i, w, p4, h4, r, tl, t0 ...), /log, /update\n");
  sendText(s);
}

void handleSave() {
  String ssid = web.arg("t").length() ? web.arg("t") : web.arg("s");
  if (!ssid.length()) { web.send(400, "text/plain", "No network chosen."); return; }
  prefs.begin("wifi", false);
  prefs.putString("ssid", ssid);
  prefs.putString("pass", web.arg("p"));
  prefs.end();
  web.send(200, "text/plain", "Saved. Restarting and joining your network. "
                              "Then open http://amp-probe.local/ from a computer on that network.");
  delay(1000); ESP.restart();
}

void handleCmd() {
  String s;
  capture = &s; command(web.arg("c")); capture = nullptr;
  sendText(s);
}

void handleLog() {
  uint32_t since = web.hasArg("since") ? web.arg("since").toInt() : 0;
  uint32_t first = logCount > LOG_N ? logCount - LOG_N : 0;
  if (since < first) since = first;
  String s;
  for (uint32_t k = since; k < logCount; k++) s += String(k) + " " + logLine[k % LOG_N];
  s += "next=" + String(logCount) + "\n";
  sendText(s);
}

void handleUpdatePage() {
  web.send(200, "text/html", F("<!doctype html><h2>amp-probe firmware update</h2>"
    "<form method=post enctype=multipart/form-data><input type=file name=f accept=.bin>"
    "<button>Upload</button></form>"));
}

void handleUpdateUpload() {
  HTTPUpload &u = web.upload();
  if (u.status == UPLOAD_FILE_START) {
    releaseAll(); toneMode = '0';                   // safe state before flashing
    Serial.printf("OTA: receiving %s\n", u.filename.c_str());
    if (!Update.begin(UPDATE_SIZE_UNKNOWN)) Update.printError(Serial);
  } else if (u.status == UPLOAD_FILE_WRITE) {
    if (Update.write(u.buf, u.currentSize) != u.currentSize) Update.printError(Serial);
  } else if (u.status == UPLOAD_FILE_END) {
    if (Update.end(true)) Serial.printf("OTA: %u bytes, restarting\n", u.totalSize);
    else Update.printError(Serial);
  }
}

void handleUpdateDone() {
  bool ok = !Update.hasError();
  sendText(ok ? "Update OK, restarting.\n" : "Update FAILED, still on the old firmware.\n");
  if (ok) { delay(500); ESP.restart(); }
}

void startWifi() {
  prefs.begin("wifi", true);
  String ssid = prefs.getString("ssid", ""), pass = prefs.getString("pass", "");
  prefs.end();
  pinMode(BOOT_BUTTON, INPUT_PULLUP);
  bool forceSetup = digitalRead(BOOT_BUTTON) == LOW;

  if (ssid.length() && !forceSetup) {
    WiFi.mode(WIFI_STA);
    WiFi.setHostname(HOSTNAME);
    WiFi.setAutoReconnect(true);
    WiFi.begin(ssid.c_str(), pass.c_str());
    Serial.printf("Joining Wi-Fi \"%s\"", ssid.c_str());
    for (int i = 0; i < 40 && WiFi.status() != WL_CONNECTED; i++) { delay(500); Serial.print("."); }
    Serial.println();
  }
  if (WiFi.status() == WL_CONNECTED) {
    MDNS.begin(HOSTNAME);
    MDNS.addService("http", "tcp", 80);
    Serial.printf("Wi-Fi OK: http://%s.local/ or http://%s/\n", HOSTNAME, WiFi.localIP().toString().c_str());
  } else {
    setupMode = true;
    WiFi.disconnect(true);
    WiFi.mode(WIFI_AP_STA);
    WiFi.softAP(SETUP_SSID, SETUP_PASS);
    Serial.printf("Wi-Fi setup mode: join \"%s\" (password \"%s\"), open http://192.168.4.1/\n",
                  SETUP_SSID, SETUP_PASS);
  }

  web.on("/", handleRoot);
  web.on("/save", HTTP_POST, handleSave);
  web.on("/cmd", handleCmd);
  web.on("/log", handleLog);
  web.on("/update", HTTP_GET, handleUpdatePage);
  web.on("/update", HTTP_POST, handleUpdateDone, handleUpdateUpload);
  web.begin();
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

  startWifi();
  snapshot();
  Serial.println("Type s for a snapshot, p4 to pull J1 pin 4 low for 3 s, r to release everything.");
}

void loop() {
  while (Serial.available()) {
    char ch = Serial.read();
    if (ch == '\n' || ch == '\r') { command(line); line = ""; }
    else if (line.length() < 16) line += ch;
  }
  web.handleClient();
  if (releaseAt && (int32_t)(millis() - releaseAt) >= 0) {
    for (int i = 0; i < N_OUT; i++) { digitalWrite(OUTS[i].gpio, LOW); outOn[i] = false; }
    releaseAt = 0;
    event("[%8lu ms] released\n", (unsigned long)millis());
  }
  if (drvReleaseAt && (int32_t)(millis() - drvReleaseAt) >= 0) {
    releaseDrives();
    event("[%8lu ms] input drives stopped\n", (unsigned long)millis());
  }
  if (watching) watchInputs();
  pumpTone();
  if (toneMode == '0') delay(2);
}
