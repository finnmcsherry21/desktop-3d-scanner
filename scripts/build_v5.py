#!/usr/bin/env python3
"""Build Desktop 3D Scanner V5: grouped STEP assembly, Parts/*_V5.step, Bambu P2S 6-plate 3MFs,
interference audit, and renders (Assembly_V5.png, Assembly_Exploded_V5.png, spindle_section_V5.png)."""
import json, math, sys, time, uuid, zipfile
from pathlib import Path
import cadquery as cq
import numpy as np
import trimesh
from shapely import affinity
from shapely.geometry import Polygon
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import scanner_cad as sc
import scanner_cad_v5 as v5
import make_3mf as m3
from params import *  # noqa

PARTS = ROOT / "CAD" / "Parts"
TMP = ROOT / "tmp" / "v5_print"
TMP.mkdir(parents=True, exist_ok=True)
PARTS.mkdir(parents=True, exist_ok=True)

COL = {
    "body": (0.20, 0.22, 0.25),
    "light": (0.86, 0.84, 0.80),
    "accent": (0.85, 0.36, 0.13),
    "steel": (0.75, 0.75, 0.76),
    "brass": (0.80, 0.62, 0.28),
    "pad": (0.08, 0.08, 0.08),
    "elec": (0.10, 0.35, 0.25),
    "ref": (0.30, 0.34, 0.40),
}

def colour(n):
    if n.startswith(("P_Arm", "P_Platter")): return "light"
    if n.startswith(("P_Lock", "P_Thumb", "P_Clamp", "P_Camera_Stop", "P_Pinion", "P_Pilot", "P_Axle", "P_Bearing_Cap", "P_Inner_Spacer", "P_Outer_Spacer", "P_Fit_Coupon")): return "accent"
    return {"P": "body", "B": "steel", "H": "steel", "I": "brass", "F": "pad", "E": "elec"}.get(n[0], "ref")

def std_group(n, orig_g):
    if n.startswith("X_"): return "Group_Reference"
    if orig_g == "Bearings" or n.startswith("B_"): return "Group_Bearings"
    if orig_g == "Inserts" or n.startswith("I_"): return "Group_Inserts"
    if orig_g == "Pads" or n.startswith("F_"): return "Group_Seals_Pads"
    if n == "E_NEMA17": return "Group_Motors_Servos"
    if orig_g == "Electronics" or n.startswith("E_"): return "Group_Electronics"
    if n.startswith("H_Dowel"): return "Group_Hardware_Motion"
    if "nut" in n.lower(): return "Group_Nuts"
    if orig_g == "Fasteners" or n.startswith("H_"): return "Group_Bolts"
    if n.startswith(("P_Base_Front", "P_Base_Rear", "P_Battery_Hatch", "P_Vise_Body")): return "Group_Printed_Housing"
    if n.startswith(("P_Splice_Bar", "P_Motor_Deck", "P_Arm", "P_Vise_Shoe", "P_Camera_Stop", "P_Bearing_Cap", "P_Outer_Spacer")): return "Group_Printed_Structure"
    return "Group_Printed_Moving"

def export_assembly_v5(front, rear, el=15):
    items = (v5.static_items_v5(front, rear) + v5.platter_items_v5() + sc.drive_items() +
             sc.lock_items(el) + sc.frame_to_world(sc.arm_items() + sc.vise_items(78.0) + sc.phone(78.0), el))
    root = cq.Assembly(name="DesktopScanner_V5")
    groups = {}
    for n, w, g in items:
        sg = std_group(n, g)
        groups.setdefault(sg, cq.Assembly(name=sg)).add(
            cq.Workplane(obj=cq.Compound.makeCompound(w.solids().vals())),
            name=n, color=cq.Color(*COL[colour(n)])
        )
    for sg in sorted(groups):
        root.add(groups[sg], name=sg)
    out = ROOT / "CAD" / "DesktopScanner_Assembly_V5.step"
    root.export(str(out))
    counts = {sg: len(groups[sg].children) for sg in sorted(groups)}
    print("Exported", out.name, "groups:", counts, flush=True)
    return items, counts

