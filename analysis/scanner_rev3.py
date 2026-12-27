"""Rev 3 numbers: centre of mass and tipping from sliced part masses, object clearance, lens view, hand-checked joints.
Run with the CAD venv after scripts/make_3mf.py. Writes rev3_results.json and the STEP files that rev3_fea.py meshes."""
import json, math, re, sys
from pathlib import Path
H = Path(__file__).resolve().parent; sys.path.insert(0, str(H.parent / "scripts"))
import cadquery as cq
import numpy as np
from shapely.geometry import Point
from shapely.ops import unary_union
from scanner_cad import *

R = {}
aud = json.loads((H / "print_audit.json").read_text())["parts"]
RHO = {"H_": 7.85e-3, "I_": 8.5e-3, "F_": 1.1e-3}                           # g/mm3
FIX = {"E_NEMA17": 280.0, "E_Battery_Pack": 295.0, "E_ESP32": 10.0, "E_LM2596": 12.0, "E_A4988": 4.0, "E_Cap_1000uF": 3.0, "E_DC_Jack": 12.0}


def mass(n, w):
    ss = w.solids().vals(); v = sum(s.Volume() for s in ss)
    c = sum((np.array(s.Center().toTuple()) * s.Volume() / v for s in ss), np.zeros(3))
    if n.startswith("P_"):
        k = n if n in aud else re.sub(r"_(R|L|\d+)$", "", n)
        return aud[k]["printed_g"], c
    if n.startswith("E_"):
        return FIX[n], c
    return (12.0 if n.startswith("B_") else v * RHO[n[:2]]), c


front, rear = split_base()
base = [(n, *mass(n, w)) for n, w, g in static_items(front, rear) + platter_items() + drive_items()]
arm_, vise_, stop_ = arm_items(), vise_items(78.0), stop_items()
ph = cq.Workplane(obj=cq.Compound.makeCompound([s for _, w, _ in phone(78.0) for s in w.solids().vals()]))
ca = cq.Workplane(obj=cq.Compound.makeCompound([s for _, w, _ in camera() for s in w.solids().vals()]))
poly = unary_union([Point(x, y).buffer(FOOT_R) for x, y in FEET]).convex_hull


def case(el, dev, drop=()):
    L = [(m, c) for n, m, c in base if n not in drop]
    L += [mass(n, w) for n, w, g in frame_to_world(arm_ + (vise_ if dev == "phone" else stop_), el) + lock_items(el)]
    md = 300.0 if dev == "phone" else 750.0
    c_ = mass("H_dev", to_world(ph if dev == "phone" else ca, el))[1]
    L.append((md, c_))
    M_ = sum(m for m, _ in L); c = sum(m * q for m, q in L) / M_
    p = Point(c[0], c[1]); yf = poly.bounds[1]; lever = yf - c_[1]
    return dict(elevation=el, device=dev, device_g=md, total_g=round(M_), com_mm=[round(float(v), 1) for v in c], front_margin_mm=round(float(c[1] - yf), 1),
                nearest_edge_mm=round((1 if poly.contains(p) else -1) * poly.exterior.distance(p), 1), device_com_mm=[round(float(v), 1) for v in c_],
                push_down_to_tip_N=round(M_ * 9.81e-3 * (c[1] - yf) / lever, 1) if lever > 5 else None, pull_forward_to_tip_N=round(M_ * 9.81e-3 * (c[1] - yf) / c_[2], 1))


R["tipping"] = [case(el, d) for d in ("phone", "camera") for el in ELEVATIONS]
def yaw_inertia():
    """kg m2 about the vertical axis through the centre of mass, phone at 15 deg; platter left out (it is the part that turns)."""
    L = []
    for n, w, _ in static_items(front, rear) + drive_items() + frame_to_world(arm_ + vise_, 15) + lock_items(15):
        m, c = mass(n, w); v = sum(q.Volume() for q in w.solids().vals())
        L.append((m, c, sum(cq.Shape.matrixOfInertia(q)[2][2] for q in w.solids().vals()) * m / v if len(w.solids().vals()) == 1 else 0.0))
    L.append((300.0, mass("H_dev", to_world(ph, 15))[1], 300 * 78 ** 2 / 12))
    M_ = sum(m for m, _, _ in L); c0 = sum(m * c for m, c, _ in L) / M_
    return dict(kgm2=round(sum(i + m * ((c - c0)[0] ** 2 + (c - c0)[1] ** 2) for m, c, i in L) * 1e-9, 4), com_y_mm=round(float(c0[1]), 1))


