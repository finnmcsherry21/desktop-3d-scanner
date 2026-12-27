# Engineering analysis (Rev 3)

Calculated, not measured. Nothing here has been checked on a built scanner.

| Script | What it does | Output |
|---|---|---|
| [`analysis/scanner_rev3.py`](../analysis/scanner_rev3.py) | Mass, centre of gravity, tipping, index pin, clamp and camera retention, clearances, sight lines | [`rev3_results.json`](../analysis/rev3_results.json) |
| [`analysis/rev3_fea.py`](../analysis/rev3_fea.py) | 3D FEA of the yoke and C-arm with a 750 g camera at 15° | [`rev3_fea.json`](../analysis/rev3_fea.json), [`plots/rev3_arm_stress.png`](../analysis/plots/rev3_arm_stress.png) |
| [`analysis/rev3_jaw_fea.py`](../analysis/rev3_jaw_fea.py) | 3D FEA of the sliding phone-vise jaw | [`rev3_jaw_fea.json`](../analysis/rev3_jaw_fea.json), [`plots/rev3_jaw_stress.png`](../analysis/plots/rev3_jaw_stress.png) |
| [`analysis/scanner_analysis.py`](../analysis/scanner_analysis.py) | Platter, rollers, drive, settling, indexing and power | [`scanner_results.json`](../analysis/scanner_results.json), [`plots/settling_and_heat.png`](../analysis/plots/settling_and_heat.png) |
| [`scripts/verify.py`](../scripts/verify.py) | Exact solid interference checks and gear mesh | [`interference.json`](../analysis/interference.json) |

## Result

The structure is far stronger than it needs to be. The real limits are a heavy part placed off centre, camera clearance at 75°, and keeping the battery in the base.

| Check | Result | Limit | Verdict |
|---|---|---|---|
| Arm and yoke, 750 g camera at 15°, 1 g | 0.115 mm sag at the camera; peak 0.56 MPa in the arm, 0.45 MPa in the yoke, 6.2 MPa in the steel bolts | 31 MPa PLA across layers | Safety factor 55 (arm), 70 (yoke) |
| Arm natural frequencies | 14.6, 18.0, 56.0, 74.0 Hz | Must settle before the shot | See settling |
| Phone-vise jaw at 114 N (0.5 N·m on the knob) | Peak 4.7 MPa; jaw opens 0.26 mm | 31 MPa | Safety factor 6.6; 3.3 N·m would reach 31 MPa |
| Phone held by friction, 0.2 / 0.5 N·m on the knob | 23 N / 57 N slide-out resistance | 2.9 N for a 300 g phone | Safety factor 7.7 / 19.4 (3.9 / 9.7 against a 2 g jolt) |
| Clamp screw | Self-locking for friction coefficients 0.25 and 0.4 | Must not unwind | OK |
| Camera on the 1/4"-20 thumbwheel, 0.3 N·m | 236 N preload; holding moment 4,488 N·mm | 279 N·mm tipping moment, worst case | Safety factor 16.1 |
| Angle-lock bolt, 750 g camera | 37.3 N on the bolt; 2.3 MPa shear, 1.2 MPa bearing in the yoke ear | Steel / PLA | OK. Hole play can drop the camera up to 2.5 mm when the bolt is loose |
| Tipping at 15°, 300 g phone | Balance point 135 mm behind the front feet; 69 mm from the nearest edge | 0 | OK |
| Tipping at 15°, 750 g camera | Balance point 124 mm behind the front feet; 66 mm from the nearest edge | 0 | OK |
| Same, without the battery and motor | 101 mm (phone), 91 mm (camera) | 0 | Still stable, but keep the battery in |
| Platter with a 7.26 kg part in the centre | 0.22 mm sag, 0.88 MPa (plate formula) | about 31 MPa | OK |
| Roller contact, 6 / 3 rollers sharing | 12.6 / 17.8 MPa | about 60 MPa | OK |
| Roller axle pin bending | 1.1 MPa | about 31 MPa | OK |
| Part off centre | Platter lifts above 0.55 kg at 80 mm, 0.30 kg at 100 mm | Gravity is the only hold-down | **Limit** |
| Motor torque at 0.5 A | 83 mN·m available, 34 mN·m needed (2.5x) | 2x | OK |
| Motor case, 0.5 A in a 30 °C room | 34 to 37 °C | 57 °C PLA heat deflection | OK |
| Motor case, old 1.0 A setting | 45 to 59 °C | 57 °C | Avoid |
| 5 V regulator load | 0.25 A, 0.18 W lost | 2 A | OK |
| Total power | 1.8 W | 58 Wh pack | about 26 h |
| Part overlaps | 0 over 689 static pairs and 251 sweep checks (arm travel 15° to 75° in 5° steps, both mounts, vise at 58, 66, 71.3, 85 and 95 mm) | 0 | OK |
| Gear mesh, 36 steps | 0 overlap, smallest flank gap 0.141 mm, centre distance 60.0 mm | 0 | OK |

## Size and clearance

