#!/usr/bin/env python3
"""Desktop photogrammetry scanner - one-click local offline photo -> metric mesh pipeline.

Typical use (one click):
    python pipeline/scan_to_mesh.py --photos ./photos --out ./scan_out --port auto

What it does:
  1. (optional) drives the ESP32 turntable over USB serial through 4 elevation passes
     (you move the detented camera arm to 15/35/55/75 deg between passes when prompted)
  2. ingests phone photos (JPEG / PNG / HEIC), converts HEIC to JPEG
  3. detects the printed DICT_4X4_50 ArUco ring (12 markers, centres at R = 102.00 mm) and
     computes the metric scale (mm per reconstruction unit)
  4. runs local offline COLMAP (default) or Meshroom (--engine meshroom)
  5. applies the metric scale, levels + clips the turntable plane, removes floaters
  6. prints scale RMS (mm) and bounding box (mm); writes scan_metric.stl + scan_metric.obj

Self-test (no hardware, no COLMAP needed):
    python pipeline/scan_to_mesh.py --self-test
"""
from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

ARUCO_DICT_NAME = "DICT_4X4_50"
N_MARKERS = 12
MARKER_RING_RADIUS_MM = 102.00
MARKER_SIZE_MM = 22.00
RULER_LENGTH_MM = 100.00
ELEVATIONS_DEG = [15.0, 35.0, 55.0, 75.0]
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".heic", ".heif", ".tif", ".tiff"}


def log(msg: str) -> None:
    print(f"[scan] {msg}", flush=True)


# ----------------------------------------------------------------------------------------------
# Photos
# ----------------------------------------------------------------------------------------------
def ingest_photos(src: Path, dst: Path) -> list[Path]:
    """Copy/convert photos into dst as JPEG/PNG readable by COLMAP. Returns output paths."""
    dst.mkdir(parents=True, exist_ok=True)
    out = []
    files = sorted(p for p in src.rglob("*") if p.suffix.lower() in IMAGE_EXTS)
    for i, p in enumerate(files):
        ext = p.suffix.lower()
        if ext in {".heic", ".heif"}:
            try:
                from pillow_heif import register_heif_opener
                from PIL import Image
                register_heif_opener()
                im = Image.open(p).convert("RGB")
                q = dst / f"img_{i:04d}.jpg"
                im.save(q, quality=96)
            except ImportError as e:
                raise SystemExit("HEIC photos need pillow-heif: pip install pillow-heif") from e
        else:
            q = dst / f"img_{i:04d}{'.jpg' if ext in {'.jpg', '.jpeg'} else ext}"
            shutil.copy2(p, q)
        out.append(q)
    return out


# ----------------------------------------------------------------------------------------------
# ArUco metric scale
# ----------------------------------------------------------------------------------------------
def marker_ring_layout(ruler_mm: float = RULER_LENGTH_MM) -> dict[int, np.ndarray]:
    """Marker ID -> centre (x, y) in mm on the mat (ID 0 at +Y/top, clockwise as printed)."""
    layout = {}
    for i in range(N_MARKERS):
        a = math.radians(90.0 - i * 360.0 / N_MARKERS)
        layout[i] = np.array([(MARKER_RING_RADIUS_MM * (ruler_mm / RULER_LENGTH_MM)) * math.cos(a), (MARKER_RING_RADIUS_MM * (ruler_mm / RULER_LENGTH_MM)) * math.sin(a)])
    return layout


def detect_markers(image_path: Path) -> dict[int, np.ndarray]:
    """Return {marker_id: 4x2 corner pixels} for DICT_4X4_50 markers in the image."""
    import cv2
    img = cv2.imread(str(image_path), cv2.IMREAD_GRAYSCALE)
    if img is None:
        return {}
    dic = cv2.aruco.getPredefinedDictionary(getattr(cv2.aruco, ARUCO_DICT_NAME))
    params = cv2.aruco.DetectorParameters()
    params.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
    det = cv2.aruco.ArucoDetector(dic, params)
    found: dict[int, np.ndarray] = {}
    # very large images can defeat adaptive thresholding; try the native size and downscales
    long_side = max(img.shape)
    base = 1600.0 / long_side if long_side > 1600 else 1.0
    order = []
    for sc in (base, 1.0, base * 0.5, 0.5, 0.25):
        if sc not in order:
            order.append(sc)
    for scale in order:
        im = img if scale == 1.0 else cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        corners, ids, _ = det.detectMarkers(im)
        if ids is None:
            continue
        for c, i in zip(corners, ids.flatten()):
            i = int(i)
            if 0 <= i < N_MARKERS and i not in found:
                found[i] = c.reshape(4, 2).astype(np.float64) / scale
        if len(found) >= N_MARKERS:
            break
    return found


