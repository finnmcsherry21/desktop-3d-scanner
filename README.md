# Desktop 3D scanner (Rev 3)

A motorised turntable with a curved camera arm. An ESP32 turns the platter and fires the phone's shutter over Bluetooth. The photos are rebuilt into a scaled STL or OBJ on your PC, offline.

![Rev 3 with a phone and with a camera](docs/assembly_iso.png)

**Status: designed and checked on the computer. Nothing here has been printed or tested yet.**

## What changed in Rev 3

- **One flowing base.** The flat bolted plates are gone. The base is a round drum that sweeps into a weighted nose, with the electronics and battery hidden inside.
- **One curved arm.** It hangs in a rounded yoke and locks at **15°, 35°, 55° and 75°** with a single bolt.
- **A screw vise instead of a rubber band.** It holds phones **58 to 95 mm** wide, case included. Two padded jaws with front lips and a ledge under the phone keep it in if the knob is not fully tight.
- **A real camera mount.** Take the vise off and the same captive thumbwheel is a standard **1/4"-20** tripod screw for a camera up to **750 g**.

![Phone vise and camera mount](docs/mount_modes_closeup.png)

## Files

| Path | Contents |
|---|---|
| `CAD/DesktopScanner_P2S_PLA_0.4.3mf` | Print file: 6 plates, 24 parts, PLA, no supports |
| `CAD/DesktopScanner_Assembly.step` | Full assembly in 7 groups |
| `CAD/Parts/*.step` | 18 part files |
| `CAD/BOM.csv` | Parts list checked against the hardware tracker |
| `CAD/Assembly_Exploded.png` | Exploded view |
| `docs/ASSEMBLY_GUIDE.pdf` | Picture-only style build guide |
| `docs/ASSEMBLY.md` | The same build in words, with print settings |
| `docs/assembly_ortho.png`, `docs/plate_layout.png` | Dimensions and print plates |
| `docs/ENGINEERING_ANALYSIS.md` | Tipping, strength, clamp, vibration and heat checks |
| `docs/WIRING.md`, `docs/SCANNING_GUIDE.md` | Wiring and use |
| `firmware/`, `pipeline/` | ESP32 firmware and the photo-to-mesh script, unchanged from the previous revision |
| `scripts/scanner_cad.py`, `scripts/params.py` | CAD source and dimensions |
| `archive/rev2/` | Superseded Rev 2 scripts and analysis |

## Quick start

1. Print `CAD/DesktopScanner_P2S_PLA_0.4.3mf`.
2. Build it with [the picture guide](docs/ASSEMBLY_GUIDE.pdf) or [the written steps](docs/ASSEMBLY.md).
3. Wire it from [docs/WIRING.md](docs/WIRING.md) and flash `firmware/turntable_ble_shutter/turntable_ble_shutter.ino`.
4. Scan with [docs/SCANNING_GUIDE.md](docs/SCANNING_GUIDE.md):
   ```bash
   pip install -r pipeline/requirements.txt
   python pipeline/scan_to_mesh.py --self-test
   python pipeline/scan_to_mesh.py --photos ./photos --out ./scan_out --port auto
   ```

## Key numbers

All calculated.

| Item | Value |
|---|---|
| Size with a phone at 15° | 577 x 260 x 347 mm |
| Platter | 240 mm across, 5:1 ring gear, 0.0225° per microstep |
| Tipping at 15°, empty platter | Balance point 135 mm behind the front feet with a 300 g phone, 124 mm with a 750 g camera |
| Phone vise | About 114 N at a firm 0.5 N·m twist; friction alone holds 19 times a 300 g phone's weight |
| Arm with a 750 g camera at 15° | 0.12 mm sag, stress more than 50 times below PLA's strength, first sway mode 14.6 Hz |
| Part overlaps | 0 across 689 pairs, all four angles and both mounts |
| Gear mesh | 0 overlap, 0.14 mm smallest flank gap |
| Print | 1,390 g, about 48 h |
| To buy | $29.96, or $36.95 with non-Prime shipping, before tax |

## Limits

- **Camera at 75°:** objects up to 154 mm tall. A phone at 75° clears a 218 mm ball by 37 mm.
- **Keep the battery in the base.** It is part of the anti-tip weight.
- **Centre heavy objects.** See the off-centre limit in [the engineering notes](docs/ENGINEERING_ANALYSIS.md).
- **Cameras need a manual or app shutter.** The Bluetooth shutter is for phones; check whether your camera accepts it.
