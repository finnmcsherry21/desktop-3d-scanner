"""Blender (bpy, Cycles) studio: materials, softboxes, sweep backdrop, mesh loading. Used by render_rev3.py."""
import json, math
from pathlib import Path
import bpy
from mathutils import Vector, Matrix, Euler

ROOT = Path(__file__).resolve().parents[1]
MESH = ROOT / "tmp" / "rev3"
PY, PZ = -180.0, 62.0
MAN = None
S = 0.01                                    # 1 blender unit = 100 mm

PALETTE = {  # name: (linear rgb, metallic, roughness, coat)
    "body": ((0.046, 0.053, 0.063), 0.0, 0.50, 0.0),
    "light": ((0.70, 0.665, 0.60), 0.0, 0.42, 0.0),
    "accent": ((0.70, 0.150, 0.028), 0.0, 0.38, 0.1),
    "steel": ((0.62, 0.62, 0.63), 1.0, 0.24, 0.0),
    "brass": ((0.72, 0.50, 0.20), 1.0, 0.30, 0.0),
    "pad": ((0.010, 0.010, 0.011), 0.0, 0.85, 0.0),
    "glass": ((0.004, 0.005, 0.008), 0.0, 0.05, 0.6),
    "phone": ((0.30, 0.34, 0.40), 0.85, 0.32, 0.0),
    "cam": ((0.020, 0.020, 0.021), 0.0, 0.42, 0.0),
    "camring": ((0.03, 0.03, 0.032), 0.0, 0.75, 0.0),
    "pcb": ((0.01, 0.05, 0.03), 0.0, 0.4, 0.2),
    "battery": ((0.02, 0.07, 0.20), 0.0, 0.35, 0.2),
    "motor": ((0.05, 0.05, 0.055), 0.6, 0.4, 0.0),
    "clay": ((0.060, 0.165, 0.175), 0.0, 0.32, 0.3),
}


def mat_for(n):
    if n.startswith(("P_Arm", "P_Platter")): return "light"
    if n.startswith(("P_Lock", "P_Thumb", "P_Clamp", "P_Camera_Stop", "P_Pinion", "P_Pilot", "P_Axle")): return "accent"
    if n.startswith("P_"): return "body"
    if n.startswith(("B_", "H_")): return "steel"
    if n.startswith("I_"): return "brass"
    if n.startswith("F_"): return "pad"
    if n.startswith(("X_Phone_Screen", "X_Phone_Lens", "X_Camera_Glass")): return "glass"
    if n.startswith("X_Phone"): return "phone"
    if n.startswith("X_Camera_Ring"): return "camring"
    if n.startswith("X_Camera"): return "cam"
    if n.startswith("E_Batt"): return "battery"
    if n.startswith(("E_NEMA", "E_Cap", "E_DC")): return "motor"
    return "pcb"


def reset(res, samples, bg=(0.80, 0.79, 0.77), floor=True, shadow_floor_z=-0.6, sweep_y=700, sweep_rz=0):
    global MAN
    MAN = json.loads((MESH / "manifest.json").read_text())
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.device = "CPU"
    sc.cycles.max_bounces = 6
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.threads_mode = "FIXED"; sc.render.threads = 6
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.view_settings.exposure = 0.0
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.75, 0.80, 0.88, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.35
    for k, (c, m, r, coat) in PALETTE.items():
        mt = bpy.data.materials.new(k); mt.use_nodes = True
        b = mt.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*c, 1); b.inputs["Metallic"].default_value = m; b.inputs["Roughness"].default_value = r
        b.inputs["Coat Weight"].default_value = coat
    if floor:                                                                # seamless sweep: floor, quarter arc, wall
        mt = bpy.data.materials.new("sweep"); mt.use_nodes = True
        b = mt.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (*bg, 1); b.inputs["Roughness"].default_value = 0.75
        z0, y0, r, ang = shadow_floor_z * S, sweep_y * S, 14.0, math.radians(sweep_rz)
        prof = [(-60.0, z0)] + [(y0 + r * math.sin(t), z0 + r - r * math.cos(t)) for t in [math.pi / 2 * i / 48 for i in range(49)]] + [(y0 + r, 60.0)]
        v, f = [], []
        for y, z in prof:
            for x in (-80.0, 80.0):
                v.append((x * math.cos(ang) - y * math.sin(ang), x * math.sin(ang) + y * math.cos(ang), z))
        f = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(prof) - 1)]
        me = bpy.data.meshes.new("sweep"); me.from_pydata(v, [], f); me.materials.append(mt)
        for q in me.polygons: q.use_smooth = True
        bpy.context.collection.objects.link(bpy.data.objects.new("sweep", me))
    return sc


def softbox(loc, target, size, power, color=(1, 1, 1)):
    l = bpy.data.lights.new("sb", "AREA"); l.shape = "RECTANGLE"; l.size, l.size_y = size; l.energy = power; l.color = color
    o = bpy.data.objects.new("sb", l); bpy.context.collection.objects.link(o)
    o.location = [v * S for v in loc]
    d = Vector([t * S for t in target]) - o.location
    o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return o


