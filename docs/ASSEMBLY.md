# Assembly Guide (Rev 2)

![Build sequence and 4-plate layout](assembly_steps.png)

## 1. Printing (`CAD/DesktopScanner_P2S_PLA_0.4.3mf`)
- **Printer / material:** Bambu Lab P2S (256 × 256 mm plates), **all PLA** (Bambu PLA Basic), 0.4 mm nozzle, **supports OFF**.
- **Layout:** **4 plates**, **25 watertight parts** (17 unique STLs), ~1,696 g estimated printed PLA (55% effective fill/walls):
  - **Plate 1 (1 part):** `P_Base_Bottom_Plate` (252 × 252 mm)
  - **Plate 2 (1 part):** `P_Platter_240mm` (Ø240 mm)
  - **Plate 3 (8 parts):** `P_Swing_Arm` (diagonal), `P_Motor_Bridge_Plate`, `P_Electronics_Cover`, `P_Tower_Cheek` (×2), `P_Motor_Post` (×2), `P_Pinion_20T`
  - **Plate 4 (15 parts):** `P_Stabilizer_Rail` (flat), `P_Wall_Back`, `P_Wall_Side` (×2), `P_Cradle_Backplate`, `P_Splice_Plate`, `P_Cradle_Sliding_Jaw`, `P_Lock_Knob`, `P_Roller_Axle_Pin` (×6), `P_Pilot_Pin`
- **Recommended slicer settings:** 0.20 mm layers, 3 walls, 20% gyroid infill (4 walls / 40% infill for `P_Pinion_20T` and `P_Swing_Arm`). All hardware holes are modelled at nominal metric size (4.20 mm OD for M3 heat-set inserts); tune clearances with Bambu Studio XY hole compensation if needed.

## 2. Heat-Set Inserts (27× M3×6×4.2)
Press inserts flush with a soldering iron + M3 insert tip:
- **Base bottom plate (14):** 9 around perimeter for walls, 4 for motor posts, 1 at front splice (`Y = -114 mm`).
- **Stabilizer rail (5):** 1 at rear splice (`Y = -133 mm`), 4 for the twin tower cheek feet.
- **Motor posts (4):** 2 in the top of each motor post for the motor bridge plate.
- **Back wall (2):** 2 on the outside face for the bolt-on electronics cover.
- **Cradle backplate (2):** 2 in the bottom edge for mounting to the swing arm.

## 3. Mechanical Build Sequence
1. **Join base & anti-tip stabilizer rail:** Butt `P_Stabilizer_Rail` against the front edge of `P_Base_Bottom_Plate` and bolt `P_Splice_Plate` across the seam with 2× `M3×12` SHCS.
2. **Motor posts, bridge & NEMA 17:** Bolt the 2× `P_Motor_Post` uprights to the base with 4× `M3×10` SHCS. Bolt the NEMA 17 stepper to the underside of `P_Motor_Bridge_Plate` with 4× `M3×8` SHCS, then bolt the bridge onto the posts with 4× `M3×10` SHCS.
3. **Pinion & 7× 608ZZ bearings:** Slide `P_Pinion_20T` onto the NEMA 17 shaft and lock the M3 grub screw onto the D-flat. Press 1× `608ZZ` into the central pilot seat and mount 6× `608ZZ` perimeter load rollers on the 6× `P_Roller_Axle_Pin` pins.
4. **Walls, electronics & rear cover:** Bolt 2× `P_Wall_Side` and 1× `P_Wall_Back` to the base with 9× `M3×10` SHCS. Wire the ESP32, A4988, LM2596, 1000 µF cap, and DC jack per [WIRING.md](WIRING.md) and bolt `P_Electronics_Cover` onto the rear opening with 2× `M3×8` SHCS.
5. **Drop on the Ø240 mm platter:** Lower `P_Platter_240mm` so its 100T internal ring gear meshes with the 20T pinion and rests on the 6 perimeter rollers; drop `P_Pilot_Pin` into the center bearing. Print `docs/calibration_mat_240mm.pdf` at 100% scale (verify the 100 mm ruler), trim, and glue flat to the platter.
6. **Tower cheeks, swing arm & clip-in phone cradle:**
   - Bolt the 2× `P_Tower_Cheek` plates to the stabilizer rail with 4× `M3×12` SHCS.
   - Pivot `P_Swing_Arm` between the cheeks on 1× `M4×50` SHCS + M4 nut (snug, not binding).
   - Press/glue `P_Lock_Knob` onto the head of the second `M4×50` SHCS; slide it through any of the **4 elevation index holes (15°, 35°, 55°, 75°)** and thread the second M4 nut on the far side when locking for a pass.
   - Bolt `P_Cradle_Backplate` to the arm end with 2× `M3×30` SHCS. Slide `P_Cradle_Sliding_Jaw` into the horizontal backplate slot and loop a single **`#33` rubber band** around the backplate peg and sliding-jaw rear peg. Pull the jaw open, drop the phone in, and release to clip it firmly in place.
