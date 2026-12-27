#!/usr/bin/env python3
"""Exact B-rep checks: solid interference at all four elevations, arm travel between them, both camera modes, vise range, gear mesh."""
import itertools, json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import cadquery as cq
import numpy as np
from shapely import affinity
from shapely.geometry import Polygon
from scanner_cad import *

ROOT = Path(__file__).resolve().parents[1]


def shape(w):
    s = w.solids().vals()
    return s[0] if len(s) == 1 else cq.Compound.makeCompound(s)


def prep(items):
    return [(n, shape(w), shape(w).BoundingBox()) for n, w, _ in items]


def hit(a, b):
    p, q = a[2], b[2]
    e = 1e-6
    if p.xmax < q.xmin - e or q.xmax < p.xmin - e or p.ymax < q.ymin - e or q.ymax < p.ymin - e or p.zmax < q.zmin - e or q.zmax < p.zmin - e:
        return None
    c = a[1].intersect(b[1])
    return sum(abs(s.Volume()) for s in c.Solids())


def check(A, B=None):
    """All pairs in A, or A x B. Returns (box-overlapping pairs tested exactly, [(name, name, mm3)] above 0.0005)."""
    n, bad = 0, []
    for a, b in (itertools.combinations(A, 2) if B is None else itertools.product(A, B)):
        v = hit(a, b)
        if v is None:
            continue
        n += 1
        if v > 5e-4:
            bad.append((a[0], b[0], round(v, 4)))
    return n, bad


def gear_sweep(steps=36):
    pin = Polygon(external_gear_points(M, Z_PIN, backlash=BACKLASH))
    ring = Polygon([(110 * math.cos(t), 110 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 200)[:-1]], [internal_ring_profile_points(M, Z_RING, backlash=0.0)])
    worst = 0.0; gap = 9.0
    for k in range(steps):
        th = 3.6 * k / steps
        p = affinity.translate(affinity.rotate(pin, PIN_PHASE + th * Z_RING / Z_PIN, origin=(0, 0)), MX, MY)
        r = affinity.rotate(ring, th, origin=(0, 0))
        worst = max(worst, p.intersection(r).area * GEAR_T); gap = min(gap, p.distance(r))
    return worst, gap


def main():
    t0 = time.time()
    out = {}
    front, rear = split_base()
    static = prep(static_items(front, rear)); drive = prep(drive_items()); plat = prep(platter_items())
    # platter swept through a full turn: teeth replaced by the solid ring they sweep
    env = platter().union(cq.Workplane("XY").circle(80).circle(M * (Z_RING - 2) / 2).extrude(PLAT_UNDER - GEAR_Z0 + 0.4).translate((0, 0, GEAR_Z0)))
    envp = [("platter sweep", shape(env), shape(env).BoundingBox())]
    fixed = static + drive
    res = {}
    res["base, drive and electronics"] = check(fixed)
    res["platter through a full turn vs everything but the pinion"] = check(envp, [q for q in fixed if q[0] != "P_Pinion_20T"] )
    res["platter, pilot pin and pinion"] = check(plat + drive)
    arm = arm_items(); vise = vise_items(78.0); ph = phone(78.0); cam = camera(); stop = stop_items()
    res["arm"] = check(prep(arm))
    res["arm + phone vise + phone"] = check(prep(arm + vise + ph))
    res["arm + camera"] = check(prep(arm + cam))
    res["arm + camera + stop"] = check(prep(arm + cam + stop))
    for w in (W_MIN, 66.0, 71.3, 85.0, W_MAX):
        res[f"vise at {w:g} mm"] = check(prep(vise_items(w) + phone(w, 150.0, 16.0)))
    scene = fixed + [q for q in plat] + envp[:0]
    for el in ELEVATIONS:
        lk = prep(lock_items(el))
        a = prep(frame_to_world(arm + vise + ph, el)); c = prep(frame_to_world(arm + cam + stop, el))
        n1, b1 = check(a, scene); n2, b2 = check(a, lk); n3, b3 = check(lk, scene); n4, b4 = check(c, scene)
        res[f"{el} deg"] = (n1 + n2 + n3 + n4, b1 + b2 + b3 + b4)
    body = [q for q in arm + vise + ph + cam]
    trav = [0, []]
    for el in range(15, 76, 5):
        n, b = check(prep(frame_to_world(body, el)), [q for q in scene if q[0].startswith(("P_Base", "P_Platter"))])
        trav[0] += n; trav[1] += [(el, *x) for x in b]
    res["arm travel 15 to 75 deg, 5 deg steps, both modes"] = tuple(trav)
    g, gap = gear_sweep()
    out["interference"] = {k: {"pairs_tested": v[0], "overlaps_mm3": v[1]} for k, v in res.items()}
    out["gear_mesh"] = {"steps": 36, "worst_overlap_mm3": round(g, 6), "min_flank_gap_mm": round(gap, 3), "center_distance_mm": CD}
    out["pairs_total"] = sum(v[0] for v in res.values())
    (ROOT / "analysis").mkdir(exist_ok=True)
    (ROOT / "analysis" / "interference.json").write_text(json.dumps(out, indent=1))
    for k, v in res.items():
        print(k, v[0], v[1], flush=True)
    print(out["gear_mesh"], out["pairs_total"], round(time.time() - t0))


if __name__ == "__main__":
    main()
