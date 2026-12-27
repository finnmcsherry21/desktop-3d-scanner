#!/usr/bin/env python3
"""Rev 2 export: audit (4 elevations + gear mesh + anti-tip), metric STEP parts, grouped assembly STEP,
render STLs, and the 3-plate Bambu P2S 3MF. Builds on generate_cad_rev2.py (geometry) and reuses the
Rev 1 plate packer / 3MF writer from generate_cad.py."""
import json
import sys
from pathlib import Path

import numpy as np
import trimesh
from build123d import Compound, Pos, Rot, export_step, export_stl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import generate_cad_rev2 as g
import zipfile
import xml.etree.ElementTree as ET

# Rev 1 plate packer + 3MF writer, copied verbatim (generate_cad.py cannot be imported: it reads Rev 1 params)
PLATE = 256.0
PLATE_GAP = 40.0


def proj_poly(mesh, gap=1.5):
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    polys = []
    for tri in mesh.triangles:
        pg = Polygon(tri[:, :2])
        if pg.area > 1e-6:
            polys.append(pg)
    u = unary_union(polys).buffer(0)
    return u.buffer(gap, join_style=2)


def pack_plates(meshes: dict, plate_assign: dict):
    """Polygon-footprint packing (allows nesting in L-shaped / corner free space).
    Returns name -> (plate, tx, ty) translations."""
    from shapely.geometry import box as sbox
    from shapely import affinity
    placements = {}
    for plate in sorted(set(plate_assign.values())):
        names = [n for n in meshes if plate_assign[n] == plate]
        polys = {n: proj_poly(meshes[n]) for n in names}
        names.sort(key=lambda n: -polys[n].area)
        placed = []
        x0 = plate * (PLATE + PLATE_GAP)
        plate_box = sbox(2.0, 2.0, PLATE - 2.0, PLATE - 2.0)
        for n in names:
            best = None
            for ang in (0, 90, 180, 270, 45, 135):
                rp = affinity.rotate(polys[n], ang, origin=(0, 0))
                minx, miny, maxx, maxy = rp.bounds
                rp = affinity.translate(rp, -minx, -miny)
                w, h = maxx - minx, maxy - miny
                step = 2.0
                y = 2.0
                while y + h <= PLATE - 2.0 and best is None:
                    x = 2.0
                    while x + w <= PLATE - 2.0:
                        cand = affinity.translate(rp, x, y)
                        if not any(cand.intersects(q) for q in placed):
                            best = (ang, x, y, cand, minx, miny)
                            break
                        x += step
                    y += step
                if best is not None:
                    break
            if best is None:
                raise RuntimeError(f"cannot place {n} on plate {plate+1}")
            ang, x, y, cand, minx, miny = best
            placed.append(cand)
            placements[n] = (plate, ang, x, y)
    return placements