def scale_from_marker_distances(points3d: dict[int, np.ndarray]) -> tuple[float, float, int]:
    """Estimate mm-per-unit from reconstructed marker centres.

    points3d: marker id -> 3D centre in reconstruction units.
    Uses all pairwise distances between known markers vs. their true distances on the R=102 mm ring.
    Returns (scale_mm_per_unit, rms_mm, n_pairs).
    """
    layout = marker_ring_layout(float(os.environ.get("SCAN_RULER_MM", RULER_LENGTH_MM)))
    ids = sorted(i for i in points3d if i in layout)
    num, den, pairs = 0.0, 0.0, []
    for a in range(len(ids)):
        for b in range(a + 1, len(ids)):
            i, j = ids[a], ids[b]
            d_model = float(np.linalg.norm(points3d[i] - points3d[j]))
            d_true = float(np.linalg.norm(layout[i] - layout[j]))
            if d_model <= 0:
                continue
            pairs.append((d_model, d_true))
            num += d_model * d_true
            den += d_model * d_model
    if not pairs or den == 0:
        raise RuntimeError("Need at least two reconstructed ArUco markers to compute scale")
    s = num / den
    rms = math.sqrt(sum((s * dm - dt) ** 2 for dm, dt in pairs) / len(pairs))
    return s, rms, len(pairs)


# ----------------------------------------------------------------------------------------------
# COLMAP model I/O (text format)
# ----------------------------------------------------------------------------------------------
def read_images_txt(path: Path) -> dict[str, dict]:
    """Parse COLMAP images.txt -> {name: {'R': 3x3, 't': 3, 'points': [(x, y, point3D_id)]}}"""
    images = {}
    lines = [l.strip() for l in path.read_text().splitlines() if l.strip() and not l.startswith("#")]
    for k in range(0, len(lines), 2):
        parts = lines[k].split()
        qw, qx, qy, qz = map(float, parts[1:5])
        t = np.array(list(map(float, parts[5:8])))
        name = parts[9]
        pts = []
        if k + 1 < len(lines):
            vals = lines[k + 1].split()
            for j in range(0, len(vals) - 2, 3):
                pts.append((float(vals[j]), float(vals[j + 1]), int(vals[j + 2])))
        images[name] = {"R": quat_to_rot(qw, qx, qy, qz), "t": t, "points": pts}
    return images


def quat_to_rot(w, x, y, z) -> np.ndarray:
    n = math.sqrt(w * w + x * x + y * y + z * z) or 1.0
    w, x, y, z = w / n, x / n, y / n, z / n
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ])


def read_points3d_txt(path: Path) -> dict[int, np.ndarray]:
    pts = {}
    for l in path.read_text().splitlines():
        if not l.strip() or l.startswith("#"):
            continue
        p = l.split()
        pts[int(p[0])] = np.array([float(p[1]), float(p[2]), float(p[3])])
    return pts