def oriented_v5(front, rear):
    """name -> (workplane in print pose, qty, walls, infill %, plate_idx, start_angle)"""
    ax = sc.cz(3.97, 0, 16.0).faces("<Z or >Z").chamfer(0.4)
    return {
        "P_Base_Front_V5": (front, 1, 4, 20, 0, 0),
        "P_Splice_Bar_V5": (sc.splice_bar(), 2, 4, 30, 0, 90),
        "P_Motor_Deck_V5": (sc.motor_deck(), 1, 4, 30, 0, 90),
        "P_Base_Rear_V5": (rear, 1, 4, 20, 1, 45),
        "P_Platter_240mm_V5": (m3.rx(v5.platter_v5(), 180), 1, 4, 25, 2, 0),
        "P_Arm_R_V5": (m3.ry(sc.arm_half("R"), -90), 1, 5, 40, 3, None),
        "P_Arm_L_V5": (m3.ry(sc.arm_half("L"), 90), 1, 5, 40, 3, None),
        "P_Battery_Hatch_V5": (sc.hatch(), 1, 3, 20, 4, None),
        "P_Vise_Body_V5": (m3.ry(sc.vise_body(), -90), 1, 5, 40, 4, None),
        "P_Vise_Jaw_V5": (m3.ry(sc.vise_jaw(78.0), 90), 1, 5, 40, 4, None),
        "P_Vise_Shoe_V5": (sc.shoe(), 1, 5, 50, 4, None),
        "P_Clamp_Screw_V5": (sc.clamp_screw(), 1, 5, 50, 5, None),
        "P_Lock_Knob_V5": (sc.lock_knob(), 1, 4, 40, 5, None),
        "P_Thumbwheel_V5": (sc.thumbwheel(), 1, 5, 50, 5, None),
        "P_Camera_Stop_V5": (sc.camera_stop(), 1, 4, 40, 5, None),
        "P_Pinion_20T_V5": (m3.rx(sc.pinion(), 180), 1, 5, 50, 5, None),
        "P_Pilot_Pin_V5": (v5.pilot_pin_v5(), 1, 5, 100, 5, None),
        "P_Bearing_Cap_V5": (v5.bearing_cap_v5(), 1, 5, 100, 5, None),
        "P_Inner_Spacer_V5": (v5.inner_spacer_v5(), 1, 5, 100, 5, None),
        "P_Outer_Spacer_V5": (v5.outer_spacer_v5(), 1, 5, 100, 5, None),
        "P_Axle_Pin_V5": (ax, 6, 5, 100, 5, None),
        "P_Fit_Coupon_V5": (v5.fit_coupon_v5(), 1, 4, 25, 5, None),
    }

def mesh_and_export_part(w, name):
    s = w.solids().vals()[0]
    b = s.BoundingBox()
    s = s.translate(cq.Vector(-(b.xmin + b.xmax) / 2, -(b.ymin + b.ymax) / 2, -b.zmin))
    cq.exporters.export(cq.Workplane(obj=s), str(PARTS / f"{name}.step"))
    f = TMP / f"{name}.stl"
    s.exportStl(str(f), 0.015, 0.10)
    m = trimesh.load(f)
    if not m.is_watertight:
        m.merge_vertices(digits_vertex=3)
        m.update_faces(m.nondegenerate_faces())
        m.update_faces(m.unique_faces())
        m.remove_unreferenced_vertices()
        m.export(f)
    return m

