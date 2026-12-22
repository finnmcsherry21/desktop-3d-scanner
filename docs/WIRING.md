# Wiring

Photo schematic: `docs/electronics_wiring_photo.png`. Pin map matches `firmware/turntable_ble_shutter/turntable_ble_shutter.ino`.

## Pin table

| From | To | Wire colour in schematic |
|---|---|---|
| ESP32 GPIO26 | A4988 STEP | blue |
| ESP32 GPIO27 | A4988 DIR | orange |
| ESP32 GPIO25 | A4988 ENABLE (active LOW) | purple |
| ESP32 GPIO33 | A4988 MS1, MS2, MS3 (all three bridged = 1/16 step) | yellow |
| ESP32 3V3 | A4988 VDD | yellow |
| ESP32 GND | A4988 logic GND | black |
| A4988 RESET | A4988 SLEEP (bridge) | — |
| LM2596 OUT+ (set to 5.0 V) | ESP32 VIN | pink |
| LM2596 OUT− | GND | black |
| DC jack centre (+) | A4988 VMOT and LM2596 IN+ | red |
| DC jack sleeve (−) | A4988 GND and LM2596 IN− | black |
| 1000 µF capacitor | + to VMOT, − (stripe) to GND, close to A4988 | — |
| A4988 1A / 1B | NEMA 17 coil A | green / green |
| A4988 2A / 2B | NEMA 17 coil B | brown / brown |

## Steps
1. **Before connecting the ESP32**, power the LM2596 from 12 V and adjust its trim pot until OUT = **5.0 V**. Then connect it to ESP32 VIN.
2. Fit the 1000 µF capacitor across A4988 VMOT (+) and GND (−).
3. Never plug or unplug the motor while powered. Find coil pairs with a multimeter (continuity): pair 1 -> 1A/1B, pair 2 -> 2A/2B. If the motor vibrates instead of turning, swap the two wires of one pair.
4. Set the A4988 current limit to suit the motor's rated current (turn the pot; measure Vref per the A4988 datasheet, I_max ≈ Vref / (8 × R_sense)).
5. Common ground: ESP32 GND, A4988 GND, LM2596 OUT− and the DC jack sleeve must all be connected.

## Firmware
1. Arduino IDE: install the ESP32 board package and the library **"ESP32 BLE Keyboard" by T-vK**.
2. Board: *ESP32 Dev Module*. Open `firmware/turntable_ble_shutter/turntable_ble_shutter.ino`, select the ESP32 COM port, upload.
3. Serial monitor at 115200 baud: should print `READY desktop-scanner turntable + BLE shutter`. Send `PING` -> `PONG`.
4. On the phone, pair Bluetooth device **"Scanner Turntable"**. The shutter is a volume-up key, which works with the stock iOS/Android camera apps.

Serial CLI: `PING | STEP <deg> | SHUTTER | SCAN <photos> <settle_ms> | SETTLE <ms> | SPEED <deg_s> | ENABLE | DISABLE | STATUS`
