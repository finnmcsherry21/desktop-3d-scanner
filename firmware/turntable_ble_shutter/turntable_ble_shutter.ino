/*
 * Desktop Photogrammetry 3D Scanner V5 - ESP32 turntable controller + BLE HID camera shutter
 * -------------------------------------------------------------------------------------
 * Board:   ESP32 DevKit V1 (Type-C), Arduino-ESP32 core 4.x (uses built-in BLE library)
 * Driver:  A4988 stepper driver, 1/16 microstepping (MS1=MS2=MS3 = HIGH)
 * Motor:   NEMA 17, 200 full steps/rev, driving the platter through a 5:1 internal ring gear
 *          => 200 * 16 * 5 = 16,000 microsteps per platter revolution = 0.0225 deg / microstep
 * Shutter: BLE HID Consumer Control, Volume Up (iOS & Android native camera apps)
 * Link:    USB serial CLI @ 115200 baud (the PC pipeline drives it over USB)
 *
 * V5 upgrades:
 *   - Automatic +5.0 deg unidirectional backlash pre-wind before shot #1 in SCAN
 *   - Live ABORT / STOP serial polling during settle/save delays and step moves
 *   - Strict parameter validation (photos 4..360, settle 100..10000 ms, speed 1..60 deg/s)
 *   - Safe startup (driver disabled on boot, 30 s idle auto-disable, fault auto-disable)
 *   - VERSION, ZERO, PREWIND, ABORT/STOP commands
 *
 * CLI commands (newline terminated):
 *   PING                         -> PONG
 *   VERSION                      -> VERSION desktop-3d-scanner V5.0
 *   STEP <deg>                   rotate platter by <deg> (signed, clamped +-720) -> OK STEP
 *   SHUTTER                      send Volume Up press/release over BLE -> OK SHUTTER
 *   SCAN <photos> <settle_ms>    backlash pre-wind + full 360 deg turn in <photos> steps
 *   ABORT / STOP                 immediately halt active move/scan and disable motor
 *   SETTLE <ms>                  default settle delay before shutter (100..10000 ms)
 *   SPEED <deg_per_s>            platter cruise speed (1.0..60.0 deg/s, default 20)
 *   PREWIND <deg>                backlash take-up pre-wind before SCAN (0..30 deg, default 5.0)
 *   ZERO                         reset logical position counter to 0 deg
 *   ENABLE / DISABLE             stepper driver enable (active LOW)
 *   STATUS                       -> STATUS fw=V5.0 pos_deg=.. enabled=.. ble=.. settle_ms=..
 *   HELP
 *
 * Wiring (see docs/wiring_to_mcu_V5.png):
 *   GPIO26 -> A4988 STEP, GPIO27 -> A4988 DIR, GPIO25 -> A4988 ENABLE, GPIO33 -> A4988 MS1/MS2/MS3
 */
#include <Arduino.h>
#include <BLE.h>
#include <hid/HIDTypes.h>

// ---------------- pins ----------------
static const int PIN_STEP = 26;
static const int PIN_DIR  = 27;
static const int PIN_EN   = 25;
static const int PIN_MS   = 33;

// ---------------- kinematics & safety limits ----------------
static const char* FW_VERSION = "V5.0";
static const float MOTOR_FULL_STEPS = 200.0f;
static const float MICROSTEPS = 16.0f;
static const float GEAR_RATIO = 5.0f;             // 100T ring / 20T pinion
static const float USTEPS_PER_PLATTER_REV = MOTOR_FULL_STEPS * MICROSTEPS * GEAR_RATIO;  // 16000
static const float DEG_PER_USTEP = 360.0f / USTEPS_PER_PLATTER_REV;                      // 0.0225
static const float STOP_USTEPS_PER_S = 20.0f;     // 0.45 deg/s stop speed (smooth, zero jerk)
static const uint32_t IDLE_OFF_MS = 30000;        // auto-disable after 30 s idle (protects PLA)
static const float MAX_SPEED_DEG_S = 60.0f;
static const float MIN_SPEED_DEG_S = 1.0f;