- Overall with a 160 x 77 mm phone at 15°: 577 mm deep, 260 mm wide, 347 mm tall. The base alone is 422 mm deep and 114 mm tall; the platter top is 78.5 mm above the desk.
- Gap between the device and a 218 mm ball on the platter:

| Elevation | Phone | Camera |
|---|---|---|
| 15° | 86 mm | 86 mm |
| 35° | 84 mm | 84 mm |
| 55° | 72 mm | 39 mm |
| 75° | 37 mm | −37 mm (hits) |

- At 75° a phone clears objects up to 218 mm tall; a camera clears objects up to 154 mm tall. Use 55° or lower for tall objects with a camera.
- The vise jaws leave the phone's main camera a clear view: 41.8° half-angle for a 147 mm phone and 47.9° for a 163 mm phone, against 36.9° needed.
- The 1/4"-20 bolt stands 4.4 mm above the deck (4.9 mm when pulled tight). Camera sockets must be at least 5.5 mm deep.

## Tipping

The nose reaches forward under the arm, and the 295 g battery pack in the nose adds anti-tip weight. Margins are measured from the balance point to the front support line, 264 mm in front of the platter axis.

| Elevation | Phone 300 g: front margin | Camera 750 g: front margin |
|---|---|---|
| 15° | 135 mm | 124 mm |
| 35° | 153 mm | 147 mm |
| 55° | 175 mm | 175 mm |
| 75° | 198 mm | 203 mm |

At 15° with a phone, a 12 N pull forward on the phone, or a 23 N push down on it, would tip the scanner. With a camera the figures are 13 N and 43 N.

## Arm and yoke

![Yoke and C-arm stress](../analysis/plots/rev3_arm_stress.png)

Gravity and a 750 g camera at 15°, base fixed. Refining the mesh from 10 mm (27,219 elements) to 8 mm (37,822) moved the sag from 0.114 to 0.115 mm and the first mode stayed at 14.6 Hz. The base reaction, 13.7 N, matches the modelled weight. The arm peak is 0.56 MPa, so the safety factor against 31 MPa is 55.

## Phone vise

![Vise jaw stress](../analysis/plots/rev3_jaw_stress.png)

The jaw is loaded with the 114 N clamp force from a firm 0.5 N·m twist. The tongue is held only at its threaded end in the model, so the bending is overstated: in the scanner the vise body also guides the tongue. Peak stress is 4.7 MPa on the fine mesh (16,509 elements), a safety factor of 6.6. The foam pads spread the load on the phone.

## Settling and heat

![Settling time and motor temperature](../analysis/plots/settling_and_heat.png)

Worst case: a 7.26 kg part, and a base that is free to twist on the table. Rubber feet or a grippy mat reduce it. The target is 0.03 mm, half a pixel of movement during a 1/60 s exposure.

| Stop | Initial sway | Time to settle, 2 % / 5 % damping | Sway left at the 0.8 s shot, 2 % damping |
|---|---|---|---|
| Old: 4.5°/s in one step | 0.19 mm | 1.01 s / 0.40 s | 0.44 px |
| Now: 0.45°/s, 40°/s² | 0.033 mm | 0.05 s / 0.02 s | 0.08 px |

Each 10° step used to be rounded to whole microsteps, so a 36-photo turn missed closing by 0.36°. Absolute targets now close the turn exactly.

At 20°/s the motor makes 56 full steps per second. During each ramp it passes the arm's 14.6, 18 and 56 Hz modes. This cannot blur a photo because the platter is stopped when the shutter fires.

## Watch out for

- **Centre heavy parts.** Keep anything over about 0.55 kg within 80 mm of the centre, and anything over 0.30 kg within 100 mm.
- **Keep the battery in the base.** It is part of the anti-tip weight.
- **Camera at 75°.** Only objects up to 154 mm tall fit.
- **Set `Vref` to 0.40 V before the first run.** This assumes R100 sense resistors. Read the resistor on your board: `Vref = 8 × current × resistor`.
- **Raise the current only if it skips.** 0.8 A (`Vref` 0.64 V) gives 3.9x torque margin at 39 to 49 °C.
- **Hold the arm before pulling the lock bolt.** Without the bolt the arm swings freely.
- **Do not touch the arm during a pass.** Constant sag is harmless; movement between shots is not.

## Assumptions

- PLA modulus 1,650 MPa for the platter and rollers; the printed arm, yoke and jaw use 60 % of the 2,750 MPa bending modulus. Strength limit 31 MPa across layers.
- Motor: 0.40 N·m at 1.7 A, 1.5 to 3 ohm per coil. The label on yours has not been read.
- Damping 2 to 5 % of critical. Rolling and gear friction coefficient 0.02.
- Phone 300 g, camera 750 g, battery pack 295 g.
- Platter sag uses a plate formula for a solid disc on a continuous ring. Six separate rollers will sag a little more.
- Motor to air heat loss 0.103 W/K, with no credit for heat leaving through the deck.

## Run it again

```bash
pip install numpy matplotlib
python analysis/scanner_analysis.py
python scripts/verify.py
```

The 3D FEA also needs `gmsh`, `scikit-fem` and `cadquery`. Run `scanner_rev3.py`, then `rev3_fea.py` and `rev3_jaw_fea.py`.
