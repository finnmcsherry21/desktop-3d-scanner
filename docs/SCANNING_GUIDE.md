# Scanning guide (Rev 3)

## Install (PC, offline)
1. Python 3.10–3.12: `pip install -r pipeline/requirements.txt`
2. Install **COLMAP** (https://colmap.github.io) and make sure `colmap` is on PATH (CUDA build recommended for dense stereo; CPU works but is slower). Meshroom is an alternative via `--engine meshroom`.
3. Check the install: `python pipeline/scan_to_mesh.py --self-test` → expect `SELF-TEST PASSED`.

## Mount the phone or camera
- **Phone (58 to 95 mm wide, case included):** hook the vise over the back edge of the arm deck and tighten the thumbwheel. Stand the phone on the ledge, turn the side knob until it is firm, and tug the phone before you let go. Use the phone upright so the main camera looks at the object.
- **Camera (up to 750 g):** undo the thumbwheel, lift the vise off, put the foam pad on the deck and screw the camera onto the 1/4"-20 bolt. Add the anti-twist stop with two M3x8 screws if the body can turn. The camera socket must be at least 5.5 mm deep.

![Phone vise and camera mount](mount_modes_closeup.png)

## Choose the angle
The arm locks at **15°, 35°, 55° and 75°**. Hold the arm with one hand, pull the lock knob, swing the arm to the next hole and screw the knob back in.

| Elevation | Best for |
|---|---|
| 15° | Sides of tall objects |
| 35°, 55° | Middle passes |
| 75° | Tops. A phone clears objects up to 218 mm tall; a camera clears up to 154 mm |

## Capture
1. Glue the calibration mat to the platter (see [ASSEMBLY.md](ASSEMBLY.md)). Put the object in the centre, on the mat. Keep part of the marker ring visible from every angle. Keep anything over about 0.55 kg within 80 mm of the centre, or the platter can lift off its rollers.
2. Light: soft, diffuse, even light. Avoid glare, shadows and moving backgrounds. Matte the object if it is shiny or transparent (temporary scanning spray / dry shampoo).
3. Lock phone exposure and focus (tap-and-hold / AE-AF lock). Use the main 1x lens, no digital zoom. Highest resolution JPEG.
4. Connect ESP32 to the PC by USB and pair the phone with **"Scanner Turntable"**. The Bluetooth shutter is for phones; with a camera, use its own shutter or app.
5. Run the capture (prompts you to move the arm between passes):
   ```bash
   python pipeline/scan_to_mesh.py --photos ./photos --out ./scan_out --port auto
   ```
   Each pass takes 36 photos (one every 10°). Move the arm to the **15°, 35°, 55° and 75°** lock holes when prompted.
6. Copy the photos from the phone to `./photos` with a USB cable (copy originals, not compressed chat copies).

## Reconstruct
If capture was already done (photos in `./photos`), run reconstruction only by omitting `--port`:
```bash
python pipeline/scan_to_mesh.py --photos ./photos --out ./scan_out
```
Outputs in `scan_out/`: `scan_metric.stl`, `scan_metric.obj`, plus the reported scale RMS (mm) and bounding box (mm).

Options: `--photos-per-pass 36`, `--settle-ms 800`, `--passes 4`, `--sparse-only`, `--reuse`, `--colmap-bin <path>`.

## Accuracy tips
- Check the printed scale RMS in the log; large values mean blurred photos or a mis-scaled mat (verify the 100 mm ruler).
- More photos help: `--photos-per-pass 60`.
- Featureless, reflective or transparent surfaces reconstruct poorly.
- Do not touch the arm during a pass.
- Verify against a known dimension on the object (calipers) after the first scan.
