# Engineering analysis

Calculated, not measured. Nothing here has been checked on a built scanner. Scripts: [`analysis/scanner_analysis.py`](../analysis/scanner_analysis.py) (hand calculations) and [`analysis/tower_fea.py`](../analysis/tower_fea.py) (3D FEA of the camera tower).

## Result

The structure is far stronger than it needs to be. The real limits are camera sway after each move, motor heat, and a heavy part placed off centre.

| Check | Result | Limit | Verdict |
|---|---|---|---|
| Tower peak stress, phone at 15° | 0.80 MPa printed parts, 3.6 MPa steel bolts | about 30 MPa PLA | Large margin |
| Phone sag at 15° / 75° | 0.56 mm / 0.17 mm, constant during a pass | None: COLMAP solves the camera pose | OK |
| Tower natural frequencies at 15° | 14.0, 17.5, 38.8, 76.4 Hz | Must settle before the shot | See settling |
| Platter with a 7.26 kg part in the centre | 0.22 mm sag, 0.9 MPa | about 30 MPa | OK |
| Roller contact, 6 / 3 rollers sharing | 12.7 / 17.9 MPa | about 60 MPa | OK |
| Roller axle pin bending | 1.1 MPa | about 30 MPa | OK |
| Part off centre | Platter lifts above 0.73 kg at 80 mm, 0.40 kg at 100 mm | Gravity is the only hold-down | **Limit** |
| Motor torque at 0.5 A | 83 mN·m available, 34 mN·m needed (2.4x) | 2x | OK |
| Motor case, 0.5 A in a 30 °C room | 34 to 37 °C | 57 °C PLA heat deflection | OK |
| Motor case, old 1.0 A setting | 45 to 59 °C | 57 °C | **Fixed** |
| 5 V regulator load | 0.25 A, 0.18 W lost | 2 A | OK |
| Total power | 1.8 W (3.4 W at 1.0 A) | 58 Wh pack | about 26 h |

## Changes made

| Problem | Before | After |
|---|---|---|
| The platter stopped from 4.5°/s in one step | 0.23 mm camera sway; 0.46 to 1.16 s to settle | 0.45°/s stop speed, 40°/s²: 0.04 mm, 0.07 to 0.17 s |
| Sway left at the 0.8 s shot | about 0.56 px at 2 % damping | about 0.10 px |
| Each 10° step was rounded to whole microsteps | A 36-photo turn missed closing by 0.36° | Absolute targets: 0° |
| Motor stayed powered after a scan | Heats the PLA bridge | Off at the end of a scan and after 30 s idle |
| Current limit 0.8 to 1.0 A | Up to 59 °C at the PLA mount | 0.5 A, `Vref` 0.40 V |
| BLE keyboard library | Does not match the ESP32 core this was built with (4.0.0) | Core's own BLE library; nothing to install |

The firmware compiles for the ESP32 Dev Module on core 4.0.0 (1,137,537 bytes, 86 % of program space). It has not been run on a board or paired with a phone.

## Settling and heat

![Settling time and motor temperature](../analysis/plots/settling_and_heat.png)

Worst case: a 7.26 kg part, and a base that is free to twist on the table. Rubber feet or a grippy mat reduce it. The target is 0.03 mm, half a pixel of movement during a 1/60 s exposure.

At 20°/s the motor makes 56 full steps per second. During each ramp it passes the tower's 14, 18 and 39 Hz modes. This cannot blur a photo because the platter is stopped when the shutter fires.

## Camera tower

![Tower stress](../analysis/plots/tower_vm.png)
![First tower mode](../analysis/plots/tower_mode1.png)

Gravity and a 300 g phone, base screws fixed. Refining the mesh from 13 mm (20,072 elements) to 8 mm (37,238) moved the first mode from 14.1 to 14.0 Hz and the sag by 2 %. The base reaction, 6.56 N, matches the modelled weight. The cheek peak rose from 0.70 to 0.80 MPa and sits at a contact edge, so it is not converged. It would have to be wrong by more than 30x to matter.

I also tried two printed ties between the cheeks. They raise the first mode only from 14.0 to 15.9 Hz, so they were not added.

## Watch out for

- **Centre heavy parts.** Keep anything over about 0.7 kg within 80 mm of the centre.
- **Set `Vref` to 0.40 V before the first run.** This assumes R100 sense resistors. Read the resistor on your board: `Vref = 8 × current × resistor`.
- **Raise the current only if it skips.** 0.8 A (`Vref` 0.64 V) gives 3.9x torque margin at 39 to 49 °C.
- **Do not touch the arm during a pass.** Constant sag is harmless; movement between shots is not.

## Assumptions

- PLA modulus 1,650 MPa and 55 % density for a 3-wall, 20 % infill print.
- Motor: 0.40 N·m at 1.7 A, 1.5 to 3 ohm per coil. The label on yours has not been read.
- Damping 2 to 5 % of critical. Rolling and gear friction coefficient 0.02.
- Platter sag uses a plate formula for a solid disc on a continuous ring. Six separate rollers will sag a little more.
- Motor to air heat loss 0.103 W/K, with no credit for heat leaving through the bridge.

## Run it again

```bash
pip install numpy matplotlib
python analysis/scanner_analysis.py
```

The tower FEA also needs `gmsh`, `scikit-fem` and `build123d`. Run `tower_geometry.py`, then `tower_fea.py 0,15,10`.