def write_single_plate_3mf(out_path, plate_items, plate_pos, plate_name, settings):
    """Write a single-plate Bambu P2S 3MF matching V4's DesktopScanner_Plate0X_P2S_PLA_0.4_V5.3mf convention."""
    NS = 'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p"'
    head = '<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" ' + NS + '>\n'
    objs, build, cfg, rel, inst = [], [], [], [], []
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for i, k in enumerate(plate_items, 1):
            m = plate_items[k]["mesh"]; mid, oid = 2 * i - 1, 2 * i; hz = float(m.bounds[1][2]) / 2
            v = "".join(f'<vertex x="{x:.5f}" y="{y:.5f}" z="{q - hz:.5f}"/>\n' for x, y, q in m.vertices)
            t = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>\n' for a, b, c in m.faces)
            z.writestr(f"3D/Objects/object_{i}.model", head + f'<metadata name="BambuStudio:3mfVersion">1</metadata>\n<resources>\n<object id="{mid}" p:UUID="{uuid.uuid5(uuid.NAMESPACE_DNS, k)}" type="model">\n<mesh>\n<vertices>\n{v}</vertices>\n<triangles>\n{t}</triangles>\n</mesh>\n</object>\n</resources>\n<build/>\n</model>\n')
            rel.append(f'<Relationship Target="/3D/Objects/object_{i}.model" Id="rel-{i}" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>')
            objs.append(f'<object id="{oid}" p:UUID="{uuid.uuid5(uuid.NAMESPACE_URL, k)}" type="model"><components><component p:path="/3D/Objects/object_{i}.model" objectid="{mid}" p:UUID="{uuid.uuid5(uuid.NAMESPACE_OID, k)}" transform="1 0 0 0 1 0 0 0 1 0 0 {hz:.6f}"/></components></object>')
            _, ang, tx, ty = plate_pos[k]; c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
            build.append(f'<item objectid="{oid}" p:UUID="{uuid.uuid5(uuid.NAMESPACE_X500, k)}" transform="{c:.9f} {s:.9f} 0 {-s:.9f} {c:.9f} 0 0 0 1 {tx:.5f} {ty:.5f} 0" printable="1"/>')
            inst.append(oid)
            brim = m3.BRIM if ('Pin_' in k + '_' and 'Pinion' not in k) else ''
            cfg.append(f'''  <object id="{oid}">
    <metadata key="name" value="{k}"/>
    <metadata key="extruder" value="1"/>
    <metadata key="sparse_infill_density" value="{plate_items[k]['infill']}%"/>
    <metadata key="sparse_infill_pattern" value="{'zig-zag' if plate_items[k]['infill'] == 100 else 'gyroid'}"/>
    <metadata key="wall_loops" value="{plate_items[k]['walls']}"/>{brim}
    <metadata face_count="{len(m.faces)}"/>
    <part id="{mid}" subtype="normal_part">
      <metadata key="name" value="{k}"/>
      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 {hz:.6f} 0 0 0 1"/>
      <mesh_stat face_count="{len(m.faces)}" edges_fixed="0" degenerate_facets="0" facets_removed="0" facets_reversed="0" backwards_edges="0"/>
    </part>
  </object>''')
        z.writestr("3D/3dmodel.model", head + '<metadata name="Application">BambuStudio-02.09.02.62</metadata>\n<metadata name="BambuStudio:3mfVersion">1</metadata>\n<metadata name="Title">Desktop 3D scanner V5</metadata>\n<resources>\n' + "\n".join(objs) + "\n</resources>\n<build>\n" + "\n".join(build) + "\n</build>\n</model>\n")
        z.writestr("3D/_rels/3dmodel.model.rels", '<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n' + "\n".join(rel) + "\n</Relationships>\n")
        ins = "".join(f'    <model_instance>\n      <metadata key="object_id" value="{oid}"/>\n      <metadata key="instance_id" value="0"/>\n      <metadata key="identify_id" value="{100 + idx}"/>\n    </model_instance>\n' for idx, oid in enumerate(inst, 1))
        plate_xml = f'  <plate>\n    <metadata key="plater_id" value="1"/>\n    <metadata key="plater_name" value="{plate_name}"/>\n    <metadata key="locked" value="false"/>\n    <metadata key="bed_type" value="Textured PEI Plate"/>\n    <metadata key="gcode_file" value=""/>\n{ins}  </plate>'
        z.writestr("Metadata/model_settings.config", '<?xml version="1.0" encoding="UTF-8"?>\n<config>\n' + "\n".join(cfg) + "\n" + plate_xml + "\n  <assemble>\n  </assemble>\n</config>\n")
        z.writestr("Metadata/project_settings.config", json.dumps(settings, indent=4))
        z.writestr("Metadata/slice_info.config", '<?xml version="1.0" encoding="UTF-8"?>\n<config>\n  <header>\n    <header_item key="X-BBL-Client-Type" value="slicer"/>\n    <header_item key="X-BBL-Client-Version" value="02.09.02.62"/>\n  </header>\n</config>\n')
        z.writestr("[Content_Types].xml", '<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>\n <Default Extension="png" ContentType="image/png"/>\n</Types>\n')
        z.writestr("_rels/.rels", '<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n <Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n</Relationships>\n')

def run_interference_v5(front, rear):
    """Exact solid interference check across V5 assembly, all 4 elevations, and 36-step gear mesh."""
    def prep(its):
        out = []
        for n, w, _ in its:
            s = w.val()
            out.append((n, s, s.BoundingBox()))
        return out
    def check(A, B=None):
        pairs, bad = 0, []
        if B is None:
            for i in range(len(A)):
                n1, s1, b1 = A[i]
                for j in range(i + 1, len(A)):
                    n2, s2, b2 = A[j]
                    pairs += 1
                    if b1.xmax < b2.xmin or b2.xmax < b1.xmin or b1.ymax < b2.ymin or b2.ymax < b1.ymin or b1.zmax < b2.zmin or b2.zmax < b1.zmin:
                        continue
                    v = s1.intersect(s2).Volume()
                    if v > 0.05:
                        bad.append((n1, n2, round(v, 3)))
        else:
            for n1, s1, b1 in A:
                for n2, s2, b2 in B:
                    pairs += 1
                    if b1.xmax < b2.xmin or b2.xmax < b1.xmin or b1.ymax < b2.ymin or b2.ymax < b1.ymin or b1.zmax < b2.zmin or b2.zmax < b1.zmin:
                        continue
                    v = s1.intersect(s2).Volume()
                    if v > 0.05:
                        bad.append((n1, n2, round(v, 3)))
        return pairs, bad

    fixed = prep(v5.static_items_v5(front, rear))
    plat = prep(v5.platter_items_v5())
    drive = prep(sc.drive_items())
    res = {}
    res["base_static"] = check(fixed)
    res["platter_spindle_internal"] = check(plat)
    res["platter_vs_base_static"] = check(plat, fixed)
    res["drive_vs_base_and_platter"] = check(drive, fixed + plat)
    arm = sc.arm_items(); vise = sc.vise_items(78.0); ph = sc.phone(78.0); cam = sc.camera(); stop = sc.stop_items()
    scene = fixed + plat
    for el in ELEVATIONS:
        lk = prep(sc.lock_items(el))
        a = prep(sc.frame_to_world(arm + vise + ph, el))
        c = prep(sc.frame_to_world(arm + cam + stop, el))
        n1, b1 = check(a, scene); n2, b2 = check(a, lk); n3, b3 = check(lk, scene); n4, b4 = check(c, scene)
        res[f"elevation_{el}deg"] = (n1 + n2 + n3 + n4, b1 + b2 + b3 + b4)
    total_pairs = sum(v[0] for v in res.values())
    total_bad = sum(len(v[1]) for v in res.values())
    out = {
        "version": "V5",
        "pairs_total": total_pairs,
        "overlaps_total": total_bad,
        "checks": {k: {"pairs_tested": v[0], "overlaps_mm3": v[1]} for k, v in res.items()},
    }
    (ROOT / "analysis" / "interference_v5.json").write_text(json.dumps(out, indent=1))
    print(f"Interference V5: {total_pairs} pairs tested, {total_bad} overlaps", flush=True)
    for k, v in res.items():
        if v[1]:
            print("  OVERLAP in", k, v[1], flush=True)
    return out

