# Bring-up Checklist — Desktop 3D Scanner V5

**Controller:** ESP32 DevKit V1 Type-C (30-pin)
**Power:** 12 V 5200 mAh Li-ion pack -> **5 A inline blade fuse** -> WAGO 221-414 bus -> LM2596 (5.00 V to ESP32 VIN) & A4988 VMOT (1000 uF / 25 V cap across VMOT-GND)
**Wiring diagram:** `docs/wiring_to_mcu_V5.png` (fit the owned 5 A inline blade fuse holder in series on W1 between DC jack + lug and +12 V WAGO port 1).

## 1. Before Power-On (Unplugged)
- [ ] Verify every wire against `docs/wiring_to_mcu_V5.png` and check that the **5 A ATO blade fuse** is fitted in the inline holder on the 12 V + lead.
- [ ] Multimeter continuity test: confirm **NO short** between +12 V and GND, +5 V and GND, and 3V3 and GND.
- [ ] Confirm polarity on the 1000 uF / 25 V capacitor (stripe = GND) and DC jack (center pin = +12 V).
- [ ] Confirm NEMA 17 coil pairs with multimeter continuity (Coil 1 -> A4988 1A/1B, Coil 2 -> A4988 2A/2B).
- [ ] **Disconnect ESP32** before first power-on so you can preset the LM2596 buck converter safely.

## 2. Preset Voltage Rails & Driver Current
| Rail / Test Point | Expected | Action |
|---|---|---|
| Battery / DC jack + (TP1) | 11.0–12.6 V | Confirm polarity |
| LM2596 OUT+ (TP3) | **5.00 V +- 0.05 V** | Adjust trim pot with ESP32 disconnected! |
| A4988 Vref (TP5) | **0.40 V** (R100 sense) | Sets 0.50 A coil limit (keeps PLA deck <= 36.4 C) |
| ESP32 3V3 (TP4) | **3.30 V +- 0.10 V** | Verify after connecting ESP32 to 5.00 V |

## 3. Firmware Flash & Safe Serial Check
- [ ] Flash `firmware/turntable_ble_shutter/turntable_ble_shutter.ino` (V5.0) to ESP32 DevKit V1 (`arduino-cli upload --fqbn esp32:esp32:esp32`).
- [ ] Open serial monitor at 115200 baud -> confirm `READY desktop-scanner V5.0 turntable + BLE shutter`.
- [ ] Send `PING` -> expect `PONG`. Send `VERSION` -> expect `VERSION desktop-3d-scanner V5.0`.
- [ ] Send `STATUS` -> confirm `enabled=0` (safe boot-disabled state).

## 4. Mechanical & First Motion Check
- [ ] Spin platter by hand with motor disabled: confirm smooth, zero-play rotation on the V5 dual-608ZZ spindle and 6 perimeter rollers. Confirm M4x40 bottom spindle bolt is snug (~0.2 N*m, zero axial lift when pulling up on platter edge).
- [ ] Send `STEP 30` -> confirm smooth 30 deg rotation and automatic deceleration.
- [ ] Pair phone Bluetooth with **'Scanner Turntable'**, open native Camera app, send `SHUTTER` -> confirm one photo fires.
- [ ] Test `SCAN 12 800` and send `ABORT` mid-scan -> confirm immediate stop and `enabled=0`.
- [ ] After a full 36-photo pass, verify NEMA 17 case and A4988 are comfortably warm (< 40 C).

## 5. Sub-mm Calibration Verification
- [ ] Measure the printed 100 mm bar on the glued ArUco mat with calipers and record `--measured-ruler-mm`.
- [ ] Scan a known-size matte calibration block and confirm `scan_to_mesh.py` reports scale RMS < 0.15 mm and < 0.50 mm dimensional error.
