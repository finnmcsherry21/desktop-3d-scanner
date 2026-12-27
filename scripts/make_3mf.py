#!/usr/bin/env python3
"""Print orientation, printability audit, plate packing, Bambu P2S project 3MF and PrusaSlicer check slices."""
import json, math, re, subprocess, sys, uuid, zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import cadquery as cq
import numpy as np
import trimesh
from shapely import affinity
from shapely.geometry import Polygon, box as sbox
from shapely.ops import unary_union
import scanner_cad
from scanner_cad import *

scanner_cad.AS_PRINTED = True

ROOT = Path(__file__).resolve().parents[1]
TMP = ROOT / "tmp" / "print"
PARTS = ROOT / "CAD" / "Parts"
OUT = ROOT / "CAD" / "DesktopScanner_P2S_PLA_0.4.3mf"
TEMPLATE = ROOT / "scripts" / "p2s_project_settings.json"
PLATE, STRIDE = 256.0, 256.0 * 1.2


def ry(w, a): return w.rotate((0, 0, 0), (0, 1, 0), a)
def rx(w, a): return w.rotate((0, 0, 0), (1, 0, 0), a)


def oriented():
    """name -> (workplane in print pose, quantity, walls, infill %, plate, start angle)"""
    front, rear = split_base()
    ax = cz(3.97, 0, 16.0).faces("<Z or >Z").chamfer(0.4)
    return {
        "P_Base_Front": (front, 1, 3, 15, 0, 0), "P_Splice_Bar": (splice_bar(), 2, 4, 30, 0, 90),
        "P_Battery_Hatch": (hatch(), 1, 3, 20, 4, None), "P_Motor_Deck": (motor_deck(), 1, 4, 30, 0, 90),
        "P_Base_Rear": (rear, 1, 3, 15, 1, 45), "P_Platter_240mm": (rx(platter(), 180), 1, 3, 20, 2, 0),
        "P_Arm_R": (ry(arm_half("R"), -90), 1, 5, 40, 3, None), "P_Arm_L": (ry(arm_half("L"), 90), 1, 5, 40, 3, None),
        "P_Vise_Body": (ry(vise_body(), -90), 1, 5, 40, 4, None), "P_Vise_Jaw": (ry(vise_jaw(78.0), 90), 1, 5, 40, 4, None),
        "P_Vise_Shoe": (shoe(), 1, 5, 50, 4, None), "P_Clamp_Screw": (clamp_screw(), 1, 5, 50, 5, None),
        "P_Lock_Knob": (lock_knob(), 1, 4, 40, 5, None), "P_Thumbwheel": (thumbwheel(), 1, 5, 50, 5, None),
        "P_Camera_Stop": (camera_stop(), 1, 4, 40, 5, None), "P_Pinion_20T": (rx(pinion(), 180), 1, 5, 50, 5, None),
        "P_Pilot_Pin": (pilot_pin(), 1, 5, 100, 5, None), "P_Axle_Pin": (ax, 6, 5, 100, 5, None)}


def mesh_of(w, name):
    s = w.solids().vals()[0]
    b = s.BoundingBox()
    s = s.translate(cq.Vector(-(b.xmin + b.xmax) / 2, -(b.ymin + b.ymax) / 2, -b.zmin))
    PARTS.mkdir(parents=True, exist_ok=True)
    cq.exporters.export(cq.Workplane(obj=s), str(PARTS / f"{name}.step"))
    f = TMP / f"{name}.stl"
    s.exportStl(str(f), 0.015, 0.10)
    m = trimesh.load(f)
    if not m.is_watertight:                                                  # weld micron-long fillet end edges
        m.merge_vertices(digits_vertex=3); m.update_faces(m.nondegenerate_faces()); m.update_faces(m.unique_faces()); m.remove_unreferenced_vertices()
        m.export(f)
    return m