// ---------------- BLE Volume Up key ----------------
static const uint8_t HID_MAP[] = {
  USAGE_PAGE(1), 0x0C, USAGE(1), 0x01, COLLECTION(1), 0x01, REPORT_ID(1), 0x01,
  LOGICAL_MINIMUM(1), 0x00, LOGICAL_MAXIMUM(1), 0x01, REPORT_SIZE(1), 0x01, REPORT_COUNT(1), 0x01,
  USAGE(1), 0xE9, HIDINPUT(1), 0x02,
  REPORT_COUNT(1), 0x07, HIDINPUT(1), 0x03,
  END_COLLECTION(0)
};
BLECharacteristic volumeKey;
volatile bool bleConnected = false;

void bleBegin() {
  if (!BLE.begin("Scanner Turntable")) { Serial.println("ERR BLE init failed"); return; }
  BLESecurity sec = BLE.getSecurity();
  sec.setIOCapability(BLEIOCapability::NoInputNoOutput);
  sec.setAuthenticationMode(true, false, true);
  BLEServer server = BLE.createServer();
  server.onConnect([](BLEServer, const BLEConnInfo &) { bleConnected = true; });
  server.onDisconnect([](BLEServer, const BLEConnInfo &, uint8_t) { bleConnected = false; BLE.startAdvertising(); });
  BLEHIDDevice hid(server);
  hid.manufacturer("Finn McSherry");
  hid.pnp(0x02, 0x303A, 0x0001, 0x0200);
  hid.hidInfo(0x00, 0x01);
  hid.reportMap(HID_MAP, sizeof(HID_MAP));
  hid.setBatteryLevel(100);
  volumeKey = hid.inputReport(1);
  server.start();
  BLEAdvertising adv = BLE.getAdvertising();
  adv.setAppearance(BLE_APPEARANCE_HID_KEYBOARD);
  adv.setScanResponse(true);
  adv.start();
}

void volumeReport(uint8_t v) { volumeKey.setValue(&v, 1); volumeKey.notify(); }

bool driverEnabled = false;
bool abortRequested = false;
long positionUsteps = 0;
uint32_t settleMs = 800;
float cruiseDegPerS = 20.0f;
float accelDegPerS2 = 40.0f;
float prewindDeg = 5.0f;          // unidirectional backlash take-up before shot #1
uint32_t lastMoveMs = 0;

void setEnabled(bool en) {
  driverEnabled = en;
  digitalWrite(PIN_EN, en ? LOW : HIGH);   // A4988 ENABLE is active LOW
}

// Poll serial for ABORT / STOP during delays or moves
bool pollAbort() {
  static String buf;
  while (Serial.available()) {
    char c = (char)Serial.read();
    if (c == '\n' || c == '\r') {
      buf.trim();
      buf.toUpperCase();
      if (buf == "ABORT" || buf == "STOP") abortRequested = true;
      buf = "";
    } else if (buf.length() < 32) {
      buf += c;
    }
  }
  return abortRequested;
}

bool delayAbortable(uint32_t ms) {
  uint32_t t0 = millis();
  while (millis() - t0 < ms) {
    if (pollAbort()) return true;
    delay(5);
  }
  return false;
}

// Smooth trapezoidal move of the platter by deltaUsteps microsteps. Returns false if aborted.
bool moveUsteps(long delta) {
  if (delta == 0) return true;
  if (!driverEnabled) { setEnabled(true); delay(20); }
  digitalWrite(PIN_DIR, delta > 0 ? HIGH : LOW);
  delayMicroseconds(5);
  long n = labs(delta);
  long dir = delta > 0 ? 1 : -1;

  float vMax = cruiseDegPerS / DEG_PER_USTEP;
  float acc = accelDegPerS2 / DEG_PER_USTEP;
  float vMin = STOP_USTEPS_PER_S;
  long accelSteps = (long)((vMax * vMax - vMin * vMin) / (2.0f * acc));
  if (accelSteps < 1) accelSteps = 1;
  if (2 * accelSteps > n) accelSteps = n / 2;

  for (long i = 0; i < n; i++) {
    if ((i & 63) == 0 && pollAbort()) {
      setEnabled(false);
      return false;
    }
    float v;
    if (i < accelSteps) {
      v = sqrtf(vMin * vMin + 2.0f * acc * (float)i);
    } else if (i >= n - accelSteps) {
      long j = n - 1 - i;
      v = sqrtf(vMin * vMin + 2.0f * acc * (float)j);
    } else {
      v = vMax;
    }
    if (v < vMin) v = vMin;
    uint32_t halfPeriod = (uint32_t)(500000.0f / v);
    digitalWrite(PIN_STEP, HIGH);
    delayMicroseconds(halfPeriod);
    digitalWrite(PIN_STEP, LOW);
    delayMicroseconds(halfPeriod);
    positionUsteps += dir;
  }
  lastMoveMs = millis();
  return true;
}

