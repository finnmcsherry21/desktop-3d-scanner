#!/usr/bin/env python3
"""Re-pack + write CAD/DesktopScanner_P2S_PLA_0.4.3mf from the already-exported tmp/print_*.stl files
(skips CAD rebuild and the interference audit). Updates only the 'plates' / 'plate_assignment' audit keys."""
import json, sys
from pathlib import Path
import trimesh
sys.path.insert(0, str(Path(__file__).resolve().parent))
import generate_cad as g

po = [p.stem[len("print_"):] for p in sorted(g.TMP.glob("print_*.stl"))]
meshes = {n: trimesh.load(g.TMP / f"print_{n}.stl") for n in po}
for k in range(2, 7):
    meshes[f"P_Roller_Axle_Pin_{k}"] = meshes["P_Roller_Axle_Pin"].copy()
meshes["P_Roller_Axle_Pin_1"] = meshes.pop("P_Roller_Axle_Pin")
plate_assign = {"P_Base": 0, "P_Platter_240mm": 1}
for name in meshes:
    plate_assign.setdefault(name, 2)
placements = g.pack_plates(meshes, plate_assign)
stats = g.write_3mf(meshes, placements, g.CAD / "DesktopScanner_P2S_PLA_0.4.3mf")
audit = json.loads((g.ROOT / "scripts" / "cad_audit.json").read_text())
audit["plates"] = stats
audit["plate_assignment"] = {k: v + 1 for k, v in plate_assign.items()}
(g.ROOT / "scripts" / "cad_audit.json").write_text(json.dumps(audit, indent=2))
for s in stats:
    print(s["name"], "plate", s["plate"], "wt", s["watertight"], "vol", s["volume_cm3"], "est_g", s["est_printed_mass_g"], "bounds", s["bounds_mm"], "overhang", s["downward_area_off_bed_mm2"])
