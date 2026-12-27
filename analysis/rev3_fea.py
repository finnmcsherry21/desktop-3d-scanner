"""3D FEA of the yoke and C-arm at 15 deg under gravity with a 750 g camera. Needs scikit-fem and gmsh; run scanner_rev3.py first."""
import json, pathlib
import numpy as np
from fea import *
H = pathlib.Path(__file__).parent; O = H / "geo"; cam = json.loads((O / "camera.json").read_text())
E = 2750 * .6; RHO = 1.24e-9 * .6                                           # printed PLA: Bambu bending modulus x 0.6
PLA = (E, .35, RHO); ST = (200e3, .3, 7.85e-9); CAM = (9000, .3, 750e-6 / cam["vol"])
files = [O / f for f in ("yoke.step", "arm15.step", "pivot.step", "index.step", "camera15.step")]
R = {}
for h, hm, cv in ((10.0, 3.0, 4), (8.0, 2.6, 5)):
    m, mat, q = mesh_step(files, h, hmin=hm, curv=cv)
    s = Model(m, mat, [PLA, PLA, ST, ST, CAM]).clamp(lambda x, y, z: z < 0.01).gravity((0, 0, -G)).solve().stress()
    a = np.radians(15); y, z = cam["cam_com"][1:]
    u = s.at(np.array([0, -180 + y * np.cos(a) + z * np.sin(a), 62 - y * np.sin(a) + z * np.cos(a)]))
    r = dict(mesh=q, camera_shift_mm=[round(float(v), 3) for v in u], sag_mm=round(float(np.linalg.norm(u)), 3), arm=s.peak([1]), yoke=s.peak([0]), bolts=s.peak([2, 3]), reaction_N=float(s.R[2]), residual=s.residual)
    s.modes(4); r["freq_Hz"] = [round(float(f), 1) for f in s.freq]
    R[f"h{h:g}"] = r; print(h, json.dumps(r), flush=True)
k = R["h8"]
R["safety_factor_arm"] = round(31 / k["arm"]["max"], 1); R["safety_factor_yoke"] = round(31 / k["yoke"]["max"], 1)   # 31 MPa: PLA across layers
plot(s, s.vm, H / "plots" / "rev3_arm_stress.png", "Yoke and C-arm, 750 g camera at 15 deg, 1 g: von Mises (deformation x20)", "MPa", 20, hide=[4], view=(16, -40), vmax=0.6)
(H / "rev3_fea.json").write_text(json.dumps(R, indent=1)); print(R["safety_factor_arm"], R["safety_factor_yoke"])
