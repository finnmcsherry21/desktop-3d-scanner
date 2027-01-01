# Sub-Millimeter Accuracy Error Budget & Calibration Procedure (V5)

![Accuracy Error Budget V5](../analysis/plots/accuracy_budget_v5.png)

## 1. Error Budget Model (100 mm Matte Textured Object, 4 Passes)

Assumptions: 12 MP phone main 1x lens (~26 mm eq., 4032x3024 px, 68 deg HFOV), arm working distance **D = 320 mm** -> Ground Sampling Distance (**GSD**) = **0.107 mm/px**.

| Error Source | 1-Sigma (mm) | Notes & Physical Mechanism |
|---|---:|---|
| Dense MVS triangulation (36 photos/pass) | 0.150 | COLMAP PatchMatch surface noise (~1.4x GSD across ~165 mm effective stereo baseline); drops to **0.110 mm** at 60 photos/pass |
| Surface texture & lighting (matte diffused) | 0.080 | Assumes soft diffuse lighting and matte surface (or temporary scanning spray / dry shampoo on glossy parts) |
| Lens distortion residual (locked focus) | 0.060 | COLMAP OPENCV radial model (k1, k2) with AE/AF locked on 1x main lens |
| Mat flatness (glued matte paper) | 0.050 | Matte paper glued smoothly to the flat Z=78.5 mm V5 platter |
| **Caliper-verified mat scale (100 mm bar)** | **0.030** | Digital caliper measurement (+-0.03 mm) passed via `--measured-ruler-mm` *(uncalibrated home printer = **0.400 mm**!)* |
| ArUco corner detection (12 markers, 48 corners) | 0.020 | Subpixel corner refinement across 12 DICT_4X4_50 markers at R = 102.00 mm |
| Settling vibration blur (800 ms settle) | 0.020 | Arm 14.6 Hz mode decays to <0.015 mm (<0.14 px) before shutter fires |
| Turntable angular error & platter runout | 0.010 | **Rigid-mat SfM invariance:** object + ArUco mat rotate rigidly together, so COLMAP solves per-image poses independently of small angular/runout errors; V5 firmware **+5 deg pre-wind** removes 0.23 deg gear backlash |
| **Total RSS (1-sigma, calibrated, 36/pass)** | **0.192 mm** | **95% bound (1.96 sigma): 0.376 mm** (Monte Carlo 95th percentile: **0.379 mm**) |
| **Total RSS (1-sigma, calibrated, 60/pass)** | **0.162 mm** | **95% bound (1.96 sigma): 0.318 mm** |
| *Uncalibrated home printer (no caliper check)* | *0.443 mm* | *95% bound: **0.868 mm** — printer scaling dominates!* |

## 2. Step-by-Step Calibration & Verification Procedure

1. **Print the Calibration Mat:** Print `docs/calibration_mat_240mm.pdf` at **100% / Actual Size** (no 'Fit to Page') on matte paper. Glue it smoothly onto the V5 platter with a glue stick, pressing out any air bubbles.
2. **Measure the 100 mm Scale Bar (Critical!):** Use digital calipers to measure the printed 100.00 mm reference bar on the mat three times and average the result (e.g., `99.65 mm`). Record this number.
3. **Lock Phone Camera Settings:** Mount the phone upright in the vise. Use the **1x main lens** (no ultra-wide, no digital zoom, no macro auto-switching). Tap-and-hold to lock **AE/AF** at the object's center. Use soft, even, diffused lighting.
4. **Matte Glossy or Featureless Parts:** Lightly dust shiny, dark, or transparent parts with dry shampoo or removable scanning spray.
5. **Run Calibrated Capture & Reconstruction:**
   ```bash
   python pipeline/scan_to_mesh.py --photos ./photos --out ./scan_out --port auto \
     --photos-per-pass 36 --settle-ms 800 --measured-ruler-mm 99.65
   ```
   *(For maximum precision ~0.32 mm 95% bound, use `--photos-per-pass 60`.)*
6. **Verify Against a Known Reference Object (First Scan):**
   - Place a known-dimension matte block (e.g., a 40x40x40 mm printed calibration cube measured with calipers) at the center of the mat.
   - Check the log output: **Scale RMS** must be **< 0.15 mm**.
   - Measure 3 orthogonal dimensions of `scan_out/scan_metric.stl` in MeshLab/Bambu Studio and compare against calipers. Target: **< 0.50 mm** error on all 3 axes.
