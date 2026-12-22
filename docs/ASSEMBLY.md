# Assembly

See `docs/assembly_steps.png` (build sequence + plate layout) and `CAD/Assembly_Exploded.png`.

## 1. Print (Bambu Lab P2S, 0.4 mm nozzle, Bambu PLA Basic)

Open `CAD/DesktopScanner_P2S_PLA_0.4.3mf` in Bambu Studio. It has 3 plates, 16 objects:

| Plate | Parts |
|---|---|
| 1 | P_Base |
| 2 | P_Platter_240mm (Ø240, integral 100T internal ring gear) |
| 3 | Camera swing arm, camera tower, motor deck, phone clamp slider, snap-fit electronics cover, 20T pinion, pilot pin, pivot pin, 6x roller axle pins |

Settings:
- Filament: Bambu PLA Basic. Nozzle 0.4 mm. Layer height 0.20 mm.
- Walls 4, top/bottom 5 layers, infill 25–40% gyroid (audit mass estimate assumes ~55% effective; solid mass is 1761 g, so expect roughly 0.8–1.0 kg total).
- **Supports: OFF.** Holes are teardrops / 45° features.
- Do not rescale. Hole sizes are nominal; tune fit with XY compensation if needed.
- Estimated printed mass: ~969 g at the audit's 55% assumption.

## 2. Calibration mat
Print `docs/calibration_mat_240mm.pdf` at **100% / Actual size**. Check the 100 mm ruler bar with calipers (must read 100.0 mm). Cut on the Ø240 outline and glue it flat, centred, on top of the platter. Use matte paper (no glare).

## 3. Build sequence
1. **Base + inserts:** heat-set 4x M3x6x4.2 inserts into the motor-deck posts in the base.
2. **Motor + deck:** hang the NEMA 17 under the motor deck with 4x M3x8. Fix the deck to the posts with 4x M3x8 into the inserts.
3. **Pinion + rollers:** press the 20T pinion onto the motor shaft (flat aligned) and lock with the M3 grub screw. Put a 608ZZ on each of the 6 printed roller axle pins and seat the pins in the perimeter brackets. Seat the central 608ZZ in the centre boss.
4. **Platter:** press the Ø8 pilot pin into the platter socket (if not already seated), then lower the platter so the pilot pin enters the central 608ZZ and the ring gear meshes with the pinion. Turn it by hand: it must rotate freely with no binding.
5. **Electronics:** mount ESP32, A4988 and LM2596 in the bay, wire per `docs/WIRING.md`, then snap on the electronics cover.
6. **Tower + arm:** slide the tower shoe down onto the two dovetail rails on the base. Insert the pivot pin through tower and arm hub (split tip snaps through). Fit the phone clamp slider onto the arm's dovetail grooves.

## 4. Checks
- Platter turns smoothly by hand with power off.
- Phone sits firmly in the clamp, lens facing the platter centre.
- Arm clicks into each detent: 10°, 30°, 55°, 75°.
