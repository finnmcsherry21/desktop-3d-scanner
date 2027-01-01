# Print Guide V5 — Desktop 3D Scanner (Bambu Lab P2S)

- **Printer:** Bambu Lab P2S (256 x 256 mm bed), **0.4 mm nozzle**, **PLA Basic only**.
- **Supports:** **OFF** for all 6 plates (zero supports required).
- **Layer height:** 0.20 mm, gyroid infill (zig-zag/rectilinear for 100% parts), seam aligned away from bearing/gear faces.
- **Step 0 (Print First!):** Print `P_Fit_Coupon_V5` (on Plate 6 or standalone `CAD/Parts/P_Fit_Coupon_V5.step`, ~20 min) to verify 608ZZ bearing fit (22.0 / 22.1 / 22.2 mm bores) and M2/M3/M4 heat-set insert holes, and tune **XY Hole Compensation** in Bambu Studio if needed.

| Plate | Part | Qty | Size (mm) | Walls | Infill | Watertight | Overhang >50 deg (mm2) |
|---:|---|---:|---|---:|---:|---|---:|
| 1 | `P_Base_Front_V5` | 1 | 243.1 x 245.9 x 114.0 | 4 | 20% | Yes | 1202.9 (hole ceilings) |
| 1 | `P_Splice_Bar_V5` | 2 | 48.0 x 32.0 x 8.5 | 4 | 30% | Yes | 0.0 |
| 1 | `P_Motor_Deck_V5` | 1 | 68.0 x 50.0 x 5.0 | 4 | 30% | Yes | 0.0 |
| 2 | `P_Base_Rear_V5` | 1 | 260.0 x 175.9 x 78.0 | 4 | 20% | Yes | 889.0 (vents/holes) |
| 3 | `P_Platter_240mm_V5` | 1 | 240.0 x 239.9 x 17.5 | 4 | 25% | Yes | 0.0 |
| 4 | `P_Arm_R_V5` | 1 | 154.5 x 267.0 x 28.0 | 5 | 40% | Yes | 132.4 |
| 4 | `P_Arm_L_V5` | 1 | 154.5 x 267.0 x 28.0 | 5 | 40% | Yes | 195.7 |
| 5 | `P_Battery_Hatch_V5` | 1 | 77.3 x 81.7 x 10.0 | 3 | 20% | Yes | 498.2 |
| 5 | `P_Vise_Body_V5` | 1 | 77.0 x 48.7 x 68.0 | 5 | 40% | Yes | 257.0 |
| 5 | `P_Vise_Jaw_V5` | 1 | 61.0 x 48.7 x 72.0 | 5 | 40% | Yes | 237.7 |
| 5 | `P_Vise_Shoe_V5` | 1 | 38.0 x 36.0 x 12.0 | 5 | 50% | Yes | 95.4 |
| 6 | `P_Clamp_Screw_V5` | 1 | 27.5 x 27.5 x 75.0 | 5 | 50% | Yes | 714.6 (45 deg threads) |
| 6 | `P_Lock_Knob_V5` | 1 | 29.6 x 29.6 x 13.0 | 4 | 40% | Yes | 0.0 |
| 6 | `P_Thumbwheel_V5` | 1 | 33.7 x 33.7 x 15.4 | 5 | 50% | Yes | 110.6 |
| 6 | `P_Camera_Stop_V5` | 1 | 56.0 x 47.5 x 17.7 | 4 | 40% | Yes | 0.0 |
| 6 | `P_Pinion_20T_V5` | 1 | 32.7 x 32.7 x 15.2 | 5 | 50% | Yes | 12.4 |
| 6 | `P_Pilot_Pin_V5` *(NEW)* | 1 | 11.4 x 11.4 x 28.1 | 5 | 100% | Yes | 52.5 |
| 6 | `P_Bearing_Cap_V5` *(NEW)* | 1 | 43.0 x 29.0 x 3.5 | 5 | 100% | Yes | 0.0 |
| 6 | `P_Inner_Spacer_V5` *(NEW)* | 1 | 11.4 x 11.4 x 5.0 | 5 | 100% | Yes | 0.0 |
| 6 | `P_Outer_Spacer_V5` *(NEW)* | 1 | 21.8 x 21.8 x 5.0 | 5 | 100% | Yes | 0.0 |
| 6 | `P_Axle_Pin_V5` | 6 | 7.9 x 7.9 x 16.0 | 5 | 100% | Yes | 0.0 |
| 6 | `P_Fit_Coupon_V5` *(NEW)* | 1 | 114.0 x 32.0 x 11.5 | 4 | 25% | Yes | 0.0 |

**Files:** Combined 6-plate project `CAD/DesktopScanner_P2S_PLA_0.4_V5.3mf` and individual plates `CAD/DesktopScanner_Plate01..06_P2S_PLA_0.4_V5.3mf`.
