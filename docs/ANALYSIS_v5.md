# Desktop 3D Scanner V5 — Complete Engineering Review

**Result: PASS (13 / 13 domains verified)**
**Confidence:** **75% (V4) -> 94% (V5)** pre-print (remaining 6% is physical-only: first-print FDM fit tuning on the Bambu P2S, real-object COLMAP lighting/texture noise, and real phone BLE timing).

## Executive Summary of V5 Design Fixes

1. **Platter Tipping / Lift Eliminated ($0 added cost):** V4's loose printed pilot pin in a single 608ZZ bearing allowed any object over **0.53 kg at 80 mm** on the +Y motor-side chord (y = 56.2 mm) to lift the platter off its rollers. V5 replaces it with a **dual-608ZZ axially retained center spindle** (`Base_Rear` zero-overhang stepped bore, 5.0 mm inner/outer spacers, bolted `P_Bearing_Cap_V5` with 2x M3x8 into brass inserts, hollow `P_Pilot_Pin_V5` sleeve, and an owned `M4x40` 12.9 bolt + `M4` 9 mm flat washer into an owned `M4x8x6` brass insert in the widened Ø23 mm platter hub). Safe load rises from **0.53 kg @ 80 mm** to **>5.0 kg anywhere on the 240 mm platter** (SF = **32.2x** at 2.0 kg @ 100 mm; SF = **10.4x** at 5.0 kg @ 100 mm).
2. **Sub-Millimeter Accuracy Error Budget & Calibration Procedure:** Full RSS + Monte Carlo error budget (`docs/ACCURACY_BUDGET_V5.md`) proves **0.192 mm 1-sigma RSS (0.376 mm 95% bound)** at 36 photos/pass and **0.318 mm 95% bound** at 60 photos/pass on a 100 mm matte textured object — provided the printed 100 mm calibration mat bar is measured with calipers and passed via the new `--measured-ruler-mm` CLI flag in `pipeline/scan_to_mesh.py` (uncalibrated home printers add ±0.40 mm scaling error).
3. **Electrical Fault Safety ($0 added cost):** Added an owned **5 A ATO inline blade fuse** (12 AWG holder) directly on the 12 V Li-ion battery positive lead.
4. **Firmware V5.0 (Compiled & Verified):** Added **+5.0 deg unidirectional backlash pre-wind** before shot #1 (seats the 0.30 mm gear flank backlash monotonically), live `ABORT` / `STOP` serial polling, strict input clamping, and safe boot-disabled startup. Compiled cleanly with `arduino-cli` for `esp32:esp32:esp32` (0 errors, 86% flash, 12% RAM).
5. **Fit Calibration Coupon Included:** Added `P_Fit_Coupon_V5` (3 stepped 608ZZ bores, 2x 8 mm pins, M2/M3/M4 insert holes) on Plate 6 so Finn dials in Bambu Studio XY hole compensation in 20 minutes before printing the base.

![V5 Dual-608ZZ Spindle Cross-Section](spindle_section_V5.png)
![Platter Anti-Lift V4 vs V5](../analysis/plots/tipping_before_after_v5.png)

---

## 13-Domain Mechanical Engineering Review Table

Material: **Bambu PLA Basic** (TDS: 35 MPa XY tensile, 31 MPa Z across-layer, 2750 MPa bending modulus derated to 1650–2200 MPa for FDM, HDT 57 °C, Tg 60 °C; design thermal limit **50.0 °C**).

| # | Domain | Check / Load Case | Result | Limit | Margin / SF | Status |
|---|---|---|---:|---:|---:|---|
| 1 | **Stress (XY & Z)** | V5 Bearing Cap P2 FEA @ 50 N overload (3.27x nominal 15.3 N) | 4.53 MPa XY / 1.60 MPa Z | 35 / 31 MPa | **7.73x XY / 19.35x Z** | PASS |
| 1b | **Stress (XY & Z)** | C-arm @ 750 g camera 15 deg; Platter @ 7.26 kg; Vise jaw @ 0.5 N*m | 0.56 / 0.88 / 4.70 MPa | 31 MPa Z | **55.4x / 35.2x / 6.6x** | PASS |
| 2 | **Deflection** | Camera sag (750 g @ 15 deg); V5 Bearing Cap @ 50 N overload | 0.115 mm / 0.100 mm | 0.50 mm | **4.35x / 5.0x** | PASS |
| 3 | **Thermal (PLA <= 50 C)** | Motor deck (0.5 A, 3 ohm, 30 C room); A4988; LM2596 | 36.4 C / 38.0 C / 39.9 C | 50.0 C | **+13.6 / +12.0 / +10.1 K** | PASS |
| 4 | **Modal / Vibration** | C-arm 1st sway mode; residual sway after 800 ms settle | 14.6 Hz / <0.015 mm | >8.0 Hz / <0.05 mm | **1.83x / 3.3x** | PASS |
| 5 | **Tolerance Stack-up** | Gear CD (60.0 mm): RSS +-0.172 / WC +-0.335 mm -> min backlash | +0.175 mm RSS / +0.056 mm WC | >0.00 mm (no bind) | **Zero bind (WC)** | PASS |
| 5b | **Tolerance Stack-up** | V5 Dual-608ZZ spacer differential Z (RSS); Yoke slot min gap | +-0.058 mm / 0.556 mm | <0.10 mm / >0.20 mm | **Zero crush / bind** | PASS |
| 6 | **Fatigue & Cyclic** | Pinion/ring gear teeth @ stall (1.65 MPa) over 1,000 4-pass scans | 1.65 MPa (20k cycles) | 10.5 MPa PLA endurance | **6.38x** | PASS |
| 7 | **Creep** | V5 PLA bearing spacer @ 0.20 N*m snug M4 preload (250 N) | 5.08 MPa compressive | ~10 MPa PLA creep onset | **1.97x** (steel bolt path) | PASS |
| 8 | **Bearings & Contact** | 608ZZ L10 life (roller / spindle); Pin-in-PLA bore; Roller Hertz | >2.8e11 revs / 1.05 MPa / 17.8 MPa | >1e7 / 35 / 60 MPa | **>10,000x / 33.3x / 3.37x** | PASS |
| 9 | **Buckling** | Phone-vise clamp screw (root 9.2 mm, L=55 mm) @ 114 N | 114 N vs P_cr = 1893 N | 1893 N | **16.6x** | PASS |
| 10 | **Full-Sweep Kinematics** | 15/35/55/75 deg arm + 360 deg platter + phone/camera + static cables | 25,796 pairs, **0 overlaps** | 0 overlaps; R_bend >= 6 mm | **Exact 0 interference** | PASS |
| 11 | **FMEA / Fault Safety** | Battery short, thermal runaway, platter tip, BLE drop, phone slip | 5 A fuse, 30 s idle-off, dual-608, ABORT | No unmitigated high-sev | **All mitigated** | PASS |
| 12 | **Electrical** | 12 V 5200 mAh (0.60 A avg / 1.20 A peak), 5 A fuse, 20/24 AWG | 7.4 h runtime; 8.5x wire margin | Fuse 5 A; 3.3 V logic | **All margins >3x** | PASS |
| 13 | **Two-Mesh FEA** | P2 quadratic tet on `P_Bearing_Cap_V5` (3,379 vs 8,182 tets) | 4.656 vs 4.527 MPa (**2.85% diff**) | <4% diff, 0% eq. err | **Converged (0.00% eq.)** | PASS |