def overhangs(m, limit=50.0):
    """Down-facing regions steeper than 'limit' deg from vertical, off the bed. Returns the regions with their bridge span."""
    n, c, a = m.face_normals, m.triangles_center, m.area_faces
    bad = (n[:, 2] < -math.sin(math.radians(limit))) & (c[:, 2] > 0.25) & (a > 1e-5)
    idx = np.nonzero(bad)[0]
    if not len(idx):
        return []
    adj = m.face_adjacency
    adj = adj[bad[adj].all(1)]
    comp = trimesh.graph.connected_components(adj, nodes=idx)
    out = []
    for g in comp:
        area = float(a[g].sum())
        if area < 1.0:
            continue
        p = unary_union([Polygon(t[:, :2]).buffer(1e-4) for t in m.triangles[g]])
        r = np.array(p.minimum_rotated_rectangle.exterior.coords)
        d = sorted(np.hypot(*(r[1:3] - r[:2]).T))
        # widest strip that has to be spanned: twice the largest inscribed radius
        lo, hi = 0.0, 40.0
        for _ in range(18):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if not p.buffer(-mid).is_empty else (lo, mid)
        out.append(dict(area_mm2=round(area, 1), span_mm=round(2 * lo, 1), box_mm=[round(float(v), 1) for v in d], z=round(float(c[g][:, 2].min()), 1)))
    return sorted(out, key=lambda q: -q["span_mm"])


def best_angle(m):
    h = m.convex_hull.vertices[:, :2]
    f = lambda a: np.ptp(h @ np.array([[math.cos(math.radians(a)), math.sin(math.radians(a))], [-math.sin(math.radians(a)), math.cos(math.radians(a))]]), axis=0).max()
    return min(range(0, 180, 5), key=f)


def footprint(m, gap):
    t = m.triangles[:, :, :2]
    u, v = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]
    ok = np.abs(u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]) > 1e-3
    return unary_union([Polygon(q) for q in t[ok]]).buffer(gap, join_style=2)


NEST = {"P_Arm_R": (238.5676, 98.904, 118.411), "P_Arm_L": (190.2766, 168.848, 134.458)}   # the two C-arms nest on one plate


def pack(items):
    placed = {}; res = {}
    order = sorted(items, key=lambda k: -items[k]["fp"].area)
    order.sort(key=lambda k: items[k]["start"] is None)
    for k in order:
        it = items[k]; pl = it["plate"]; placed.setdefault(pl, [])
        if k in NEST:
            a, x, y = NEST[k]
            q = affinity.translate(affinity.rotate(footprint(it["mesh"], 1.0), a, origin=(0, 0)), x, y); b = q.bounds
            assert all(not q.intersects(o) for o in placed[pl]) and min(b) > 0 and max(b) < PLATE, (k, b)
            placed[pl].append(q); res[k] = (pl, a, x, y); continue
        angs = [it["start"]] if it["start"] is not None else list(range(0, 360, 5))
        best = None
        for st in ((1.0,) if it["fp"].area > 20000 else (4.0, 2.0)):
            for ang in angs:
                r = affinity.rotate(it["fp"], ang, origin=(0, 0)); b = r.bounds; w, h = b[2] - b[0], b[3] - b[1]
                lim = PLATE - 1.0
                if w > lim - 1 or h > lim - 1:
                    continue
                if not placed[pl] and it["fp"].area > 20000:
                    xs, ys = [(PLATE - w) / 2], [(PLATE - h) / 2]
                else:
                    xs, ys = np.arange(4, lim - 3 - w, st), np.arange(4, lim - 3 - h, st)
                for y in ys:
                    for x in xs:
                        q = affinity.translate(r, x - b[0], y - b[1])
                        if all(not q.intersects(o) for o in placed[pl]):
                            sc = y + h + 0.3 * (x + w)
                            if best is None or sc < best[0]:
                                best = (sc, ang, x - b[0], y - b[1], q)
                            break
                    if best and best[0] < y:
                        break
            if best:
                break
        if best is None:
            raise RuntimeError(f"no room for {k} on plate {pl + 1}")
        placed[pl].append(best[4]); res[k] = (pl, best[1], best[2], best[3])
    return res