R["yaw_inertia"] = yaw_inertia()
R["tipping_no_battery_no_motor"] = [case(15, d, ("E_Battery_Pack", "E_NEMA17")) for d in ("phone", "camera")]
R["front_support_y"] = round(poly.bounds[1], 1)

# load on the index pin at 15 deg with the camera
ar = [mass(n, w) for n, w, g in frame_to_world(arm_ + stop_, 15)] + [(750.0, mass("H_dev", to_world(ca, 15))[1])]
T = sum(m * 9.81e-3 * (PY - c[1]) for m, c in ar); F = T / IDX_R
R["index_pin"] = dict(moment_Nm=round(T / 1000, 2), pin_force_N=round(F, 1), bolt_shear_MPa=round(F / 2 / (math.pi * 3.24 ** 2 / 4), 2),
                      arm_bearing_MPa=round(F / (4 * 2 * (ARM_HW - 1.7)), 2), ear_bearing_MPa=round(F / 2 / (4 * 4.0), 2), camera_drop_from_hole_play_mm=round(0.4 / IDX_R * 250, 1))
# clamp screw at 0.5 N m, a firm two-finger twist
lam = math.atan(PITCH / (math.pi * 10.5))
for mu in (0.25, 0.40):
    phi = math.atan(mu / math.cos(math.radians(32))); f = 500 / (5.25 * math.tan(lam + phi) + mu * 8.5)
    R[f"clamp_mu_{mu}"] = dict(clamp_force_N=round(f), self_locking=bool(phi > lam))
f = R["clamp_mu_0.25"]["clamp_force_N"]; I = 26 * 18 ** 3 / 12 - math.pi * 12.9 ** 4 / 64
W_ph, W_ca = 0.300 * 9.81, 0.750 * 9.81
# what holds each device, friction only, before the lips, ledge and camera stop help. 0.25 = hard-worn foam or a glossy case.
R["phone_retention"] = {f"clamp_{t}Nm": dict(clamp_force_N=round(f * t / 0.5), slide_out_resistance_N=round(2 * 0.25 * f * t / 0.5), safety_factor_vs_300g=round(2 * 0.25 * f * t / 0.5 / W_ph, 1),
                                               safety_factor_vs_2g_jolt=round(2 * 0.25 * f * t / 0.5 / W_ph / 2, 1)) for t in (0.2, 0.5)}
cq_ = mass("H_dev", ca)[1]; lev = SCREW_U + float(cq_[1]); T14 = 0.3; preload = T14 * 1000 / (0.2 * 6.35)       # thumbwheel at 0.3 N m, nut factor 0.2
R["camera_retention"] = dict(wheel_torque_Nm=T14, preload_N=round(preload), camera_com_ahead_of_screw_mm=round(lev, 1), tipping_moment_worst_Nmm=round(W_ca * math.hypot(lev, float(cq_[2]) - VD)),
                             holding_moment_Nmm=round(preload * (DECK_U[1] - SCREW_U)), safety_factor=round(preload * (DECK_U[1] - SCREW_U) / (W_ca * math.hypot(lev, float(cq_[2]) - VD)), 1),
                             screw_proud_mm=round(WHEEL_V0 + BOLT_SEAT + 19.05 - VD, 2), screw_proud_tight_mm=round(WHEEL_V0 + BOLT_SEAT + 19.05 - VD + 0.5, 2), camera_limit_mm=5.5)
R["jaw_tongue_MPa"] = round(f * 19 * 9 / I + f / (26 * 18 - math.pi * 12.9 ** 2 / 4), 2)


