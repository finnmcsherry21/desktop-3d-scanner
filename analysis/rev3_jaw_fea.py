"""3D FEA of the sliding phone-vise jaw. The tongue is held only over its 14 mm threaded end, so the bending is overstated:
in the scanner the vise body also guides the tongue. Clamp force goes in through the two pad areas."""
import json, pathlib
import numpy as np
from fea import *
H = pathlib.Path(__file__).parent; O = H / "geo"; R = {}
f05 = json.loads((H / "rev3_results.json").read_text())["clamp_mu_0.25"]["clamp_force_N"]
for h in (4.0, 2.5):
    m, mat, q = mesh_step([O / "jaw.step"], h, hmin=h / 3, curv=8)
    pad = lambda x, y, z: (abs(x) < .02) & (y < -269.5) & (y > -280) & (((z > 75) & (z < 90)) | ((z > 114) & (z < 128)))
    s = Model(m, mat, [(2750 * .6, .35, 1.24e-9 * .77)]).clamp(lambda x, y, z: x < -46).force((f05, 0, 0), pad).solve().stress()
    tip = s.at((0, -286, 125)); r = dict(mesh=q, force_N=f05, jaw_opening_mm=round(float(tip[0]), 3), stress=s.peak(away=lambda x, y, z: x < -44), reaction_N=float(s.R[0]), residual=s.residual)
    R[f"h{h:g}"] = r; print(h, json.dumps(r), flush=True)
k = R["h2.5"]["stress"]; R["safety_factor_0.5Nm"] = round(31 / k["max"], 1); R["torque_to_reach_31MPa_Nm"] = round(.5 * 31 / k["max"], 1)
plot(s, s.vm, H / "plots" / "rev3_jaw_stress.png", f"Phone-vise jaw at {f05} N clamp force (0.5 N m on the knob): von Mises (deformation x10)", "MPa", 10, view=(24, 130))
(H / "rev3_jaw_fea.json").write_text(json.dumps(R, indent=1)); print({k: v for k, v in R.items() if k[0] != "h"})
