#!/usr/bin/env python3
"""Grouped, coloured assembly STEP: 15 deg, phone vise fitted, stand-in phone in place."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import cadquery as cq
from scanner_cad import *

OUT = Path(__file__).resolve().parents[1] / "CAD" / "DesktopScanner_Assembly.step"
COL = {"body": (0.20, 0.22, 0.25), "light": (0.86, 0.84, 0.80), "accent": (0.85, 0.36, 0.13), "steel": (0.75, 0.75, 0.76), "brass": (0.80, 0.62, 0.28), "pad": (0.08, 0.08, 0.08), "elec": (0.10, 0.35, 0.25), "ref": (0.30, 0.34, 0.40)}


def colour(n):
    if n.startswith(("P_Arm", "P_Platter")): return "light"
    if n.startswith(("P_Lock", "P_Thumb", "P_Clamp", "P_Camera_Stop", "P_Pinion", "P_Pilot", "P_Axle")): return "accent"
    return {"P": "body", "B": "steel", "H": "steel", "I": "brass", "F": "pad", "E": "elec"}.get(n[0], "ref")


def main(el=15):
    front, rear = split_base()
    items = static_items(front, rear) + platter_items() + drive_items() + lock_items(el) + frame_to_world(arm_items() + vise_items(78.0) + phone(78.0), el)
    root = cq.Assembly(name="DesktopScanner_Rev3")
    groups = {}
    for n, w, g in items:
        groups.setdefault(g, cq.Assembly(name=g)).add(cq.Workplane(obj=cq.Compound.makeCompound(w.solids().vals())), name=n, color=cq.Color(*COL[colour(n)]))
    for g, a in groups.items():
        root.add(a, name=g)
    root.export(str(OUT))
    r = cq.importers.importStep(str(OUT)); b = r.combine().val().BoundingBox() if False else cq.Compound.makeCompound(r.vals()).BoundingBox()
    print({g: len(a.children) for g, a in groups.items()}, "solids", r.solids().size(), "valid", all(s.isValid() for s in r.solids().vals()), [round(v, 1) for v in (b.xmin, b.xmax, b.ymin, b.ymax, b.zmin, b.zmax)])


if __name__ == "__main__":
    main()