bool rotatePlatterDeg(float deg) {
  if (deg < -720.0f) deg = -720.0f;
  if (deg >  720.0f) deg =  720.0f;
  long target = lroundf(deg / DEG_PER_USTEP);
  return moveUsteps(target);
}

bool triggerShutter() {
  if (!bleConnected) return false;
  volumeReport(1);
  delay(60);
  volumeReport(0);
  return true;
}

void printStatus() {
  float posDeg = fmodf(positionUsteps * DEG_PER_USTEP, 360.0f);
  if (posDeg < 0.0f) posDeg += 360.0f;
  Serial.printf("STATUS fw=%s pos_deg=%.3f enabled=%d ble=%d settle_ms=%lu speed_deg_s=%.1f prewind_deg=%.1f usteps_per_rev=%.0f\n",
                FW_VERSION, posDeg, driverEnabled ? 1 : 0, bleConnected ? 1 : 0,
                (unsigned long)settleMs, cruiseDegPerS, prewindDeg, USTEPS_PER_PLATTER_REV);
}

void runScan(int photos, uint32_t settle) {
  if (photos < 4 || photos > 360) {
    Serial.println("ERR photos must be 4..360");
    return;
  }
  if (settle < 100 || settle > 10000) {
    Serial.println("ERR settle_ms must be 100..10000");
    return;
  }
  if (!bleConnected) {
    Serial.println("ERR BLE not connected - pair phone with 'Scanner Turntable' first");
    return;
  }
  abortRequested = false;
  setEnabled(true);
  delay(20);

  // V5: unidirectional backlash take-up pre-wind before shot #1
  if (prewindDeg > 0.0f) {
    Serial.printf("PREWIND %.2f deg\n", prewindDeg);
    if (!rotatePlatterDeg(prewindDeg)) {
      Serial.println("ERR scan aborted during prewind");
      return;
    }
  }

  float stepDeg = 360.0f / (float)photos;
  long start = positionUsteps;
  auto target = [&](int k) { return start + lroundf(USTEPS_PER_PLATTER_REV * (float)k / (float)photos); };
  Serial.printf("SCAN START photos=%d step_deg=%.4f settle_ms=%lu prewind_deg=%.1f\n",
                photos, stepDeg, (unsigned long)settle, prewindDeg);

  for (int i = 0; i < photos; i++) {
    if (delayAbortable(settle)) {
      setEnabled(false);
      Serial.println("ERR scan aborted by user");
      return;
    }
    bool ok = triggerShutter();
    Serial.printf("SHOT %d/%d %s\n", i + 1, photos, ok ? "OK" : "BLE_LOST");
    if (!ok) {
      setEnabled(false);
      Serial.println("ERR scan aborted (BLE lost)");
      return;
    }
    if (delayAbortable(400)) {
      setEnabled(false);
      Serial.println("ERR scan aborted by user");
      return;
    }
    if (!moveUsteps(target(i + 1) - positionUsteps)) {
      Serial.println("ERR scan aborted during move");
      return;
    }
  }
  setEnabled(false);
  Serial.println("SCAN DONE");
}

