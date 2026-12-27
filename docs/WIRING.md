# Electronics Wiring & Firmware (Rev 2)

![Photo-based wiring schematic](electronics_wiring_photo.png)

## Pin Map (matches `firmware/turntable_ble_shutter/turntable_ble_shutter.ino`)

| Signal / Rail | From | To | Color in Diagram |
|---|---|---|---|
| `STEP` | ESP32 `GPIO26` | A4988 `STEP` | Blue |
| `DIR` | ESP32 `GPIO27` | A4988 `DIR` | Orange |
| `ENABLE` (active LOW) | ESP32 `GPIO25` | A4988 `EN` | Purple |
| `MS1 / MS2 / MS3` (1/16) | ESP32 `GPIO33` | A4988 `MS1`, `MS2`, `MS3` (bridged) | Teal |
| `SLEEP / RESET` | A4988 `SLP` | A4988 `RST` (short jumper) | Gray |
| Logic Supply `3.3 V` | ESP32 `3V3` | A4988 `VDD` | Yellow |
| Logic Supply `5.0 V` | LM2596 `OUT+` | ESP32 `VIN` | Magenta |
| Common Logic `GND` | LM2596 `OUT-` | ESP32 `GND` + A4988 `GND` (logic) | Black |
| Motor Power `+12 V` | DC Jack Center (+) | LM2596 `IN+`, 1000 µF `+`, A4988 `VMOT` | Red |
| Motor `GND` | DC Jack Sleeve (-) | LM2596 `IN-`, 1000 µF `-`, A4988 `GND` (motor) | Black |
| Stepper Coil 1 | A4988 `1B`, `1A` | NEMA 17 Coil 1 pair | Green |
| Stepper Coil 2 | A4988 `2A`, `2B` | NEMA 17 Coil 2 pair | Brown |

> **Diagram verification:** Built from real board photos with pad-to-pad routing and **0 overlapping wire segments** (parallel runs are visibly spaced apart).

## Critical Bring-Up Steps
1. **Set LM2596 to 5.00 V first:** Power the LM2596 from the 12 V source *without* the ESP32 connected, measure `OUT+`/`OUT-` with a multimeter, and turn the trimpot to **5.00 V**.
2. **Place the 1000 µF / 25 V capacitor** as close as possible to A4988 `VMOT` and `GND` (white stripe = negative).
3. **Identify NEMA 17 coil pairs** with a multimeter continuity beep: one continuous pair goes to `1A/1B`, the other pair to `2A/2B`. Never unplug the motor while 12 V is powered.
4. **Set A4988 current limit (`Vref`):** 0.5 A per coil, `Vref = 0.40 V` on boards with R100 sense resistors. Go to 0.64 V (0.8 A) only if the motor skips. Higher settings heat the PLA motor mount ([analysis](ENGINEERING_ANALYSIS.md)).
5. **Flash firmware:** Open `firmware/turntable_ble_shutter/turntable_ble_shutter.ino` in Arduino IDE with the **esp32** board package 4.x (its BLE library is built in, nothing else to install), select **ESP32 Dev Module**, and upload over USB. Pair your phone via Bluetooth to **"Scanner Turntable"** — the BLE Volume-Up shutter needs no extra wiring.
