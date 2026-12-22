# Desktop Photogrammetry 3D Scanner

Automated motorized turntable + detented multi-height phone arm. The phone camera is triggered over Bluetooth (BLE HID, volume-up) by an ESP32 while the platter steps around; photos are copied to the PC over USB and reconstructed **offline** into a metric STL/OBJ.

- **Scan volume:** Ø240 mm platter, fits a regulation bowling ball (Ø218 mm) and objects up to ~250 mm tall.
- **Accuracy target:** sub-millimetre. Metric scale comes from the printed ArUco calibration mat (12 markers on an exact R = 102.00 mm circle); pipeline self-test recovers scale with **0.0225 mm RMS**. Final accuracy depends on photo sharpness, lighting and texture.
- **Drive:** NEMA 17 -> 20T pinion -> 100T internal ring gear under the platter (5:1), 1/16 microstepping = 0.0225° per microstep at the platter.
- **Camera heights:** arm detents at 10°, 30°, 55°, 75° elevation.
- **Cost to buy:** **$13.78 all-in** (one 20-pack of 608ZZ bearings $6.79 + est. $6.99 shipping); everything else is already in the hardware inventory. See [CAD/BOM.csv](CAD/BOM.csv).

![Assembly](docs/assembly_iso.png)

## Repository layout

| Path | Contents |
|---|---|
| `CAD/DesktopScanner_Assembly.step` | Grouped assembly (Printed Parts / Electronics / Bearings / Bolts-Nuts-Washers / Heat Inserts) |
| `CAD/Parts/*.step` | 11 individual part files (metric) |
| `CAD/DesktopScanner_P2S_PLA_0.4.3mf` | 3-plate Bambu P2S print file, PLA, supports OFF |
| `CAD/BOM.csv` | Have/Buy BOM checked against the hardware tracker |
| `CAD/Assembly_Exploded.png` | Exploded view with callouts |
| `docs/assembly_iso.png`, `docs/assembly_steps.png` | Hero view; build sequence + plate layout |
| `docs/calibration_mat_240mm.pdf/.png` | Printable ArUco calibration mat |
| `docs/electronics_wiring_photo.png` | Photo-based pad-to-pad wiring |
| `firmware/turntable_ble_shutter/` | ESP32 firmware (stepper + BLE shutter + USB serial CLI) |
| `pipeline/scan_to_mesh.py` | Offline photo -> metric STL/OBJ pipeline |
| `scripts/` | CAD generator, 3MF packer, renders, calibration mat, wiring figure, `cad_audit.json` |

## Quick start

1. **Print** `CAD/DesktopScanner_P2S_PLA_0.4.3mf` — see [docs/ASSEMBLY.md](docs/ASSEMBLY.md).
2. **Wire** per [docs/WIRING.md](docs/WIRING.md) and flash `firmware/turntable_ble_shutter/turntable_ble_shutter.ino`.
3. **Scan** and reconstruct — see [docs/SCANNING_GUIDE.md](docs/SCANNING_GUIDE.md):
   ```bash
   pip install -r pipeline/requirements.txt
   python pipeline/scan_to_mesh.py --self-test
   python pipeline/scan_to_mesh.py --photos ./photos --out ./scan_out --port auto
   ```

## Bill of materials (summary)

| Item | Qty | Status |
|---|---|---|
| ESP32 DevKit V1 Type-C, NEMA 17, A4988, LM2596, 1000 µF cap, DC barrel jack, 9–12.6 V pack, USB-C cable, Dupont wires | 1 each | Have |
| M3x8 SHCS (8), M3x6x4.2 heat-set inserts (4), M3 grub screw for pinion (1, reuse from GT2 pulley) | — | Have |
| 608ZZ bearings (8x22x7) | 7 | Have 3, **buy 4** (20-pack) |
| 608ZZ 20-pack, Amazon (ships from Amazon) | 1 | **Buy $6.79** + est. $6.99 shipping |
| PLA filament, calibration mat paper | — | Have |
| **All-in to buy (excl. tax)** | | **$13.78** |

Optional: 12V 2A wall adapter ($7.88) if you don't want to use the battery pack; M3 set-screw kit ($7.99) if no spare grub screw.

## Verification

- Solid interference: **83/83 checks = 0.000 mm³** at each of the 4 arm elevations (10°, 30°, 55°, 75°).
- Gear mesh: 20T/100T, module 1.5, centre distance 60.0 mm; worst interference over a full cycle **0.000 mm³**.
- 3MF: 16 objects on 3 plates (256 × 256 mm), all watertight, flat on Z = 0, inside the plate, 0 overlaps (min gap 3.04 mm).
- Pipeline self-test: 12/12 markers detected, scale RMS 0.0225 mm — **PASSED**.

## CAD note
CAD is delivered as metric STEP with the assembly grouped into hardware folders. Native SolidWorks files (.SLDPRT/.SLDASM) are not included.
