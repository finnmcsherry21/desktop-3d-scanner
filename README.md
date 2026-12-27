# Desktop Photogrammetry 3D Scanner (Rev 2)

Automated motorized turntable + modular right-angle anti-tip frame + clip-in phone cradle with pin-indexed elevation locks. The phone camera is triggered over Bluetooth (BLE HID, Volume Up) by an ESP32 while the platter steps around; photos are copied to the PC over USB and reconstructed **offline** into a metric STL/OBJ.

- **Scan volume:** Ø240 mm platter riding on 6 perimeter `608ZZ` rollers + 1 central `608ZZ` pilot bearing, supporting heavy parts (up to a regulation Ø218 mm bowling ball).
- **Rev 2 mechanical redesign:** Standard, uniform right-angle modular plates (flat 252 × 252 mm base plate, flat bolted walls, bolted motor posts + bridge plate, twin right-angle tower cheeks, flat bolted stabilizer rail + splice plate) — all PLA, zero supports, nominal metric hardware holes (4.20 mm OD for M3 heat-set inserts).
- **Anti-tip stability (verified):** With an empty platter and a 300 g phone at the lowest, most-extended arm position (15°, phone CoM at `Y = -361.0 mm`), the full-assembly center of mass stays at `Y = -94.5 mm` (**285.5 mm behind** the front edge of the stabilizer rail at `Y = -380.0 mm`, and 31.5 mm inside the main base plate front edge; lateral margin `125.6 mm`).
- **Clip-in phone mount & simple angle locks:** A rectangular sliding jaw loaded by a single `#33` rubber band clamps phones up to ~80+ mm wide with one hand. Elevation locks positively at **15°, 35°, 55°, and 75°** using a removable `M4×50` index bolt with a printed thumb knob through four through-holes in the twin tower cheeks (pivoting on a second `M4×50` bolt + M4 nut).
- **Drive & accuracy:** NEMA 17 → 20T pinion → 100T internal ring gear (5:1, module 1.5, 60.0 mm center distance), 1/16 microstepping = `0.0225°`/microstep. ArUco calibration mat self-test recovers scale with **0.0225 mm RMS**.
- **Cost to buy:** **$28.65 all-in** non-Prime (**$21.66** with Prime; **$22.97** non-Prime / **$15.98** Prime if you already have a `#33` rubber band). See [CAD/BOM.csv](CAD/BOM.csv).

![Assembly](docs/assembly_iso.png)

## Repository layout

| Path | Contents |
|---|---|
| `CAD/DesktopScanner_Assembly.step` | Grouped Rev 2 assembly (Printed Parts / Electronics / Bearings / Bolts-Nuts-Washers / Heat Inserts / Rubber Bands) |
| `CAD/Parts/*.step` | 17 individual metric part files |
| `CAD/DesktopScanner_P2S_PLA_0.4.3mf` | 4-plate Bambu P2S print file (25 watertight parts, all PLA, supports OFF, ~1,696 g est.) |
| `CAD/BOM.csv` | Have/Buy BOM checked against Finn's hardware tracker (US vendors + shipping) |
| `CAD/Assembly_Exploded.png` | Rev 2 exploded view with callouts |
| `docs/assembly_iso.png`, `docs/assembly_steps.png` | Hero views (15° & 75°); 6-step build sequence + 4-plate layout |
| `docs/calibration_mat_240mm.pdf/.png` | Printable 1:1 ArUco calibration mat |
| `docs/electronics_wiring_photo.png` | Photo-based pad-to-pad wiring schematic (0 overlapping wires) |
| `docs/ENGINEERING_ANALYSIS.md` | Stress, vibration, settling, heat, torque and power checks, with the scripts in `analysis/` |
| `firmware/turntable_ble_shutter/` | ESP32 firmware (stepper + BLE shutter + USB serial CLI) |
| `pipeline/scan_to_mesh.py` | Offline photo → metric STL/OBJ pipeline |
| `scripts/` | Rev 2 CAD generator, exporter, renders, wiring generator, `cad_audit.json` |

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
| M3×6×4.2 heat-set inserts (27), M3×8 SHCS (6), M3×12 SHCS (6), M3×30 SHCS (2), M4×50 SHCS (2), M4 hex nuts (2), M3 grub screw (1, reuse from GT2 pulley) | — | Have |
| 608ZZ bearings (8×22×7) | 7 | Have 3, **Buy 4** (YAMASO 20-pack, **$6.99**) |
| M3×10 SHCS (walls, motor posts, motor bridge) | 17 | **Buy** (100-pack 304 SS, **$8.99**) |
| Size #33 rubber band (clip-in phone jaw) | 1 | **Buy** (Alliance 1/4 lb box, **$5.68**; skip if on hand) |
| Amazon US shipping (est. non-Prime under $35; $0 with Prime) | — | **$6.99** |
| **All-in to buy (excl. tax)** | | **$28.65** ($21.66 w/ Prime) |

## Verification

- **Solid interference:** 0.000 mm³ across all 4 elevations — 15° (257/257), 35° (262/262), 55° (262/262), and 75° (262/262).
- **Gear mesh:** 20T/100T, module 1.5, center distance 60.0 mm; worst interference over 18 rotation steps = **0.000 mm³**.
- **Anti-tip stability (empty platter + 300 g phone at 15°):** CoM at `(-0.4, -94.5, 81.6) mm`, **285.5 mm** behind the stabilizer front edge (`Y = -380 mm`); even at light 35% PLA fill, CoM is at `Y = -100.3 mm` (279.7 mm margin).
- **3MF:** 25 watertight parts across **4 Bambu P2S plates** (256 × 256 mm), flat on `Z = 0`, 0 overlaps, ~1,695.8 g est. printed PLA.
- **Wiring diagram:** Photo-based pad-to-pad schematic verified with **0 overlapping parallel runs** (11 clean point crossings).
- **Pipeline self-test:** 12/12 ArUco markers detected, scale RMS **0.0225 mm** — PASSED.