def marker_centres_from_colmap(sparse_txt: Path, image_dir: Path, max_px: float = 6.0) -> dict[int, np.ndarray]:
    """For each marker, gather triangulated COLMAP points whose observations fall near the marker
    centre in the images; robust centre = median. Returns id -> xyz (model units)."""
    images = read_images_txt(sparse_txt / "images.txt")
    pts3d = read_points3d_txt(sparse_txt / "points3D.txt")
    samples: dict[int, list[np.ndarray]] = {}
    for name, im in images.items():
        p = image_dir / name
        if not p.exists():
            continue
        marks = detect_markers(p)
        if not marks:
            continue
        obs = [(x, y, pid) for (x, y, pid) in im["points"] if pid >= 0 and pid in pts3d]
        if not obs:
            continue
        obs_xy = np.array([[o[0], o[1]] for o in obs])
        for mid, corners in marks.items():
            c = corners.mean(axis=0)
            side = float(np.mean([np.linalg.norm(corners[k] - corners[(k + 1) % 4]) for k in range(4)]))
            radius = max(max_px, 0.35 * side)
            d = np.linalg.norm(obs_xy - c[None, :], axis=1)
            for k in np.where(d < radius)[0]:
                samples.setdefault(mid, []).append(pts3d[obs[k][2]])
    centres = {}
    for mid, arr in samples.items():
        if len(arr) >= 3:
            centres[mid] = np.median(np.array(arr), axis=0)
    return centres