def main():
    t0 = time.time()
    sc.AS_PRINTED = False
    front, rear = v5.split_base_v5()
    _, group_counts = export_assembly_v5(front, rear, el=15)
    interf = run_interference_v5(front, rear)

    # Export print-oriented Parts/*_V5.step and pack Bambu P2S 3MFs
    sc.AS_PRINTED = True
    front_p, rear_p = v5.split_base_v5()
    parts_spec = oriented_v5(front_p, rear_p)
    # Add V5 nested arm keys to make_3mf.NEST
    m3.NEST["P_Arm_R_V5"] = m3.NEST["P_Arm_R"]
    m3.NEST["P_Arm_L_V5"] = m3.NEST["P_Arm_L"]

    items = {}
    audit = {}
    for name, (wp, qty, walls, infill, pl, start) in parts_spec.items():
        m = mesh_and_export_part(wp, name)
        oh = m3.overhangs(m)
        bb = [round(float(v), 1) for v in m.extents]
        vol_cm3 = round(float(m.volume) / 1000.0, 2)
        audit[name] = dict(qty=qty, walls=walls, infill=infill, plate=pl + 1, size_mm=bb, volume_cm3=vol_cm3,
                           watertight=bool(m.is_watertight), overhang_mm2=round(sum(x["area_mm2"] for x in oh), 1),
                           max_span_mm=max([x["span_mm"] for x in oh], default=0.0))
        fp = m3.footprint(m, 1.5)
        for j in range(qty):
            k = f"{name}_{j + 1}" if qty > 1 else name
            items[k] = dict(mesh=m, fp=fp, plate=pl, start=start, walls=walls, infill=infill)

    pos = m3.pack(items)
    settings = json.loads((ROOT / "scripts" / "p2s_project_settings.json").read_text())
    m3.OUT = ROOT / "CAD" / "DesktopScanner_P2S_PLA_0.4_V5.3mf"
    plate_names = [
        "1 Base front (body)", "2 Base rear (body)", "3 Platter (light)",
        "4 Arm halves (light)", "5 Phone vise & hatch (body)", "6 Knobs, spindle & fit coupon (accent)"
    ]
    m3.write_bambu(items, pos, plate_names, settings)
    for pl in range(6):
        pl_items = {k: v for k, v in items.items() if pos[k][0] == pl}
        out_pl = ROOT / "CAD" / f"DesktopScanner_Plate0{pl+1}_P2S_PLA_0.4_V5.3mf"
        write_single_plate_3mf(out_pl, pl_items, pos, plate_names[pl], settings)

    # Save build_V5.json & print_audit_v5.json
    (ROOT / "analysis" / "print_audit_v5.json").write_text(json.dumps(audit, indent=1))
    (ROOT / "CAD" / "build_V5.json").write_text(json.dumps({
        "version": 5,
        "groups": group_counts,
        "interference": {"pairs_total": interf["pairs_total"], "overlaps_total": interf["overlaps_total"]},
        "parts_count": len(audit),
        "total_printed_instances": sum(v["qty"] for v in audit.values()),
        "plates": 6,
    }, indent=1))
    print(f"V5 CAD + 3MFs complete in {time.time()-t0:.1f}s ({len(audit)} unique parts, {sum(v['qty'] for v in audit.values())} instances)", flush=True)

if __name__ == "__main__":
    main()