def write_bambu(items, pos, names, settings):
    """Bambu Studio project: one object model file per part, real plates, P2S 0.4 / PLA Basic profile, supports off."""
    NS = 'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p"'
    head = '<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" ' + NS + '>\n'
    keys = list(items); npl = max(p[0] for p in pos.values()) + 1; cols = math.ceil(math.sqrt(npl))
    objs, build, cfg, rel, inst = [], [], [], [], {}
    z = zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED, compresslevel=9)
    for i, k in enumerate(keys, 1):
        m = items[k]["mesh"]; mid, oid = 2 * i - 1, 2 * i; hz = float(m.bounds[1][2]) / 2
        v = "".join(f'<vertex x="{x:.5f}" y="{y:.5f}" z="{q - hz:.5f}"/>\n' for x, y, q in m.vertices)
        t = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>\n' for a, b, c in m.faces)
        z.writestr(f"3D/Objects/object_{i}.model", head + f'<metadata name="BambuStudio:3mfVersion">1</metadata>\n<resources>\n<object id="{mid}" p:UUID="{uuid.uuid5(uuid.NAMESPACE_DNS, k)}" type="model">\n<mesh>\n<vertices>\n{v}</vertices>\n<triangles>\n{t}</triangles>\n</mesh>\n</object>\n</resources>\n<build/>\n</model>\n')
        rel.append(f'<Relationship Target="/3D/Objects/object_{i}.model" Id="rel-{i}" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>')
        objs.append(f'<object id="{oid}" p:UUID="{uuid.uuid5(uuid.NAMESPACE_URL, k)}" type="model"><components><component p:path="/3D/Objects/object_{i}.model" objectid="{mid}" p:UUID="{uuid.uuid5(uuid.NAMESPACE_OID, k)}" transform="1 0 0 0 1 0 0 0 1 0 0 {hz:.6f}"/></components></object>')
        pl, ang, tx, ty = pos[k]; c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        X, Y = tx + (pl % cols) * STRIDE, ty - (pl // cols) * STRIDE
        build.append(f'<item objectid="{oid}" p:UUID="{uuid.uuid5(uuid.NAMESPACE_X500, k)}" transform="{c:.9f} {s:.9f} 0 {-s:.9f} {c:.9f} 0 0 0 1 {X:.5f} {Y:.5f} 0" printable="1"/>')
        inst.setdefault(pl, []).append(oid)
        cfg.append(f'''  <object id="{oid}">
    <metadata key="name" value="{k}"/>
    <metadata key="extruder" value="1"/>
    <metadata key="sparse_infill_density" value="{items[k]['infill']}%"/>
    <metadata key="sparse_infill_pattern" value="{'zig-zag' if items[k]['infill'] == 100 else 'gyroid'}"/>
    <metadata key="wall_loops" value="{items[k]['walls']}"/>{BRIM if 'Pin_' in k + '_' and 'Pinion' not in k else ''}
    <metadata face_count="{len(m.faces)}"/>
    <part id="{mid}" subtype="normal_part">
      <metadata key="name" value="{k}"/>
      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 {hz:.6f} 0 0 0 1"/>
      <mesh_stat face_count="{len(m.faces)}" edges_fixed="0" degenerate_facets="0" facets_removed="0" facets_reversed="0" backwards_edges="0"/>
    </part>
  </object>''')
    z.writestr("3D/3dmodel.model", head + '<metadata name="Application">BambuStudio-02.09.02.62</metadata>\n<metadata name="BambuStudio:3mfVersion">1</metadata>\n<metadata name="Title">Desktop 3D scanner Rev 3</metadata>\n<resources>\n' + "\n".join(objs) + "\n</resources>\n<build>\n" + "\n".join(build) + "\n</build>\n</model>\n")
    z.writestr("3D/_rels/3dmodel.model.rels", '<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n' + "\n".join(rel) + "\n</Relationships>\n")
    plates, ident = [], 100
    for pl in range(npl):
        ins = ""
        for oid in inst[pl]:
            ident += 1
            ins += f'    <model_instance>\n      <metadata key="object_id" value="{oid}"/>\n      <metadata key="instance_id" value="0"/>\n      <metadata key="identify_id" value="{ident}"/>\n    </model_instance>\n'
        plates.append(f'  <plate>\n    <metadata key="plater_id" value="{pl + 1}"/>\n    <metadata key="plater_name" value="{names[pl]}"/>\n    <metadata key="locked" value="false"/>\n    <metadata key="bed_type" value="Textured PEI Plate"/>\n    <metadata key="gcode_file" value=""/>\n{ins}  </plate>')
    z.writestr("Metadata/model_settings.config", '<?xml version="1.0" encoding="UTF-8"?>\n<config>\n' + "\n".join(cfg) + "\n" + "\n".join(plates) + "\n  <assemble>\n  </assemble>\n</config>\n")
    z.writestr("Metadata/project_settings.config", json.dumps(settings, indent=4))
    z.writestr("Metadata/slice_info.config", '<?xml version="1.0" encoding="UTF-8"?>\n<config>\n  <header>\n    <header_item key="X-BBL-Client-Type" value="slicer"/>\n    <header_item key="X-BBL-Client-Version" value="02.09.02.62"/>\n  </header>\n</config>\n')
    z.writestr("[Content_Types].xml", '<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>\n <Default Extension="png" ContentType="image/png"/>\n</Types>\n')
    z.writestr("_rels/.rels", '<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n <Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n</Relationships>\n')
    z.close()


BRIM = '\n    <metadata key="brim_type" value="outer_only"/>\n    <metadata key="brim_width" value="4"/>'
INI = dict(bed_shape="0x0,256x0,256x256,0x256", max_print_height=256, nozzle_diameter=0.4, filament_diameter=1.75, filament_density=1.26, layer_height=0.2, first_layer_height=0.2,
           top_solid_layers=5, bottom_solid_layers=4, fill_pattern="gyroid", support_material=0, brim_width=0, skirts=0, gcode_flavor="marlin2", temperature=220, first_layer_temperature=220,
           bed_temperature=60, first_layer_bed_temperature=60, perimeter_speed=300, external_perimeter_speed=200, small_perimeter_speed=100, infill_speed=270, solid_infill_speed=250,
           top_solid_infill_speed=200, bridge_speed=50, gap_fill_speed=250, travel_speed=500, first_layer_speed=50, filament_max_volumetric_speed=21, slowdown_below_layer_time=6,
           default_acceleration=6000, perimeter_acceleration=5000, infill_acceleration=8000, first_layer_acceleration=500, machine_max_acceleration_x=20000, machine_max_acceleration_y=20000,
           machine_max_acceleration_extruding=20000, machine_max_acceleration_travel=20000, machine_max_feedrate_x=500, machine_max_feedrate_y=500, machine_max_jerk_x=9, machine_max_jerk_y=9,
           overhangs=1, thick_bridges=0, infill_overlap="15%", use_relative_e_distances=1, layer_gcode="G92 E0")


def slice_stl(stl, walls, infill, extra=(), gcode=None):
    ini = TMP / "p2s.ini"; ini.write_text("\n".join(f"{k} = {v}" for k, v in INI.items()))
    g = gcode or stl.with_suffix(".gcode")
    fp = ["--fill-pattern", "rectilinear"] if infill == 100 else []
    r = subprocess.run(["prusa-slicer", "--export-gcode", "--load", str(ini), "--perimeters", str(walls), "--fill-density", f"{infill}%", *fp, "--dont-arrange", *extra, "-o", str(g), str(stl)], capture_output=True, text=True)
    if r.returncode or not g.exists():
        raise RuntimeError(r.stdout[-800:] + r.stderr[-800:])
    t = g.read_text(errors="ignore")
    d = re.search(r"estimated printing time \(normal mode\) = (.+)", t).group(1)
    sec = sum(int(a) * {"d": 86400, "h": 3600, "m": 60, "s": 1}[b] for a, b in re.findall(r"(\d+)([dhms])", d))
    log = (r.stdout + r.stderr); i = log.find("print warning"); warn = [l.strip() for l in log[i:].splitlines() if l.strip() and "Slicing result" not in l and "=>" not in l] if i >= 0 else []
    return dict(g=float(re.search(r"filament used \[g\] = ([\d.]+)", t).group(1)), min=round(sec / 60, 1), layers=t.count(";LAYER_CHANGE"), support=t.count(";TYPE:Support material"), warnings=warn)


PLATE_NAMES = ["1 Base front (body color)", "2 Base rear (body color)", "3 Platter (light)", "4 Arm halves (light)", "5 Phone vise and battery hatch (body color)", "6 Knobs, pinion and pins (accent)"]


def main():
    TMP.mkdir(parents=True, exist_ok=True)
    for f in list(PARTS.glob("*.step")) + list(TMP.glob("*")):
        f.unlink()
    items, audit = {}, {}
    for n, (w, q, walls, infill, plate, start) in oriented().items():
        m = mesh_of(w, n)
        ext = m.extents
        r = slice_stl(TMP / f"{n}.stl", walls, infill, ("--center", "128,128", "--rotate", str(start if start is not None else best_angle(m))))
        audit[n] = dict(qty=q, walls=walls, infill=infill, plate=plate + 1, watertight=bool(m.is_watertight), volume_cm3=round(m.volume / 1e3, 2), size_mm=[round(float(v), 1) for v in ext],
                        flat_on_bed_mm2=round(float(m.area_faces[(m.triangles_center[:, 2] < 0.01)].sum()), 1), printed_g=r["g"], min=r["min"], overhangs=overhangs(m), slicer_warnings=r["warnings"])
        a = audit[n]; print(n, a["watertight"], a["size_mm"], a["printed_g"], "g", a["min"], "min", [(o["span_mm"], o["box_mm"], o["z"], o["area_mm2"]) for o in a["overhangs"] if o["span_mm"] > 1.6][:12], a["slicer_warnings"][:6], flush=True)
        for k in range(q):
            items[n if q == 1 else f"{n}_{k + 1}"] = dict(mesh=m, walls=walls, infill=infill, plate=plate, start=start, fp=footprint(m, 1.6))
    (ROOT / "analysis" / "print_audit.json").write_text(json.dumps(audit, indent=1))
    pos = pack(items)
    npl = max(p[0] for p in pos.values()) + 1
    plates = []
    for pl in range(npl):
        ks = [k for k in items if pos[k][0] == pl]; ms = []
        for k in ks:
            m = items[k]["mesh"].copy(); _, ang, tx, ty = pos[k]
            m.apply_transform(trimesh.transformations.rotation_matrix(math.radians(ang), [0, 0, 1])); m.apply_translation([tx, ty, 0]); ms.append(m)
        sc = trimesh.util.concatenate(ms); f = TMP / f"plate_{pl + 1}.stl"; sc.export(f)
        parts_g = sum(audit[re.sub(r"_\d$", "", k) if re.sub(r"_\d$", "", k) in audit else k]["printed_g"] for k in ks)
        w = max(items[k]["walls"] for k in ks) if pl in (3, 4, 5) else 3; inf = 40 if pl in (3, 4, 5) else 15 if pl != 2 else 20
        r = slice_stl(f, w, inf, ())
        ft = [footprint(m, 0.9) for m in ms]                                  # true mesh outlines, 0.9 mm margin on each part
        over = [(ks[i], ks[j]) for i in range(len(ks)) for j in range(i + 1, len(ks)) if ft[i].intersection(ft[j]).area > 0.01]
        gap = min((ft[i].distance(ft[j]) + 1.8 for i in range(len(ks)) for j in range(i + 1, len(ks))), default=None)
        plates.append(dict(plate=pl + 1, name=PLATE_NAMES[pl], parts=ks, bounds=[[round(float(v), 1) for v in q] for q in sc.bounds], mass_g=round(parts_g, 1), sliced_g=r["g"], hours=round(r["min"] / 60, 2), layers=r["layers"], support_moves=r["support"], overlaps=over, min_part_gap_mm=round(gap, 2) if gap else None))
        print(plates[-1], flush=True)
    settings = json.loads(TEMPLATE.read_text())
    write_bambu(items, pos, PLATE_NAMES, settings)
    json.dump({k: list(map(float, v)) for k, v in pos.items()}, open(TMP / "placement.json", "w"))
    tot = dict(parts=len(items), unique=len(audit), plates=npl, mass_g=round(sum(p["mass_g"] for p in plates)), hours=round(sum(p["hours"] for p in plates), 1))
    (ROOT / "analysis" / "print_audit.json").write_text(json.dumps(dict(total=tot, plates=plates, parts=audit), indent=1))
    print(tot)


if __name__ == "__main__":
    main()
