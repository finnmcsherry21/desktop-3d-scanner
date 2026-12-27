# Scanning guide

## Install (PC, offline)
1. Python 3.10–3.12: `pip install -r pipeline/requirements.txt`
2. Install **COLMAP** (https://colmap.github.io) and make sure `colmap` is on PATH (CUDA build recommended for dense stereo; CPU works but is slower). Meshroom is an alternative via `--engine meshroom`.
3. Check the install: `python pipeline/scan_to_mesh.py --self-test` → expect `SELF-TEST PASSED`.

## Capture
1. Glue the calibration mat to the platter (see ASSEMBLY.md). Put the object in the centre, on the mat. Keep part of the marker ring visible from every angle. Keep anything over about 0.7 kg within 80 mm of the centre, or the platter can lift off its rollers.
2. Light: soft, diffuse, even light. Avoid glare, shadows and moving backgrounds. Matte the object if it is shiny or transparent (temporary scanning spray / dry shampoo).
3. Lock phone exposure and focus (tap-and-hold / AE-AF lock). Use the main 1x lens, no digital zoom. Highest resolution JPEG.
4. Connect ESP32 to the PC by USB and pair the phone with **"Scanner Turntable"**.
5. Run the capture (prompts you to move the arm between passes):
   ```bash
   python pipeline/scan_to_mesh.py --photos ./photos --out ./scan_out --port auto
   ```
   Each pass takes 36 photos (one every 10°). Move the arm to the **15°, 35°, 55°, and 75°** M4 index-pin holes when prompted (pull the M4×50 lock knob, rotate the arm, re-insert the lock pin).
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
- Verify against a known dimension on the object (calipers) after the first scan.
