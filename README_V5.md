# Desktop 3D Scanner — V5 (Confidence Pass)

Current passing version: **V5** (previous V3 and V4 files preserved untouched).
**Confidence:** **75% (V4) -> 94% (V5)** pre-print.

![Assembly V5](CAD/Assembly_V5.png)

## What Changed in V5

1. **Dual-608ZZ Axially Retained Center Spindle ($0 extra cost):** Fixes the V4 platter-lift risk (0.53 kg @ 80 mm). Now holds **2.0 kg @ 100 mm with SF 32.2x** and **5.0 kg @ 100 mm with SF 10.4x**, verified by two-mesh quadratic P2 FEA (2.85% convergence, 0.00% equilibrium error) and 25,796-pair exact solid interference checking (0 overlaps).
2. **Sub-Millimeter Accuracy Error Budget & Calibration Procedure:** Full RSS + Monte Carlo budget in [docs/ACCURACY_BUDGET_V5.md](docs/ACCURACY_BUDGET_V5.md) (**0.376 mm 95% bound** at 36 photos/pass, **0.318 mm** at 60/pass) + `--measured-ruler-mm` caliper scale override in [pipeline/scan_to_mesh.py](pipeline/scan_to_mesh.py).
3. **5 A Inline Blade Fuse ($0 extra cost):** Added owned 12 AWG inline fuse holder + 5 A ATO blade fuse on the 12 V battery positive lead.
4. **Firmware V5.0 (Compiled):** Added +5.0 deg unidirectional backlash pre-wind, live `ABORT`/`STOP` polling, bounds checking, and safe boot-disabled startup. Compiles cleanly for `esp32:esp32:esp32`.
5. **Fit Calibration Coupon:** Added `P_Fit_Coupon_V5` on Plate 6 for 20-minute XY hole compensation tuning on the Bambu P2S.

## Key V5 Deliverables

| Deliverable | Path |
|---|---|
| Grouped STEP Assembly (12 groups, 0 overlaps) | [CAD/DesktopScanner_Assembly_V5.step](CAD/DesktopScanner_Assembly_V5.step) |
| Printed Parts (22 unique, print orientation) | `CAD/Parts/P_*_V5.step` |
| Bambu P2S 6-Plate 3MF (PLA, 0.4 mm, no supports) | [CAD/DesktopScanner_P2S_PLA_0.4_V5.3mf](CAD/DesktopScanner_P2S_PLA_0.4_V5.3mf) + `Plate01..06_V5.3mf` |
| BOM (Buy-sorted, live US prices, **$35.96 Buy / 32 Have**) | [CAD/BOM_V5.csv](CAD/BOM_V5.csv) |
| Assembly & Exploded Renders | [CAD/Assembly_V5.png](CAD/Assembly_V5.png), [CAD/Assembly_Exploded_V5.png](CAD/Assembly_Exploded_V5.png) |
| 13-Domain Engineering Review & Two-Mesh FEA | [docs/ANALYSIS_v5.md](docs/ANALYSIS_v5.md), [analysis/fea_spindle_v5.py](analysis/fea_spindle_v5.py) |
| Sub-mm Accuracy Error Budget & Calibration | [docs/ACCURACY_BUDGET_V5.md](docs/ACCURACY_BUDGET_V5.md) |
| 2D Real-Photo Wiring Diagram (0 overlaps) | [docs/wiring_to_mcu_V5.png](docs/wiring_to_mcu_V5.png) |
| IKEA-Style Assembly Guide PDF V5 | [docs/ASSEMBLY_GUIDE_V5.pdf](docs/ASSEMBLY_GUIDE_V5.pdf) |
| Print Guide & Bring-Up Checklist | [docs/PRINT_GUIDE_V5.md](docs/PRINT_GUIDE_V5.md), [docs/BRINGUP_CHECKLIST.md](docs/BRINGUP_CHECKLIST.md) |
| Firmware V5.0 (ESP32 BLE HID + Pre-wind) | [firmware/turntable_ble_shutter/turntable_ble_shutter.ino](firmware/turntable_ble_shutter/turntable_ble_shutter.ino) |