def fit_plane(points: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    c = points.mean(axis=0)
    _, _, vt = np.linalg.svd(points - c)
    n = vt[-1]
    return c, n / np.linalg.norm(n)


# ----------------------------------------------------------------------------------------------
# Reconstruction engines
# ----------------------------------------------------------------------------------------------
def run_colmap(image_dir: Path, work: Path, colmap_bin: str = "colmap", dense: bool = True) -> tuple[Path, Path]:
    """Run COLMAP locally. Returns (sparse_txt_dir, mesh_path)."""
    if shutil.which(colmap_bin) is None:
        raise SystemExit(f"COLMAP executable '{colmap_bin}' not found. Install COLMAP (https://colmap.github.io) "
                         "or use --engine meshroom.")
    db = work / "database.db"
    sparse = work / "sparse"
    sparse.mkdir(parents=True, exist_ok=True)

    def run(args):
        log("colmap " + " ".join(args))
        subprocess.run([colmap_bin] + args, check=True)

    run(["feature_extractor", "--database_path", str(db), "--image_path", str(image_dir),
         "--ImageReader.single_camera", "1"])
    run(["exhaustive_matcher", "--database_path", str(db)])
    run(["mapper", "--database_path", str(db), "--image_path", str(image_dir), "--output_path", str(sparse)])
    models = sorted(p for p in sparse.iterdir() if p.is_dir())
    if not models:
        raise SystemExit("COLMAP could not reconstruct the scene (too few matches).")
    best = max(models, key=lambda p: (p / "points3D.bin").stat().st_size if (p / "points3D.bin").exists() else 0)
    txt = work / "sparse_txt"
    txt.mkdir(exist_ok=True)
    run(["model_converter", "--input_path", str(best), "--output_path", str(txt), "--output_type", "TXT"])
    mesh = work / "dense_mesh.ply"
    if dense:
        dense_dir = work / "dense"
        run(["image_undistorter", "--image_path", str(image_dir), "--input_path", str(best),
             "--output_path", str(dense_dir), "--output_type", "COLMAP"])
        run(["patch_match_stereo", "--workspace_path", str(dense_dir)])
        fused = dense_dir / "fused.ply"
        run(["stereo_fusion", "--workspace_path", str(dense_dir), "--output_path", str(fused)])
        run(["poisson_mesher", "--input_path", str(fused), "--output_path", str(mesh)])
    else:
        shutil.copy2(txt / "points3D.txt", work / "points.txt")
        mesh = txt / "points3D.txt"
    return txt, mesh


def run_meshroom(image_dir: Path, work: Path, meshroom_bin: str = "meshroom_batch") -> tuple[Path | None, Path]:
    if shutil.which(meshroom_bin) is None:
        raise SystemExit(f"Meshroom executable '{meshroom_bin}' not found.")
    out = work / "meshroom_out"
    subprocess.run([meshroom_bin, "--input", str(image_dir), "--output", str(out)], check=True)
    meshes = sorted(out.rglob("*.obj")) + sorted(out.rglob("*.ply"))
    if not meshes:
        raise SystemExit("Meshroom produced no mesh")
    return None, meshes[-1]


# ----------------------------------------------------------------------------------------------
# Mesh clean-up
# ----------------------------------------------------------------------------------------------
def load_mesh(path: Path):
    import trimesh
    if path.suffix.lower() == ".txt":
        pts = np.array(list(read_points3d_txt(path).values()))
        return trimesh.points.PointCloud(pts)
    return trimesh.load(str(path), force="mesh", process=False)


def level_and_clip(mesh, plane_pts: np.ndarray | None, marker_pts: np.ndarray | None, margin_mm: float = 1.0):
    """Rotate so the turntable plane is horizontal (z=0) and remove everything below it.
    Plane is fitted to marker centres (they lie on the mat). Object side is the side with more geometry."""
    import trimesh
    if plane_pts is None or len(plane_pts) < 3:
        return mesh
    c, n = fit_plane(plane_pts)
    v = np.asarray(mesh.vertices)
    d = (v - c) @ n
    if np.sum(d > 0) < np.sum(d < 0):
        n = -n
        d = -d
    # rotation taking n -> +Z
    z = np.array([0.0, 0.0, 1.0])
    axis = np.cross(n, z)
    s = np.linalg.norm(axis)
    if s > 1e-9:
        axis /= s
        ang = math.atan2(s, float(np.dot(n, z)))
        R = rotation_matrix(axis, ang)
    else:
        R = np.eye(3) if np.dot(n, z) > 0 else np.diag([1.0, -1.0, -1.0])
    T = np.eye(4)
    T[:3, :3] = R
    mesh = mesh.copy()
    mesh.apply_translation(-c)
    mesh.apply_transform(T)
    if isinstance(mesh, trimesh.Trimesh) and len(mesh.faces):
        try:
            mesh = mesh.slice_plane([0, 0, margin_mm], [0, 0, 1], cap=True)
        except Exception as e:  # capping needs shapely; fall back to face filtering
            log(f"slice_plane cap failed ({e}); filtering faces instead")
            keep = (mesh.triangles[:, :, 2] > margin_mm).all(axis=1)
            mesh.update_faces(keep)
            mesh.remove_unreferenced_vertices()
    else:
        mesh = mesh[np.asarray(mesh.vertices)[:, 2] > margin_mm]
    return mesh


def rotation_matrix(axis: np.ndarray, angle: float) -> np.ndarray:
    x, y, z = axis
    c, s = math.cos(angle), math.sin(angle)
    C = 1 - c
    return np.array([
        [c + x * x * C, x * y * C - z * s, x * z * C + y * s],
        [y * x * C + z * s, c + y * y * C, y * z * C - x * s],
        [z * x * C - y * s, z * y * C + x * s, c + z * z * C],
    ])


def remove_floaters(mesh, keep_ratio: float = 0.02):
    import trimesh
    if not isinstance(mesh, trimesh.Trimesh) or len(mesh.faces) == 0:
        return mesh
    try:
        comps = mesh.split(only_watertight=False)
    except Exception:
        comps = mesh.split(only_watertight=False, repair=False)
    if len(comps) <= 1:
        return mesh
    comps = sorted(comps, key=lambda m: len(m.faces), reverse=True)
    biggest = len(comps[0].faces)
    kept = [m for m in comps if len(m.faces) >= keep_ratio * biggest]
    log(f"components: {len(comps)} -> kept {len(kept)}")
    return trimesh.util.concatenate(kept)


# ----------------------------------------------------------------------------------------------
# Turntable control over USB serial
# ----------------------------------------------------------------------------------------------
def find_serial_port() -> str | None:
    try:
        from serial.tools import list_ports
    except ImportError:
        return None
    for p in list_ports.comports():
        desc = f"{p.description} {p.manufacturer or ''}".lower()
        if any(k in desc for k in ("cp210", "ch340", "ch9102", "usb serial", "esp32", "uart")):
            return p.device
    ports = list(list_ports.comports())
    return ports[0].device if ports else None


def capture_passes(port: str, photos_per_pass: int, settle_ms: int, passes: int, interactive: bool = True) -> None:
    import serial
    port = find_serial_port() if port == "auto" else port
    if not port:
        raise SystemExit("No serial port found for the ESP32 turntable.")
    log(f"connecting to turntable on {port}")
    with serial.Serial(port, 115200, timeout=5) as ser:
        time.sleep(2.0)
        ser.reset_input_buffer()

        def cmd(c: str, done: str = "OK", timeout: float = 600.0) -> list[str]:
            ser.write((c + "\n").encode())
            lines, t0 = [], time.time()
            while time.time() - t0 < timeout:
                l = ser.readline().decode(errors="ignore").strip()
                if not l:
                    continue
                lines.append(l)
                if l.startswith(done) or l.startswith("ERR"):
                    break
            return lines

        log(" ".join(cmd("PING", "PONG")))
        cmd("ENABLE")
        for k in range(passes):
            el = ELEVATIONS_DEG[k] if k < len(ELEVATIONS_DEG) else ELEVATIONS_DEG[-1]
            if interactive:
                input(f"Pass {k+1}/{passes}: move the camera arm to the {el:.0f} deg detent, open the phone "
                      f"camera (BLE 'Scanner Turntable' paired), then press Enter...")
            for l in cmd(f"SCAN {photos_per_pass} {settle_ms}", "SCAN DONE"):
                log("  " + l)
        cmd("DISABLE")
    log("capture finished - copy the photos from the phone into the --photos folder (USB cable)")


# ----------------------------------------------------------------------------------------------
# Self-test
# ----------------------------------------------------------------------------------------------
def self_test() -> int:
    import tempfile
    import cv2
    import trimesh
    ok = True
    tmp = Path(tempfile.mkdtemp(prefix="scanner_selftest_"))
    mat = Path(__file__).resolve().parents[1] / "docs" / "calibration_mat_240mm.png"
    if mat.exists():
        found = detect_markers(mat)
        log(f"self-test: detected {len(found)} / {N_MARKERS} markers on calibration mat")
        ok &= len(found) == N_MARKERS
    else:
        log("self-test: calibration mat not found, skipping detection")
    # synthetic metric scaling: ring points scaled by 1/7.3 and rotated/translated
    true_scale = 7.3
    layout = marker_ring_layout()
    R = rotation_matrix(np.array([0.3, 0.5, 0.81]) / np.linalg.norm([0.3, 0.5, 0.81]), 0.7)
    pts = {}
    rng = np.random.default_rng(1)
    for i, xy in layout.items():
        p = R @ np.array([xy[0], xy[1], 0.0]) / true_scale + np.array([3.0, -2.0, 5.0])
        pts[i] = p + rng.normal(0, 0.002, 3)
    s, rms, n = scale_from_marker_distances(pts)
    log(f"self-test: recovered scale {s:.4f} (true {true_scale}), RMS {rms:.4f} mm over {n} pairs")
    ok &= abs(s - true_scale) / true_scale < 1e-3
    # synthetic mesh: sphere on a tilted plane + floater, scaled down
    sph = trimesh.creation.icosphere(subdivisions=3, radius=40.0 / true_scale)
    sph.apply_translation([0, 0, 40.0 / true_scale + 0.5 / true_scale])
    flo = trimesh.creation.box(extents=[3, 3, 3])
    flo.apply_translation([60, 60, 30])
    m = trimesh.util.concatenate([sph, flo])
    m.apply_scale(1.0)
    m.apply_transform(trimesh.transformations.rotation_matrix(0.4, [1, 0.2, 0]))
    mk = np.array([R @ np.array([xy[0], xy[1], 0.0]) / true_scale for xy in layout.values()])
    mk_rot = trimesh.transform_points(mk, trimesh.transformations.rotation_matrix(0.4, [1, 0.2, 0]))
    m.apply_scale(1.0)
    m2 = m.copy()
    m2.apply_scale(s)
    mk_mm = mk_rot * s
    m3 = level_and_clip(m2, mk_mm, None)
    m4 = remove_floaters(m3)
    ext = m4.bounds[1] - m4.bounds[0]
    log(f"self-test: cleaned sphere bbox {np.round(ext, 2)} mm (expected ~80 mm)")
    ok &= abs(ext[0] - 80.0) < 1.5 and abs(ext[1] - 80.0) < 1.5
    out = tmp / "scan_metric.stl"
    m4.export(str(out))
    m4.export(str(tmp / "scan_metric.obj"))
    ok &= out.exists()
    log("SELF-TEST " + ("PASSED" if ok else "FAILED"))
    shutil.rmtree(tmp, ignore_errors=True)
    return 0 if ok else 1


# ----------------------------------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------------------------------
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--photos", type=Path, help="folder with phone photos (JPEG/PNG/HEIC)")
    ap.add_argument("--out", type=Path, default=Path("scan_out"), help="output folder")
    ap.add_argument("--engine", choices=["colmap", "meshroom"], default="colmap")
    ap.add_argument("--colmap-bin", default="colmap")
    ap.add_argument("--meshroom-bin", default="meshroom_batch")
    ap.add_argument("--measured-ruler-mm", type=float, default=RULER_LENGTH_MM, help="Caliper-measured length of the 100 mm bar on the printed mat (default 100.0)")
    ap.add_argument("--sparse-only", action="store_true", help="skip dense stereo (exports point cloud)")
    ap.add_argument("--port", default=None, help="ESP32 serial port, or 'auto' to capture first")
    ap.add_argument("--photos-per-pass", type=int, default=36)
    ap.add_argument("--settle-ms", type=int, default=800)
    ap.add_argument("--passes", type=int, default=4)
    ap.add_argument("--no-interactive", action="store_true")
    ap.add_argument("--reuse", action="store_true", help="reuse existing reconstruction in --out/work")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    os.environ["SCAN_RULER_MM"] = str(args.measured_ruler_mm)
    if args.self_test:
        return self_test()
    if args.port:
        capture_passes(args.port, args.photos_per_pass, args.settle_ms, args.passes, not args.no_interactive)
    if not args.photos:
        ap.error("--photos is required (folder of phone photos)")

    out = args.out
    work = out / "work"
    images = work / "images"
    out.mkdir(parents=True, exist_ok=True)
    if images.exists() and not args.reuse:
        shutil.rmtree(images)
    photos = ingest_photos(args.photos, images)
    log(f"ingested {len(photos)} photos")
    if len(photos) < 8:
        raise SystemExit("Need at least 8 photos for reconstruction")

    n_det = sum(1 for p in photos if len(detect_markers(p)) >= 2)
    log(f"ArUco ring visible in {n_det} / {len(photos)} photos")

    if args.engine == "colmap":
        if args.reuse and (work / "sparse_txt" / "images.txt").exists():
            sparse_txt = work / "sparse_txt"
            mesh_path = work / ("dense_mesh.ply" if not args.sparse_only else "sparse_txt/points3D.txt")
        else:
            sparse_txt, mesh_path = run_colmap(images, work, args.colmap_bin, dense=not args.sparse_only)
        centres = marker_centres_from_colmap(sparse_txt, images)
    else:
        sparse_txt, mesh_path = run_meshroom(images, work, args.meshroom_bin)
        centres = {}
        log("Meshroom: metric scale uses marker centres if a COLMAP-format sparse model is exported; "
            "otherwise scale with the 100 mm ruler in your mesh tool.")
    if len(centres) < 2:
        raise SystemExit("Could not locate >= 2 ArUco markers in the reconstruction; cannot set metric scale.")
    scale, rms, npairs = scale_from_marker_distances(centres)
    log(f"metric scale = {scale:.5f} mm/unit from {len(centres)} markers, {npairs} pairs, RMS = {rms:.3f} mm")

    mesh = load_mesh(mesh_path)
    mesh.apply_scale(scale)
    marker_pts = np.array(list(centres.values())) * scale
    mesh = level_and_clip(mesh, marker_pts, None)
    mesh = remove_floaters(mesh)
    ext = mesh.bounds[1] - mesh.bounds[0]
    log(f"bounding box (mm): X {ext[0]:.2f}  Y {ext[1]:.2f}  Z {ext[2]:.2f}")
    stl = out / "scan_metric.stl"
    obj = out / "scan_metric.obj"
    mesh.export(str(stl))
    mesh.export(str(obj))
    (out / "scan_report.json").write_text(json.dumps({
        "scale_mm_per_unit": scale, "scale_rms_mm": rms, "markers_used": len(centres),
        "bbox_mm": [float(e) for e in ext], "photos": len(photos)}, indent=2))
    log(f"wrote {stl} and {obj}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