def write_3mf(meshes: dict, placements: dict, out_3mf: Path):
    ns = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
    ET.register_namespace("", ns)
    model = ET.Element(f"{{{ns}}}model", unit="millimeter", attrib={"xml:lang": "en-US"})
    ET.SubElement(model, f"{{{ns}}}metadata", name="Title").text = (
        "Desktop Photogrammetry 3D Scanner - Bambu P2S PLA 0.4 mm, supports OFF, 3 plates")
    ET.SubElement(model, f"{{{ns}}}metadata", name="Application").text = "BambuStudio"
    resources = ET.SubElement(model, f"{{{ns}}}resources")
    build = ET.SubElement(model, f"{{{ns}}}build")
    stats = []
    for idx, (name, m0) in enumerate(meshes.items(), start=1):
        m = m0.copy()
        plate, ang, x, y = placements[name]
        if ang:
            m.apply_transform(trimesh.transformations.rotation_matrix(np.radians(ang), [0, 0, 1]))
        from shapely.geometry import Polygon as _Pg
        from shapely.ops import unary_union as _uu
        from shapely import affinity as _af
        fp = _uu([_Pg(t[:, :2]) for t in m.triangles if _Pg(t[:, :2]).area > 1e-6]).buffer(1.5, join_style=2)
        m.apply_translation([plate * (PLATE + PLATE_GAP) + x - fp.bounds[0], y - fp.bounds[1], -m.bounds[0][2]])
        obj = ET.SubElement(resources, f"{{{ns}}}object", id=str(idx), name=name, type="model")
        me = ET.SubElement(obj, f"{{{ns}}}mesh")
        vs = ET.SubElement(me, f"{{{ns}}}vertices")
        for v in m.vertices:
            ET.SubElement(vs, f"{{{ns}}}vertex", x=f"{v[0]:.4f}", y=f"{v[1]:.4f}", z=f"{v[2]:.4f}")
        ts = ET.SubElement(me, f"{{{ns}}}triangles")
        for f in m.faces:
            ET.SubElement(ts, f"{{{ns}}}triangle", v1=str(f[0]), v2=str(f[1]), v3=str(f[2]))
        ET.SubElement(build, f"{{{ns}}}item", objectid=str(idx))
        n = m.face_normals
        a = m.area_faces
        c = m.triangles_center
        off = c[:, 2] > 0.3
        stats.append({
            "name": name, "plate": plate + 1, "watertight": bool(m.is_watertight),
            "volume_cm3": round(float(m.volume) / 1000.0, 2),
            "solid_mass_g": round(float(m.volume) / 1000.0 * 1.24, 1),
            "est_printed_mass_g": round(float(m.volume) / 1000.0 * 1.24 * 0.55, 1),
            "bounds_mm": [[round(float(v), 2) for v in m.bounds[0]], [round(float(v), 2) for v in m.bounds[1]]],
            "downward_area_off_bed_mm2": round(float(a[off & (n[:, 2] < -0.766)].sum()), 1),
        })
    model_xml = ET.tostring(model, encoding="utf-8", xml_declaration=True)
    ct = ('<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
    with zipfile.ZipFile(out_3mf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", ct)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("3D/3dmodel.model", model_xml)
    return stats




ROOT, CAD, PARTS, TMP = g.ROOT, g.CAD, g.PARTS, g.TMP
RDIR = TMP / "render_rev2"
RDIR.mkdir(parents=True, exist_ok=True)


def audit_all():
    out = {"interference": {}, "gears": {}}
    for el in g.ELEVATIONS:
        res = g.audit(g.assemble(el, with_phone=True))
        bad = [r for r in res if abs(r[2]) > 1e-3]
        out["interference"][f"elev_{int(el)}"] = {"checks": len(res), "max_mm3": max([abs(r[2]) for r in res] or [0.0]),
                                                 "nonzero": bad}
        print("elev", el, "checks", len(res), "nonzero", len(bad), bad)
    grp = g.assemble(35.0)
    D = {p.label: p for l in grp.values() for p in l}
    pin, plat = D["P_Pinion_20T"], D["P_Platter_240mm"]
    mx, my = g.MOTOR_XY
    worst = 0.0
    for k in range(18):
        th = float(k)
        p2 = Pos(mx, my, 0) * Rot(0, 0, th * g.Z_RING / g.Z_PIN) * Pos(-mx, -my, 0) * pin
        i = p2 & (Rot(0, 0, th) * plat)
        worst = max(worst, float(i.volume) if i else 0.0)
    out["gears"] = {"pinion_teeth": g.Z_PIN, "ring_teeth": g.Z_RING, "module": g.M, "center_distance": g.CD,
                    "worst_mesh_interference_mm3_over_cycle": round(worst, 6)}
    print("gear mesh worst", worst)
    return out


def print_orientations():
    back = g.build_wall_back()
    for sx in (-1, 1):
        back = back - g.cyl_y(g.M3_INSERT / 2, g.BASE_HALF - 6.5, g.BASE_HALF + 0.01, sx * 38.0, 30.0)
    po = {
        "P_Base_Bottom_Plate": g.build_bottom_plate(),
        "P_Wall_Side": g.build_wall_side(1),
        "P_Wall_Back": Rot(-90, 0, 0) * back,
        "P_Electronics_Cover": Rot(-90, 0, 0) * g.build_electronics_cover(),
        "P_Motor_Post": g.build_motor_post(1),
        "P_Motor_Bridge_Plate": g.build_motor_bridge(),
        "P_Stabilizer_Rail": g.build_stabilizer(),
        "P_Splice_Plate": g.build_splice_plate(),
        "P_Platter_240mm": Rot(180, 0, 0) * g.build_platter(),
        "P_Pinion_20T": Rot(180, 0, 0) * g.build_pinion(),
        "P_Pilot_Pin": g.build_pilot_pin(),
        "P_Roller_Axle_Pin": Rot(180, 0, 0) * g.build_axle_pin(),
        "P_Tower_Cheek": g.build_cheek(1),   # upright: 24 x 100 footprint so all parts fit on 3 plates
        "P_Swing_Arm": Rot(180, 0, 0) * g.build_swing_arm(0.0),
        "P_Cradle_Backplate": g.build_cradle_backplate(0.0),
        "P_Cradle_Sliding_Jaw": g.build_sliding_jaw(39.0, 0.0),
        "P_Lock_Knob": Rot(180, 0, 0) * g.build_lock_knob(),
    }
    return po


QTY = {"P_Wall_Side": 2, "P_Motor_Post": 2, "P_Roller_Axle_Pin": 6, "P_Tower_Cheek": 2}


def pack_rev2(meshes, plate_assign):
    """Plate 1: bottom plate centred (252 mm, too big for the buffered Rev 1 packer). Plate 2: platter
    centred, spare parts in the corner space if plate 3 overflows. Plate 3: everything else.
    Coarse grid first, then finer grid / more angles. Returns name -> (plate, angle, x, y) like pack_plates."""
    from shapely.geometry import box as sbox
    from shapely import affinity
    placements = {}
    placed = {0: [], 1: [], 2: []}
    for big, pl in (("P_Base_Bottom_Plate", 0), ("P_Platter_240mm", 1)):
        fp = proj_poly(meshes[big], gap=0.5)
        b = fp.bounds
        w, h = b[2] - b[0], b[3] - b[1]
        x, y = (PLATE - w) / 2, (PLATE - h) / 2
        placed[pl].append(affinity.translate(fp, x - b[0], y - b[1]))
        placements[big] = (pl, 0, x, y)
    names = [n for n in meshes if n not in placements]
    polys = {n: proj_poly(meshes[n], gap=1.0) for n in names}
    names.sort(key=lambda n: -polys[n].area)

    def try_place(n, pl):
        for step, angles in ((3.0, range(0, 180, 15)), (1.5, range(0, 180, 5))):
            for ang in angles:
                rp = affinity.rotate(polys[n], ang, origin=(0, 0))
                b = rp.bounds
                rp = affinity.translate(rp, -b[0], -b[1])
                w, h = b[2] - b[0], b[3] - b[1]
                y = 2.0
                while y + h <= PLATE - 2.0:
                    x = 2.0
                    while x + w <= PLATE - 2.0:
                        cand = affinity.translate(rp, x, y)
                        if not any(cand.intersects(q) for q in placed[pl]):
                            placed[pl].append(cand)
                            return (pl, ang, x, y)
                        x += step
                    y += step
        return None

    for n in names:
        res = None
        for pl in sorted(set([plate_assign[n], 1, 2])) if plate_assign[n] != 2 else (2, 1):
            res = try_place(n, pl)
            if res:
                break
        if res is None:
            raise RuntimeError(f"cannot place {n}")
        placements[n] = res
    return placements


def main():
    audit_out = audit_all()
    po = print_orientations()
    for f in PARTS.glob("*.step"):
        f.unlink()
    for name, p in po.items():
        q = Pos(0, 0, -p.bounding_box().min.Z) * p
        q.label = name
        export_step(q, str(PARTS / f"{name}.step"))
    print("exported parts", len(po))

    groups = g.assemble(35.0)
    asm = Compound(label="DesktopScanner_Assembly", children=[Compound(label=k, children=v) for k, v in groups.items()])
    export_step(asm, str(CAD / "DesktopScanner_Assembly.step"))
    print("exported assembly")

    for f in RDIR.glob("*.stl"):
        f.unlink()
    for el in g.ELEVATIONS:
        grp = g.assemble(el, with_phone=True)
        for k, lst in grp.items():
            for p in lst:
                export_stl(p, str(RDIR / f"e{int(el)}__{k.replace(' ', '_').replace('-', '_')}__{p.label}.stl"),
                           tolerance=0.05, angular_tolerance=0.2)
    print("render stls", len(list(RDIR.glob('*.stl'))))

    meshes = {}
    for name, p in po.items():
        export_stl(p, str(TMP / f"print_rev2_{name}.stl"), tolerance=0.02, angular_tolerance=0.12)
        m = trimesh.load(TMP / f"print_rev2_{name}.stl")
        q = QTY.get(name, 1)
        if q == 1:
            meshes[name] = m
        else:
            for k in range(1, q + 1):
                meshes[f"{name}_{k}"] = m.copy()
    plate_assign = {}
    for name in meshes:
        if name == "P_Base_Bottom_Plate":
            plate_assign[name] = 0
        elif name == "P_Platter_240mm":
            plate_assign[name] = 1
        else:
            plate_assign[name] = 2
    placements = pack_rev2(meshes, plate_assign)
    stats = write_3mf(meshes, placements, CAD / "DesktopScanner_P2S_PLA_0.4.3mf")
    audit_out["plates"] = stats
    audit_out["plate_assignment"] = {k: v + 1 for k, v in plate_assign.items()}
    (ROOT / "scripts" / "cad_audit_rev2.json").write_text(json.dumps(audit_out, indent=2))
    for s in stats:
        print(s["name"], "plate", s["plate"], "wt", s["watertight"], "vol", s["volume_cm3"], "est_g",
              s["est_printed_mass_g"], "bounds", s["bounds_mm"], "overhang", s["downward_area_off_bed_mm2"])


if __name__ == "__main__":
    main()