def verts(items, el):
    P = []
    for n, w, g in frame_to_world(items, el):
        for s in w.solids().vals():
            P += [q.toTuple() for q in s.tessellate(0.3)[0]]
    return np.array(P)


R["clearance"] = []
for dev, items in (("phone", arm_ + vise_ + phone(78.0)), ("camera", arm_ + stop_ + camera())):
    for el in ELEVATIONS:
        P = verts(items, el); k = np.hypot(P[:, 0], P[:, 1]) < 110
        d = np.sqrt(P[:, 0] ** 2 + P[:, 1] ** 2 + (P[:, 2] - PLAT_TOP - 109) ** 2).min() - 109
        R["clearance"].append(dict(device=dev, elevation=el, ball_218mm_gap=round(float(d), 1), max_height_d220_mm=round(float(P[k, 2].min() - PLAT_TOP), 1) if k.any() else None))
R["phone_view"] = []
for L in (147.0, 163.0):                                                    # lens 22 mm below the phone's top edge
    lu, lv = -(U_PHONE - 2.0), LEDGE_V + L - 22.0
    a = min(math.degrees(math.atan2(lv - v, u - lu)) for u, v in ((-243.4, VD + 14), (-207.2, VD + 12), (-190.0, VD)))
    R["phone_view"].append(dict(phone_length_mm=L, clear_half_angle_deg=round(a, 1), main_camera_half_angle_deg=36.9))
R["optical_axis"] = []
for dev, h in (("phone 160 mm", LEDGE_V + 160 - 22), ("camera", VD + 36)):
    for el in ELEVATIONS:
        a = math.radians(el)
        R["optical_axis"].append(dict(device=dev, elevation=el, height_over_platter_at_centre=round(PZ + (h + PY * math.sin(a)) / math.cos(a) - PLAT_TOP),
                                      platter_hit_y=round(PY + (h - (PLAT_TOP - PZ) * math.cos(a)) / math.sin(a))))
(H / "rev3_results.json").write_text(json.dumps(R, indent=1))
for k, v in R.items():
    print(k, *(v if isinstance(v, list) else [v]), sep="\n  ")

# ---- STEP for the FEA (15 deg)
G = H / "geo"; G.mkdir(exist_ok=True)
pl = keyhole().extrude(PLINTH_H).union(pedestal()).intersect(box(-200, 200, -400, -124, -1, 200)).cut(box(-SLOT_HW, SLOT_HW, -420, SLOT_YR, SLOT_Z, 220))
hy, hz = idx_yz(15)
for y, z in ((PY, PZ), (hy, hz)):
    pl = pl.cut(cx(2.2, -40, 40, y, z))
cq.exporters.export(big(pl), str(G / "yoke.step"))
cq.exporters.export(to_world(big(arm_half("R").union(arm_half("L"))), 15), str(G / "arm15.step"))
for n, (y, z) in {"pivot": (PY, PZ), "index": (hy, hz)}.items():
    cq.exporters.export(cx(2.2, -EAR_HW, EAR_HW, y, z), str(G / f"{n}.step"))
q = mass("H_dev", ca)[1]
b = box(-27, 27, q[1] - 36, q[1] + 36, VD, VD + 2 * (q[2] - VD))
cq.exporters.export(to_world(b, 15), str(G / "camera15.step"))
json.dump(dict(cam_com=[float(v) for v in q], vol=float(b.val().Volume())), open(G / "camera.json", "w"))

# phone vise jaw: same section, no thread and no pad pockets
j = arcs_prism_yz(jaw_profile(), 0, 12.0).union(lip(0, -1)); tu, tv, tl = TONGUE
j = j.union(box(-tl, 1, -SCR_U - tu / 2, -SCR_U + tu / 2, SCR_V - tv / 2, SCR_V + tv / 2)).cut(cx(6.45, -tl - 1, 2, -SCR_U, SCR_V))
cq.exporters.export(big(j), str(G / "jaw.step"))
