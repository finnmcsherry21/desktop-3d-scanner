# Electronics wiring and firmware (Rev 3)

The electronics are unchanged from the previous revision. In Rev 3 they sit inside the round base, under the platter, and the 12 V battery pack sits in the nose under the battery hatch.

![Photo-based wiring schematic](electronics_wiring_photo.png)

## Pin map (matches `firmware/turntable_ble_shutter/turntable_ble_shutter.ino`)

| Signal / rail | From | To | Colour in diagram |
|---|---|---|---|
| `STEP` | ESP32 `GPIO26` | A4988 `STEP` | Blue |
| `DIR` | ESP32 `GPIO27` | A4988 `DIR` | Orange |
| `ENABLE` (active LOW) | ESP32 `GPIO25` | A4988 `EN` | Purple |
| `MS1 / MS2 / MS3` (1/16) | ESP32 `GPIO33` | A4988 `MS1`, `MS2`, `MS3` (bridged) | Teal |
| `SLEEP / RESET` | A4988 `SLP` | A4988 `RST` (short jumper) | Gray |
| Logic supply `3.3 V` | ESP32 `3V3` | A4988 `VDD` | Yellow |
| Logic supply `5.0 V` | LM2596 `OUT+` | ESP32 `VIN` | Magenta |
| Common logic `GND` | LM2596 `OUT-` | ESP32 `GND` + A4988 `GND` (logic) | Black |
| Motor power `+12 V` | DC jack centre (+) | LM2596 `IN+`, 1000 µF `+`, A4988 `VMOT` | Red |
| Motor `GND` | DC jack sleeve (−) | LM2596 `IN-`, 1000 µF `−`, A4988 `GND` (motor) | Black |
| Stepper coil 1 | A4988 `1B`, `1A` | NEMA 17 coil 1 pair | Green |
| Stepper coil 2 | A4988 `2A`, `2B` | NEMA 17 coil 2 pair | Brown |

> **Diagram check:** built from real board photos with pad-to-pad routing and **0 overlapping wire segments** (parallel runs are visibly spaced apart).

## Power

- **Battery:** the 12 V pack (KBT12-52A-01, 5200 mAh, 295 g) slides into the nose from below. Plug it into the power jack through the opening, then fit the hatch with two M3x8 screws. The pack is also anti-tip weight.
- **Wall adapter (optional):** a 12 V adapter with a 5.5 x 2.1 mm plug goes into the rear port instead. Leave the battery pack in as weight, unplugged.
- The scanner draws about 1.8 W, so the pack lasts about 26 h.

## Placement

Lay the boards in with the ESP32's USB socket facing the rear wall, so the USB cable leaves through the back. Build step 4 in [ASSEMBLY.md](ASSEMBLY.md) shows the layout.

## Critical bring-up steps
1. **Set LM2596 to 5.00 V first:** power the LM2596 from the 12 V source *without* the ESP32 connected, measure `OUT+`/`OUT-` with a multimeter, and turn the trimpot to **5.00 V**.
2. **Place the 1000 µF / 25 V capacitor** as close as possible to A4988 `VMOT` and `GND` (white stripe = negative).
3. **Identify NEMA 17 coil pairs** with a multimeter continuity beep: one continuous pair goes to `1A/1B`, the other pair to `2A/2B`. Never unplug the motor while 12 V is powered.
4. **Set A4988 current limit (`Vref`):** 0.5 A per coil, `Vref = 0.40 V` on boards with R100 sense resistors. Go to 0.64 V (0.8 A) only if the motor skips. Higher settings heat the PLA motor deck ([analysis](ENGINEERING_ANALYSIS.md)).
5. **Flash firmware:** open `firmware/turntable_ble_shutter/turntable_ble_shutter.ino` in Arduino IDE with the **esp32** board package 4.x (its BLE library is built in, nothing else to install), select **ESP32 Dev Module**, and upload over USB. Pair your phone via Bluetooth to **"Scanner Turntable"**. The BLE Volume-Up shutter needs no extra wiring.
