#!/usr/bin/env python3
"""Tessellate every body once (arm-frame parts in the arm frame) for the renders and the clearance checks."""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import cadquery as cq
from scanner_cad import *

OUT = Path(__file__).resolve().parents[1] / "tmp" / "rev3"


def groups():
    front, rear = split_base()
    g = {"static": static_items(front, rear), "platter": platter_items(), "drive": drive_items(), "arm": arm_items(),
         "vise": vise_items(78.0), "stop": stop_items(), "phone": phone(78.0), "camera": camera()}
    for el in ELEVATIONS:
        g[f"lock{el}"] = lock_items(el)
    return g


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for f in OUT.glob("*.stl"):
        f.unlink()
    man = {}
    for k, items in groups().items():
        man[k] = []
        for n, w, grp in items:
            f = f"{k}__{n}.stl"
            sh = cq.Compound.makeCompound(w.solids().vals())
            sh.exportStl(str(OUT / f), 0.02, 0.07)
            man[k].append([n, f, grp])
    (OUT / "manifest.json").write_text(json.dumps(man, indent=1))
    print({k: len(v) for k, v in man.items()})


if __name__ == "__main__":
    main()