def lights(k=1.0, cx=0.0):
    softbox((cx - 700, -500, 1000), (cx, -100, 100), (7, 7), 620 * k, (1.0, 0.97, 0.93))
    softbox((cx + 900, -300, 520), (cx, -100, 100), (3, 8), 260 * k, (0.90, 0.95, 1.0))
    softbox((cx + 100, 900, 800), (cx, 0, 80), (9, 3), 420 * k)


CACHE = {}


def load(group, xf=None, skip=(), only=None, offset=None, mats=None):
    """xf: 4x4 in mm. offset: callable name -> (dx, dy, dz) mm in the local frame."""
    out = []
    for n, f, g in MAN[group]:
        if any(n.startswith(s) for s in skip) or (only and not any(n.startswith(s) for s in only)):
            continue
        bpy.ops.wm.stl_import(filepath=str(MESH / f))
        o = bpy.context.object
        o.name = n
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(28))
        o.data.materials.clear(); o.data.materials.append(bpy.data.materials[(mats or mat_for)(n)])
        m = Matrix.Translation(Vector(offset(n))) if offset else Matrix.Identity(4)
        m = (xf or Matrix.Identity(4)) @ m
        o.matrix_world = Matrix.Scale(S, 4) @ m
        out.append(o)
    return out


def arm_xf(el, base=None):
    return (base or Matrix.Identity(4)) @ Matrix.Translation((0, PY, PZ)) @ Matrix.Rotation(math.radians(-el), 4, "X")


def move(x=0, y=0, z=0, rz=0):
    return Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(rz), 4, "Z")


def scanner(el, mode, base=None, stop=False):
    for g in ("static", "platter", "drive", f"lock{el}"):
        load(g, base)
    a = arm_xf(el, base)
    load("arm", a)
    if mode == "phone":
        load("vise", a); load("phone", a)
    elif mode == "camera":
        load("camera", a)
        if stop: load("stop", a)


def vase(base=None, z0=78.5, k=1.0):
    """Turned clay vase, the thing being scanned."""
    prof = [(0, 0), (27, 0), (29, 2), (37, 22), (41, 42), (37, 64), (25, 86), (17, 100), (17, 110), (23, 121), (21.5, 121.6), (15, 110), (14, 100), (0, 96)]
    from mathutils.geometry import interpolate_bezier
    P = [Vector((a, 0, b)) for a, b in prof]; Q = [P[0], P[1]]
    for i in range(1, len(P) - 3):
        t0, t1 = (P[i + 1] - P[i - 1]) / 6, (P[i + 2] - P[i]) / 6
        Q += list(interpolate_bezier(P[i], P[i] + t0, P[i + 1] - t1, P[i + 1], 10))[1:]
    Q += P[-2:]; n = 128; v, f = [], []
    for q in Q:
        for j in range(n):
            a = 2 * math.pi * j / n; v.append((q.x * k * math.cos(a), q.x * k * math.sin(a), z0 + q.z * k))
    for i in range(len(Q) - 1):
        for j in range(n):
            f.append((i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j))
    me = bpy.data.meshes.new("vase"); me.from_pydata(v, [], f); me.materials.append(bpy.data.materials["clay"])
    for q in me.polygons: q.use_smooth = True
    o = bpy.data.objects.new("vase", me); bpy.context.collection.objects.link(o)
    o.matrix_world = Matrix.Scale(S, 4) @ (base or Matrix.Identity(4)); return o


def screen(img, a):
    """Lit camera preview on the stand-in phone. a: arm transform."""
    x0, x1, y, z0, z1 = -34.0, 34.0, -279.62, 65.6, 216.4
    me = bpy.data.meshes.new("scr"); me.from_pydata([(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new()
    for i, c in enumerate([(0, 0), (1, 0), (1, 1), (0, 1)]): uv.data[i].uv = c
    mt = bpy.data.materials.new("scr"); mt.use_nodes = True; nt = mt.node_tree; b = nt.nodes["Principled BSDF"]
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(str(img))
    b.inputs["Base Color"].default_value = (0.004, 0.005, 0.008, 1); b.inputs["Roughness"].default_value = 0.06
    nt.links.new(t.outputs["Color"], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = 0.8
    me.materials.append(mt); o = bpy.data.objects.new("scr", me); bpy.context.collection.objects.link(o); o.matrix_world = Matrix.Scale(S, 4) @ a


def cam(loc, target, lens=70, ortho=None, clip=100):
    c = bpy.data.cameras.new("c"); o = bpy.data.objects.new("c", c); bpy.context.collection.objects.link(o)
    o.location = [v * S for v in loc]
    d = Vector([t * S for t in target]) - o.location
    o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    c.lens = lens; c.clip_end = 1000
    if ortho: c.type = "ORTHO"; c.ortho_scale = ortho * S
    bpy.context.scene.camera = o
    return o


def project(pt_mm):
    """World mm -> pixel, for 2D callouts."""
    from bpy_extras.object_utils import world_to_camera_view
    sc = bpy.context.scene; bpy.context.view_layer.update()
    v = world_to_camera_view(sc, sc.camera, Vector([p * S for p in pt_mm]))
    return v.x * sc.render.resolution_x, (1 - v.y) * sc.render.resolution_y


def shoot(path):
    bpy.context.scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
