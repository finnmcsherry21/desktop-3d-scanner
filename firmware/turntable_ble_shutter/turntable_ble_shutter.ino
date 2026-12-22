/*
 * Desktop Photogrammetry 3D Scanner - ESP32 turntable controller + BLE HID camera shutter
 * -------------------------------------------------------------------------------------
 * Board:   ESP32 DevKit V1 (Type-C), Arduino-ESP32 core 2.x/3.x
 * Driver:  A4988 stepper driver, 1/16 microstepping (MS1=MS2=MS3 = HIGH)
 * Motor:   NEMA 17, 200 full steps/rev, driving the platter through a 5:1 internal ring gear
 *          => 200 * 16 * 5 = 16,000 microsteps per platter revolution = 0.0225 deg / microstep
 * Shutter: BLE HID Consumer Control, Volume Up (works natively with the iOS and Android camera apps)
 * Link:    USB serial CLI @ 115200 baud (the PC pipeline drives it over USB)
 *
 * CLI commands (newline terminated):
 *   PING                         -> PONG
 *   STEP <deg>                   rotate platter by <deg> (signed), waits until done -> OK STEP
 *   SHUTTER                      send Volume Up press/release over BLE -> OK SHUTTER
 *   SCAN <photos> <settle_ms>    one full turn in <photos> steps; each step: move, settle, shutter
 *   SETTLE <ms>                  default settle delay before shutter
 *   ENABLE / DISABLE             stepper driver enable (active LOW)
 *   SPEED <deg_per_s>            platter cruise speed (default 20)
 *   STATUS                       -> STATUS pos_deg=.. enabled=.. ble=.. settle_ms=..
 *   HELP
 *
 * Wiring (see docs/electronics_wiring_photo.png):
 *   GPIO26 -> A4988 STEP, GPIO27 -> A4988 DIR, GPIO25 -> A4988 ENABLE, GPIO33 -> A4988 MS1/MS2/MS3
 */
#include <Arduino.h>
#include <BleKeyboard.h>   // Library: "ESP32 BLE Keyboard" by T-vK (provides consumer Volume Up via write(KEY_MEDIA_VOLUME_UP))

// ---------------- pins ----------------
static const int PIN_STEP = 26;
static const int PIN_DIR = 27;
static const int PIN_EN = 25;
static const int PIN_MS = 33;

// ---------------- kinematics ----------------
static const float MOTOR_FULL_STEPS = 200.0f;
static const float MICROSTEPS = 16.0f;
static const float GEAR_RATIO = 5.0f;             // 100T ring / 20T pinion
static const float USTEPS_PER_PLATTER_REV = MOTOR_FULL_STEPS * MICROSTEPS * GEAR_RATIO;  // 16000
static const float DEG_PER_USTEP = 360.0f / USTEPS_PER_PLATTER_REV;                     // 0.0225

BleKeyboard bleKeyboard("Scanner Turntable", "Finn McSherry", 100);

bool driverEnabled = false;
long positionUsteps = 0;          // platter position in microsteps (mod not applied)
uint32_t settleMs = 800;
float cruiseDegPerS = 20.0f;
float accelDegPerS2 = 60.0f;

void setEnabled(bool en) {
  driverEnabled = en;
  digitalWrite(PIN_EN, en ? LOW : HIGH);   // A4988 ENABLE is active LOW
}

// Smooth trapezoidal move of the platter by deltaUsteps microsteps.
void moveUsteps(long delta) {
  if (delta == 0) return;
  if (!driverEnabled) setEnabled(true);
  digitalWrite(PIN_DIR, delta > 0 ? HIGH : LOW);
  delayMicroseconds(5);
  long n = labs(delta);

  float vMax = cruiseDegPerS / DEG_PER_USTEP;      // usteps/s
  float acc = accelDegPerS2 / DEG_PER_USTEP;       // usteps/s^2
  float vMin = 200.0f;                             // usteps/s start speed
  // steps needed to accelerate to vMax
  long accelSteps = (long)((vMax * vMax - vMin * vMin) / (2.0f * acc));
  if (accelSteps < 1) accelSteps = 1;
  if (2 * accelSteps > n) accelSteps = n / 2;

  for (long i = 0; i < n; i++) {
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
    uint32_t halfPeriod = (uint32_t)(500000.0f / v);  // half of step period in us
    digitalWrite(PIN_STEP, HIGH);
    delayMicroseconds(halfPeriod);
    digitalWrite(PIN_STEP, LOW);
    delayMicroseconds(halfPeriod);
  }
  positionUsteps += delta;
}