---

## Two-Mesh Independence Study Details (`analysis/fea_spindle_v5.py`)

- **Part:** `P_Bearing_Cap_V5.step` (3.5 mm thick PLA retainer cap, 100% infill, E = 2200 MPa, nu = 0.35).
- **Load:** 50.0 N axial uplift distributed on the 608ZZ outer-ring contact annulus (r = 8.2..11.3 mm), representing **3.27x** the nominal 15.3 N uplift from a 2.0 kg object at r = 100 mm on the unsupported +Y side.
- **Boundary condition:** Fixed at both M3x8 screw head counterbore seats (X = +-16.0 mm, Y = 0).

| Mesh | Element Size lc | Nodes | P2 Tets | Mean gamma Quality | Reaction Rz | Eq. Error | Max Disp | Peak VM (away) | Peak |sigma_zz| (away) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Coarse | 1.8 mm | 1,058 | 3,379 | 0.651 | -50.0000 N | 0.000% | 0.113 mm | 4.656 MPa | 1.621 MPa |
| Fine | 1.2 mm | 2,346 | 8,182 | 0.682 | -50.0000 N | 0.000% | 0.100 mm | 4.527 MPa | 1.602 MPa |
| **Diff** | — | — | — | — | — | — | — | **2.85%** | **1.19%** |

---

## FMEA & Fault Safety Summary

| Failure Mode | Severity | Cause | V5 Design Mitigation |
|---|---|---|---|
| 12 V Li-ion short circuit | High | Pinched wire / reverse polarity | **5 A ATO inline blade fuse** (owned) right at battery + lead; 20 AWG power wiring |
| Platter tipping / lift | High | Heavy object off-center on +Y side | **Dual-608ZZ retained spindle** + M4x40 steel bolt into M4x8x6 brass insert (SF 32x at 2 kg @ 100 mm) |
| PLA motor deck softening | High | Stepper left enabled at high current | Vref = 0.40 V (0.5 A -> 36.4 C max) + **30 s firmware idle auto-disable** + safe boot-disabled state |
| BLE shutter disconnect mid-scan | Medium | Phone sleep / Bluetooth drop | Firmware detects `!bleConnected`, aborts cleanly, and disables A4988 immediately |
| Unwanted motion / user stop | Medium | Wrong command or object shift | Live serial `ABORT` / `STOP` polled every 5 ms during delays and every 64 usteps during moves |
| Phone slip from vise | High | Under-tightened clamp knob | Front retaining lips + bottom ledge + 2 mm EVA foam pads (19x friction margin at 0.5 N*m) |
| Power loss mid-scan | Low | Battery depleted or unplugged | Platter coasts to immediate stop; arm is mechanically pinned by M4x50 lock bolt at 15/35/55/75 deg |

---

## What Only a Physical Test Can Settle (Remaining 6% Uncertainty)

1. **FDM Fit Tuning:** Print `P_Fit_Coupon_V5` first on the Bambu P2S in your exact PLA spool to confirm XY hole compensation for the 608ZZ seats (22.0/22.1/22.2 mm) and heat-set inserts.
2. **Real-World Scan Accuracy:** Verify the modeled **0.38 mm (95%)** error budget by scanning a caliper-measured 40–100 mm matte calibration block after entering `--measured-ruler-mm`.
3. **Motor & Driver Temperature Check:** Confirm A4988 Vref = 0.40 V with a multimeter and verify motor case < 40 C after one 4-pass scan.