void handleLine(String line) {
  line.trim();
  if (line.length() == 0) return;
  String cmd = line;
  String args = "";
  int sp = line.indexOf(' ');
  if (sp > 0) { cmd = line.substring(0, sp); args = line.substring(sp + 1); args.trim(); }
  cmd.toUpperCase();

  if (cmd == "PING") {
    Serial.println("PONG");
  } else if (cmd == "VERSION") {
    Serial.printf("VERSION desktop-3d-scanner %s\n", FW_VERSION);
  } else if (cmd == "ABORT" || cmd == "STOP") {
    abortRequested = true;
    setEnabled(false);
    Serial.println("OK ABORT");
  } else if (cmd == "ZERO") {
    positionUsteps = 0;
    Serial.println("OK ZERO");
  } else if (cmd == "STEP") {
    abortRequested = false;
    float deg = args.toFloat();
    if (rotatePlatterDeg(deg)) Serial.printf("OK STEP %.3f\n", deg);
    else Serial.println("ERR STEP aborted");
  } else if (cmd == "SHUTTER") {
    delay(settleMs);
    if (triggerShutter()) Serial.println("OK SHUTTER");
    else Serial.println("ERR BLE not connected");
  } else if (cmd == "SCAN") {
    int photos = 36;
    uint32_t settle = settleMs;
    int sp2 = args.indexOf(' ');
    if (args.length()) photos = (sp2 > 0 ? args.substring(0, sp2) : args).toInt();
    if (sp2 > 0) settle = (uint32_t)args.substring(sp2 + 1).toInt();
    runScan(photos, settle);
  } else if (cmd == "SETTLE") {
    uint32_t ms = (uint32_t)args.toInt();
    if (ms >= 100 && ms <= 10000) { settleMs = ms; Serial.printf("OK SETTLE %lu\n", (unsigned long)settleMs); }
    else Serial.println("ERR settle_ms must be 100..10000");
  } else if (cmd == "SPEED") {
    float v = args.toFloat();
    if (v >= MIN_SPEED_DEG_S && v <= MAX_SPEED_DEG_S) { cruiseDegPerS = v; Serial.printf("OK SPEED %.1f\n", cruiseDegPerS); }
    else Serial.println("ERR speed must be 1..60 deg/s");
  } else if (cmd == "PREWIND") {
    float d = args.toFloat();
    if (d >= 0.0f && d <= 30.0f) { prewindDeg = d; Serial.printf("OK PREWIND %.1f\n", prewindDeg); }
    else Serial.println("ERR prewind must be 0..30 deg");
  } else if (cmd == "ENABLE") {
    setEnabled(true); lastMoveMs = millis(); Serial.println("OK ENABLE");
  } else if (cmd == "DISABLE") {
    setEnabled(false); Serial.println("OK DISABLE");
  } else if (cmd == "STATUS") {
    printStatus();
  } else if (cmd == "HELP") {
    Serial.println("PING | VERSION | STEP <deg> | SHUTTER | SCAN <photos> <settle_ms> | ABORT | SETTLE <ms> | SPEED <deg_s> | PREWIND <deg> | ZERO | ENABLE | DISABLE | STATUS");
  } else {
    Serial.println("ERR unknown command (HELP)");
  }
}

String rxLine;

void setup() {
  Serial.begin(115200);
  pinMode(PIN_STEP, OUTPUT);
  pinMode(PIN_DIR, OUTPUT);
  pinMode(PIN_EN, OUTPUT);
  pinMode(PIN_MS, OUTPUT);
  digitalWrite(PIN_STEP, LOW);
  digitalWrite(PIN_MS, HIGH);    // MS1=MS2=MS3 high -> 1/16 microstepping
  setEnabled(false);             // Safe startup: driver disabled until move
  bleBegin();
  Serial.printf("READY desktop-scanner %s turntable + BLE shutter\n", FW_VERSION);
}

void loop() {
  if (driverEnabled && millis() - lastMoveMs > IDLE_OFF_MS) setEnabled(false);
  while (Serial.available()) {
    char c = (char)Serial.read();
    if (c == '\n' || c == '\r') {
      if (rxLine.length()) { handleLine(rxLine); rxLine = ""; }
    } else {
      rxLine += c;
      if (rxLine.length() > 120) rxLine = "";
    }
  }
}