void rotatePlatterDeg(float deg) {
  long target = lroundf(deg / DEG_PER_USTEP);
  moveUsteps(target);
}

bool triggerShutter() {
  if (!bleKeyboard.isConnected()) return false;
  bleKeyboard.write(KEY_MEDIA_VOLUME_UP);
  delay(60);
  return true;
}

void printStatus() {
  float posDeg = fmodf(positionUsteps * DEG_PER_USTEP, 360.0f);
  Serial.printf("STATUS pos_deg=%.3f enabled=%d ble=%d settle_ms=%lu speed_deg_s=%.1f usteps_per_rev=%.0f\n",
                posDeg, driverEnabled ? 1 : 0, bleKeyboard.isConnected() ? 1 : 0,
                (unsigned long)settleMs, cruiseDegPerS, USTEPS_PER_PLATTER_REV);
}

void runScan(int photos, uint32_t settle) {
  if (photos < 1) { Serial.println("ERR photos must be >= 1"); return; }
  if (!bleKeyboard.isConnected()) { Serial.println("ERR BLE not connected (pair 'Scanner Turntable' with the phone)"); return; }
  setEnabled(true);
  float stepDeg = 360.0f / (float)photos;
  Serial.printf("SCAN START photos=%d step_deg=%.4f settle_ms=%lu\n", photos, stepDeg, (unsigned long)settle);
  for (int i = 0; i < photos; i++) {
    delay(settle);
    bool ok = triggerShutter();
    Serial.printf("SHOT %d/%d %s\n", i + 1, photos, ok ? "OK" : "BLE_LOST");
    if (!ok) { Serial.println("ERR scan aborted"); return; }
    delay(400);  // allow the phone to save the photo
    if (i < photos - 1) rotatePlatterDeg(stepDeg);
  }
  rotatePlatterDeg(stepDeg);  // return to start
  Serial.println("SCAN DONE");
}

void handleLine(String line) {
  line.trim();
  if (line.length() == 0) return;
  String cmd = line;
  String args = "";
  int sp = line.indexOf(' ');
  if (sp > 0) { cmd = line.substring(0, sp); args = line.substring(sp + 1); }
  cmd.toUpperCase();

  if (cmd == "PING") {
    Serial.println("PONG");
  } else if (cmd == "STEP") {
    float deg = args.toFloat();
    rotatePlatterDeg(deg);
    Serial.printf("OK STEP %.3f\n", deg);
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
    settleMs = (uint32_t)args.toInt();
    Serial.printf("OK SETTLE %lu\n", (unsigned long)settleMs);
  } else if (cmd == "SPEED") {
    float v = args.toFloat();
    if (v > 0.5f && v <= 90.0f) cruiseDegPerS = v;
    Serial.printf("OK SPEED %.1f\n", cruiseDegPerS);
  } else if (cmd == "ENABLE") {
    setEnabled(true); Serial.println("OK ENABLE");
  } else if (cmd == "DISABLE") {
    setEnabled(false); Serial.println("OK DISABLE");
  } else if (cmd == "STATUS") {
    printStatus();
  } else if (cmd == "HELP") {
    Serial.println("PING | STEP <deg> | SHUTTER | SCAN <photos> <settle_ms> | SETTLE <ms> | SPEED <deg_s> | ENABLE | DISABLE | STATUS");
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
  setEnabled(false);
  bleKeyboard.begin();
  Serial.println("READY desktop-scanner turntable + BLE shutter");
}

void loop() {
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
