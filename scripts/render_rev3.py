#!/usr/bin/env python3
"""Studio renders. Run export_meshes.py and make_3mf.py first.  render_rev3.py [draft] hero modes ortho exploded plates steps"""
import json, math, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from studio import *
from PIL import Image, ImageDraw, ImageFont

A = set(sys.argv[1:]); D = "draft" in A
W = ROOT / "tmp" / ("draft" if D else "render"); W.mkdir(parents=True, exist_ok=True)
DOCS, CAD_ = (W, W) if D else (ROOT / "docs", ROOT / "CAD")
Q = 0.5 if D else 1.0
N = lambda s: 24 if D else s
INK, MUTE, ACC = (28, 31, 36), (104, 108, 114), (196, 84, 28)


def font(px, bold=False):
    for f in (("DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf") if bold else ("DejaVuSans.ttf", "LiberationSans-Regular.ttf")):
        for d in ("/usr/share/fonts/truetype/dejavu/", "/usr/share/fonts/truetype/liberation/"):
            if Path(d + f).exists(): return ImageFont.truetype(d + f, int(px))
    return ImageFont.load_default(int(px))


def R(w, h): return int(w * Q), int(h * Q)


def world(p, el):
    v = arm_xf(el) @ Vector(p); return v.x, v.y, v.z


def lcd():
    """What the phone sees at 15 deg, with a plain camera UI."""
    f = W / "lcd.png"
    if f.exists(): return f
    reset((680, 1508), N(64), sweep_y=500); lights(1.0); load("platter"); load("static", only=("P_Base",)); vase()
    a = arm_xf(15); p = a @ Vector((-17, -262, 199)); t = a @ Vector((-17, 0, 175))
    cam(p, t, 25); shoot(f)
    im = Image.open(f).convert("RGB"); d = ImageDraw.Draw(im); w, h = im.size
    d.rectangle((0, h - 300, w, h), fill=(8, 9, 11)); d.rectangle((0, 0, w, 90), fill=(8, 9, 11))
    d.ellipse((w / 2 - 78, h - 215, w / 2 + 78, h - 59), outline=(255, 255, 255), width=9); d.ellipse((w / 2 - 60, h - 197, w / 2 + 60, h - 77), fill=(255, 255, 255))
    d.text((w / 2, h - 255), "PHOTO", font=font(30, True), fill=(250, 200, 70), anchor="mm")
    m = Image.new("L", im.size, 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), 60, fill=255)
    Image.composite(im, Image.new("RGB", im.size, (4, 4, 6)), m).save(f); return f


def hero():
    im = lcd(); reset(R(2400, 1500), N(160), bg=(0.90, 0.885, 0.86), sweep_y=900); lights(1.25); wall()
    a, b = move(-215, -90, 0, -46), move(215, 190, 0, 44)
    scanner(15, "phone", a); vase(a); screen(im, arm_xf(15, a)); scanner(75, "camera", b); camera_back(im, arm_xf(75, b)); vase(b)
    cam((-60, -2350, 900), (-100, -20, 150), 73); shoot(DOCS / "assembly_iso.png")


def wall():
    """Lifts the backdrop so the dark parts read against it."""
    softbox((0, 500, 1500), (0, 2200, 500), (14, 6), 900, (1.0, 0.98, 0.95))
    bpy.context.scene.view_settings.exposure = 0.25


def camera_back(img, a):
    """Screen and eyepiece on the stand-in camera body, so it reads as a camera from behind."""
    def add(x0, x1, z0, z1, y0, y1, mat, bev):
        bpy.ops.mesh.primitive_cube_add(size=1); o = bpy.context.object
        o.data.transform(Matrix.Translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)) @ Matrix.Diagonal((x1 - x0, y1 - y0, z1 - z0, 1)))
        m = o.modifiers.new("b", "BEVEL"); m.width = bev; m.segments = 5
        o.data.materials.append(bpy.data.materials[mat]); o.matrix_world = Matrix.Scale(S, 4) @ a
    add(-40, 26, 124, 172, -247.4, -244, "camring", 1.6); add(-13, 13, 183, 197, -250.5, -240, "camring", 2.5); add(-9, 9, 186, 194, -250.9, -248, "glass", 0.4)
    for x, z in ((42, 160), (42, 146), (42, 132)):
        add(x - 4.5, x + 4.5, z - 4.5, z + 4.5, -246.6, -244, "camring", 1.0)
    me = bpy.data.meshes.new("lcd2"); y = -247.5; me.from_pydata([(-37, y, 127), (23, y, 127), (23, y, 169), (-37, y, 169)], [], [(0, 1, 2, 3)]); uv = me.uv_layers.new()
    for i, c in enumerate([(0, 0.40), (1, 0.40), (1, 0.716), (0, 0.716)]): uv.data[i].uv = c
    mt = bpy.data.materials.new("lcd2"); mt.use_nodes = True; nt = mt.node_tree; b = nt.nodes["Principled BSDF"]; t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(str(img))
    b.inputs["Base Color"].default_value = (0.004, 0.005, 0.008, 1); b.inputs["Roughness"].default_value = 0.08; nt.links.new(t.outputs["Color"], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = 0.9
    me.materials.append(mt); o = bpy.data.objects.new("lcd2", me); bpy.context.collection.objects.link(o); o.matrix_world = Matrix.Scale(S, 4) @ a


def label(im, items):
    d = ImageDraw.Draw(im); k = im.width / 1300
    for (x, y), (tx, ty), t, anc in items:
        f = font(23 * k); lines = t.split("\n"); bb = [d.textbbox((0, 0), q, font=f) for q in lines]; w = max(b[2] for b in bb); lh = 30 * k; h = lh * len(lines)
        x0 = tx if anc == "l" else tx - w if anc == "r" else tx - w / 2
        ex = x0 - 12 * k if anc == "l" else x0 + w + 12 * k if anc == "r" else tx
        d.line((x, y, ex, ty), fill=INK, width=max(1, int(2.2 * k))); d.ellipse((x - 5 * k, y - 5 * k, x + 5 * k, y + 5 * k), fill=ACC)
        d.rounded_rectangle((x0 - 12 * k, ty - h / 2 - 7 * k, x0 + w + 12 * k, ty + h / 2 + 7 * k), 8 * k, fill=(250, 249, 247))
        for i, q in enumerate(lines): d.text((x0, ty - h / 2 + i * lh + lh / 2), q, font=f, fill=INK, anchor="lm")


def modes():
    im = lcd(); out = []; S_ = 1300 * Q, 1300 * Q
    P = lambda p, el: project(world(p, el))
    reset(R(1300, 1300), N(160), bg=(0.90, 0.885, 0.86), sweep_y=700, sweep_rz=-25); lights(1.1); wall(); scanner(15, "phone"); vase(); screen(im, arm_xf(15))
    cam((-560, -1010, 470), (-14, -352, 258), 108); shoot(W / "a.png")
    pa = dict(jaw=P((45, -285, 122), 15), lip=P((-36, -292, 120), 15), ledge=P((-20, -292, 63), 15), knob=P((-60, -255.7, 97.3), 15))
    out.append((W / "a.png", "A   Phone", "Screw vise, 58 to 95 mm wide", pa))
    reset(R(1300, 1300), N(160), bg=(0.90, 0.885, 0.86), sweep_y=700, sweep_rz=-25); lights(1.1); wall(); scanner(15, "camera", stop=True); camera_back(im, arm_xf(15)); vase()
    cam((-600, -900, 330), (0, -300, 232), 104); shoot(W / "b.png")
    pb = dict(wheel=P((-16, -224, 103), 15), deck=P((-28, -205, 113), 15), stop=P((6, -253.6, 115), 15))
    out.append((W / "b.png", "B   Camera", "Standard 1/4\"-20 tripod screw, up to 750 g", pb))
    json.dump({k[1]: {n: list(map(float, v)) for n, v in k[3].items()} for k in out}, open(W / "modes.json", "w")); compose_modes(out)


LAB = {"A": dict(jaw=(1100, 560, "Sliding jaw,\nfoam faced", "c"), lip=(150, 560, "Retaining lips hold the\nfront edge of the phone", "l"), ledge=(330, 1130, "Ledge carries the weight,\nslotted for a cable", "l"), knob=(60, 800, "Clamp screw", "l")),
       "B": dict(wheel=(90, 1000, "Captive thumbwheel turns\nthe 1/4\"-20 screw", "l"), deck=(90, 760, "Foam-faced deck", "l"), stop=(985, 900, "Anti-twist stop\n(optional)", "l"))}


def compose_modes(out):
    k = Q; Wd = Image.new("RGB", (int(2640 * k), int(1480 * k)), (244, 243, 240)); d = ImageDraw.Draw(Wd)
    for i, (f, t, s, pts) in enumerate(out):
        im = Image.open(f).convert("RGB"); label(im, [(pts[n], (v[0] * k, v[1] * k), v[2], v[3]) for n, v in LAB[t[0]].items() if n in pts])
        x = int((10 + i * 1320) * k); Wd.paste(im, (x, int(170 * k)))
        d.text((x + 24 * k, 62 * k), t, font=font(50 * k, True), fill=INK, anchor="lm"); d.text((x + 24 * k, 122 * k), s, font=font(30 * k), fill=MUTE, anchor="lm")
    Wd.save(DOCS / "mount_modes_closeup.png")


def ortho():
    """Front, side and top at one scale, with dimensions."""
    k = Q; ppm = 2.3 * k                                                     # px per mm
    V = {}
    for nm, loc, tgt, wmm, hmm, up in (("side", (4000, -140, 190), (0, -140, 190), 640, 420, None), ("front", (0, -4000, 190), (0, 0, 190), 340, 420, None), ("top", (0, -140, 4000), (0, -140, 0), 640, 330, "x")):
        reset((int(wmm * ppm), int(hmm * ppm)), N(128), floor=False, bg=(1, 1, 1)); sc = bpy.context.scene; sc.render.film_transparent = True
        sc.world.node_tree.nodes["Background"].inputs[0].default_value = (1, 1, 1, 1); sc.world.node_tree.nodes["Background"].inputs[1].default_value = 0.8
        lights(0.75); scanner(15, "phone")
        o = cam(loc, tgt, ortho=max(wmm, hmm))
        if nm == "top": o.rotation_euler = Euler((0, 0, math.radians(90)))
        shoot(W / f"o_{nm}.png"); V[nm] = [Image.open(W / f"o_{nm}.png"), lambda p, m=o: None]
        V[nm][1] = {n: project(p) for n, p in {"o": (0, 0, 0), "x": (0, 0, 0)}.items()}
    json.dump({n: v[1]["o"] for n, v in V.items()}, open(W / "ortho.json", "w")); compose_ortho()


def compose_ortho():
    k = Q; ppm = 2.3 * k; O = json.load(open(W / "ortho.json")); im = Image.new("RGB", (int(2640 * k), int(2060 * k)), (248, 247, 245)); d = ImageDraw.Draw(im)
    at = {"side": (120 * k, 180 * k), "front": (1740 * k, 180 * k), "top": (120 * k, 1230 * k)}
    for n, (x, y) in at.items():
        q = Image.open(W / f"o_{n}.png").convert("RGBA"); im.paste(q, (int(x), int(y)), q)
    def pt(v, a, b):                                                         # view coordinates in mm: side (y, z), front (x, z), top (y, x)
        ox, oy = O[v]; x, y = at[v]
        return (x + ox + a * ppm, y + oy - b * ppm) if v != "top" else (x + ox + a * ppm, y + oy + b * ppm)
    def dim(p, q, t, off=0, vert=False):
        f = font(25 * k); lw = max(1, int(2 * k)); c = INK
        if vert:
            x = p[0] + off; d.line((p[0], p[1], x + math.copysign(10 * k, off), p[1]), fill=(170, 172, 176), width=lw); d.line((q[0], q[1], x + math.copysign(10 * k, off), q[1]), fill=(170, 172, 176), width=lw)
            d.line((x, p[1], x, q[1]), fill=c, width=lw); e = [(x, p[1]), (x, q[1])]; m = (x, (p[1] + q[1]) / 2); dr = [(0, 1), (0, -1)] if p[1] < q[1] else [(0, -1), (0, 1)]
        else:
            y = p[1] + off; d.line((p[0], p[1], p[0], y + math.copysign(10 * k, off)), fill=(170, 172, 176), width=lw); d.line((q[0], p[1], q[0], y + math.copysign(10 * k, off)), fill=(170, 172, 176), width=lw)
            d.line((p[0], y, q[0], y), fill=c, width=lw); e = [(p[0], y), (q[0], y)]; m = ((p[0] + q[0]) / 2, y); dr = [(1, 0), (-1, 0)] if p[0] < q[0] else [(-1, 0), (1, 0)]
        for (x, y), (u, v) in zip(e, dr):
            a = 13 * k; d.polygon([(x, y), (x + u * a - v * a * .33, y + v * a + u * a * .33), (x + u * a + v * a * .33, y + v * a - u * a * .33)], fill=c)
        w = d.textlength(t, font=f); d.rectangle((m[0] - w / 2 - 8 * k, m[1] - 17 * k, m[0] + w / 2 + 8 * k, m[1] + 17 * k), fill=(248, 247, 245)); d.text(m, t, font=f, fill=c, anchor="mm")
    B = json.load(open(W / "bbox.json"))
    d.text((120 * k, 70 * k), "Desktop 3D scanner, Rev 3", font=font(50 * k, True), fill=INK, anchor="lm"); d.text((120 * k, 124 * k), "Dimensions in mm. Arm at 15° with a 160 x 77 mm phone.", font=font(28 * k), fill=MUTE, anchor="lm")
    dim(pt("side", B["base"][2], 0), pt("side", B["base"][3], 0), f"{B['base'][3] - B['base'][2]:.0f}", 62 * k)
    dim(pt("side", B["all"][2], 0), pt("side", B["base"][3], 0), f"{B['base'][3] - B['all'][2]:.0f}", 122 * k)
    dim(pt("side", B["base"][3], 0), pt("side", B["base"][3], 78.5), "78.5", 60 * k, True)
    dim(pt("side", B["all"][2], B["all"][5]), pt("side", B["all"][2], 0), f"{B['all'][5]:.0f}", -46 * k, True)
    dim(pt("front", -130, 0), pt("front", 130, 0), "260", 62 * k)
    dim(pt("front", 130, 0), pt("front", 130, 114), "114", 66 * k, True)
    dim(pt("top", -300 if False else B["base"][2], 130), pt("top", 0, 130), "292 to platter axis", 52 * k)
    dim(pt("top", 120, -120), pt("top", 120, 120), "Ø240", 66 * k, True)
    x, y = 1740 * k, 1330 * k
    d.text((x, y), "Radii that set the shape", font=font(34 * k, True), fill=INK, anchor="lm")
    for i, (a, b) in enumerate((("Drum plinth", "R130"), ("Waist, both sides", "R260"), ("Nose", "R46"), ("Yoke ears", "R52"), ("Plinth edge", "R7"), ("Vise corners", "R11"), ("Elevation stops", "15 / 35 / 55 / 75°"), ("Phone width", "58 to 95"), ("Camera thread", "1/4\"-20"))):
        yy = y + (62 + i * 58) * k; d.text((x, yy), a, font=font(28 * k), fill=MUTE, anchor="lm"); d.text((x + 760 * k, yy), b, font=font(28 * k, True), fill=INK, anchor="rm"); d.line((x, yy + 29 * k, x + 760 * k, yy + 29 * k), fill=(222, 221, 218), width=max(1, int(k)))
    im.save(DOCS / "assembly_ortho.png")


def centre(o):
    bpy.context.view_layer.update(); c = [o.matrix_world @ Vector(q) for q in o.bound_box]; return sum(c, Vector()) / 8 / S


def exploded():
    reset(R(2300, 2100), N(128), floor=False); sc = bpy.context.scene; sc.render.film_transparent = True
    sc.world.node_tree.nodes["Background"].inputs[0].default_value = (1, 1, 1, 1); sc.world.node_tree.nodes["Background"].inputs[1].default_value = 0.7; lights(0.95)
    def off(n):
        if n.startswith(("P_Splice",)): return (0, 0, 150)
        if n.startswith("P_Base_Front"): return (0, -70, 0)
        if n.startswith(("H_Dowel",)): return (0, -35, 0)
        if n.startswith("E_NEMA"): return (0, 0, 165)
        if n.startswith("P_Motor_Deck"): return (0, 0, 215)
        if n.startswith(("B_608", "P_Axle")): return (0, 0, 110)
        if n.startswith("E_Batt"): return (0, -70, -90)
        if n.startswith("P_Battery"): return (0, -70, -125)
        if n.startswith("F_Foot"): return (0, -70 if int(n[-2:]) < 38 and int(n[-2:]) < 37 else 0, -55)
        if n.startswith("E_"): return (0, 0, 120)
        if n.startswith(("H_M4", "H_M4_nut")): return (60 if "x45" in n else -60, -70, 0)
        return None
    objs = {}
    for o in load("static", skip=("H_M3", "I_"), offset=lambda n: off(n) or (0, 0, 0)): objs[o.name] = o
    for o in load("drive", only=("P_",), offset=lambda n: (0, 0, 262)): objs[o.name] = o
    for o in load("platter", offset=lambda n: (0, 0, 330) if "Platter" in n else (0, 0, 285)): objs[o.name] = o
    base = Matrix.Translation((0, -150, 40)); a = arm_xf(15, base)
    for o in load("lock15", Matrix.Translation((85, -70, 0))): objs[o.name] = o
    for o in load("arm", a, skip=("I_",), offset=lambda n: (-34, 0, 0) if n == "P_Arm_L" else (34, 0, 0) if n == "P_Arm_R" else (62, 0, 0) if n.startswith(("H_M3", "H_M2")) else (0, 0, 34) if n.startswith("F_") else (0, 0, -62)): objs[o.name] = o
    vo = lambda n: {"P_Vise_Body": (0, -40, 70), "P_Vise_Jaw": (75, -40, 70), "P_Clamp_Screw": (-75, -40, 70), "P_Vise_Shoe": (0, 0, 58)}.get(n, (0, 0, 78) if "20_nut" in n else (0, -58, 70) if n.startswith("F_Pad_Back") else (75, -40, 70) if "Pad_Jaw" in n else (0, -40, 70))
    for o in load("vise", a, skip=("I_", "H_Dowel", "H_M4"), offset=vo): objs[o.name] = o
    for o in load("phone", a, offset=lambda n: (0, -70, 225)): objs[o.name] = o
    cam((2100, -2350, 1500), (0, -190, 215), 140); shoot(W / "ex.png")
    names = {"P_Platter_240mm": "Platter, 100-tooth ring gear underneath", "P_Pilot_Pin": "Pilot pin", "P_Pinion_20T": "20-tooth pinion", "P_Motor_Deck": "Motor deck", "E_NEMA17": "NEMA 17 motor", "B_608ZZ_355": "608ZZ rollers, 6 + 1 pilot",
             "E_ESP32": "ESP32, driver, 5 V regulator", "P_Base_Rear": "Base, rear half", "P_Splice_Bar_R": "Splice bars", "P_Base_Front": "Base, front half", "E_Battery_Pack": "12 V battery pack", "P_Battery_Hatch": "Battery hatch",
             "P_Lock_Knob": "Angle-lock knob, M4x50", "P_Arm_R": "Arm, right half", "P_Arm_L": "Arm, left half", "P_Thumbwheel": "Camera thumbwheel, 1/4\"-20", "P_Vise_Shoe": "Quick-release shoe", "P_Vise_Body": "Vise body", "P_Vise_Jaw": "Sliding jaw", "P_Clamp_Screw": "Clamp screw"}
    pin = {"P_Arm_R": a @ Vector((48, -157.7, -8.5)), "P_Arm_L": a @ Vector((-34, -8, 10)), "P_Base_Front": Vector((90, -160, 16)), "P_Base_Rear": Vector((112, 40, 40))}
    json.dump([[t, list(map(float, project(tuple(pin.get(n) or centre(objs[n])))))] for n, t in names.items()], open(W / "ex.json", "w")); compose_exploded()


EXL = ("Clamp screw", "Vise body", "Sliding jaw", "Quick-release shoe", "Arm, left half", "Arm, right half", "Camera thumbwheel, 1/4\"-20", "Angle-lock knob, M4x50", "Base, front half", "12 V battery pack", "Battery hatch")


def compose_exploded():
    k = Q; q = Image.open(W / "ex.png").convert("RGBA"); im = Image.new("RGB", (int(3000 * k), int(2260 * k)), (248, 247, 245)); X0, Y0 = int(350 * k), int(130 * k); im.paste(q, (X0, Y0), q); d = ImageDraw.Draw(im)
    d.text((70 * k, 80 * k), "Desktop 3D scanner, Rev 3: exploded view", font=font(54 * k, True), fill=INK, anchor="lm")
    P = json.load(open(W / "ex.json")); f = font(32 * k)
    for side in ("l", "r"):
        S_ = sorted([(x + X0, y + Y0, t) for t, (x, y) in P if (t in EXL) == (side == "l")], key=lambda a: a[1]); gap = 74 * k; Y = [a[1] for a in S_]
        for _ in range(400):
            for i in range(len(Y) - 1):
                if Y[i + 1] - Y[i] < gap: m = (Y[i] + Y[i + 1]) / 2; Y[i], Y[i + 1] = m - gap / 2, m + gap / 2
        for (x, y, t), ty in zip(S_, Y):
            w = d.textlength(t, font=f); tx = 70 * k if side == "l" else im.width - 70 * k - w; ex = tx + w + 14 * k if side == "l" else tx - 14 * k
            d.line((ex, ty, x, y), fill=(120, 124, 130), width=max(1, int(2 * k))); d.ellipse((x - 6 * k, y - 6 * k, x + 6 * k, y + 6 * k), fill=ACC, outline=(255, 255, 255)); d.text((tx, ty), t, font=f, fill=INK, anchor="lm")
    im.save(CAD_ / "Assembly_Exploded.png")


def plates():
    pos = json.load(open(ROOT / "tmp/print/placement.json")); au = json.loads((ROOT / "analysis/print_audit.json").read_text())
    reset(R(2640, 1900), N(128), floor=False); sc = bpy.context.scene; sc.render.film_transparent = True; sc.world.node_tree.nodes["Background"].inputs[1].default_value = 0.6
    G = 330.0; lights(1.0, 330.0); softbox((330, -900, 1400), (330, -165, 0), (12, 8), 900)
    mt = bpy.data.materials.new("bed"); mt.use_nodes = True; mt.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.42, 0.36, 0.24, 1); mt.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.7
    org = lambda pl: (pl % 3 * G, -(pl // 3) * (G + 34.0)); tags = []
    for pl in range(6):
        x, y = org(pl); bpy.ops.mesh.primitive_cube_add(size=1); o = bpy.context.object; o.data.transform(Matrix.Translation((x + 128, y + 128, -1.5)) @ Matrix.Diagonal((256, 256, 3, 1))); o.data.materials.append(mt); o.matrix_world = Matrix.Scale(S, 4)
    for k, (pl, ang, tx, ty) in pos.items():
        import re; f = ROOT / "tmp/print" / f"{k}.stl"
        if not f.exists(): f = ROOT / "tmp/print" / (re.sub(r"_\d$", "", k) + ".stl")
        bpy.ops.wm.stl_import(filepath=str(f)); o = bpy.context.object; bpy.ops.object.shade_smooth_by_angle(angle=math.radians(28)); o.data.materials.clear(); o.data.materials.append(bpy.data.materials[mat_for(k)])
        x, y = org(int(pl)); o.matrix_world = Matrix.Scale(S, 4) @ Matrix.Translation((x + tx, y + ty, 0)) @ Matrix.Rotation(math.radians(ang), 4, "Z")
    cam((458, -56 - 0.01, 2700), (458, -56, 0), ortho=1010); shoot(W / "pl.png")
    im = Image.new("RGB", (int(2640 * Q), int(2010 * Q)), (248, 247, 245)); q = Image.open(W / "pl.png").convert("RGBA"); im.paste(q, (0, int(110 * Q)), q); d = ImageDraw.Draw(im); T = au["total"]
    d.text((70 * Q, 66 * Q), "Print plates, Bambu Lab P2S, PLA, no supports", font=font(48 * Q, True), fill=INK, anchor="lm"); d.text((im.width - 70 * Q, 66 * Q), f"{T['parts']} parts, {T['mass_g']:,} g, about {T['hours']:.0f} h", font=font(32 * Q), fill=MUTE, anchor="rm")
    for p in au["plates"]:
        x, y = org(p["plate"] - 1); u, v = project((x, y, 0)); v += (110 + 34) * Q; d.text((u, v), p["name"], font=font(28 * Q, True), fill=INK, anchor="lm"); d.text((u, v + 38 * Q), f"{p['mass_g']:.0f} g, {p['hours']:.1f} h, {len(p['parts'])} part" + ("s" if len(p["parts"]) > 1 else ""), font=font(25 * Q), fill=MUTE, anchor="lm")
    im.save(DOCS / "plate_layout.png")


STEPS = [  # title, note, camera, target, lens
    ("Join the base halves", "Two 6 x 30 mm dowels, two splice bars, eight M3x12 screws from below, eight M3 nuts in the bars.", (900, -1250, 900), (0, -110, 60), 96),
    ("Fit the motor and pinion", "Motor to deck: four M3x8. Deck to posts: four M3x12. Pinion grub screw on the shaft flat.", (900, -1100, 950), (0, -55, 90), 88),
    ("Drop in seven 608ZZ bearings", "Six on printed axle pins in the slotted posts, one in the centre seat.", (800, -1000, 1050), (0, -70, 50), 88),
    ("Lay in the electronics", "ESP32 with USB to the rear wall, driver, 5 V regulator, capacitor, power jack. Wire per WIRING.md.", (700, -1000, 1150), (0, -65, 45), 88),
    ("Lower the platter", "The pilot pin goes in the centre bearing. Turn the platter by hand until the teeth drop into mesh.", (900, -1200, 900), (0, 0, 120), 92),
    ("Fit the battery from below", "Slide in the pack, hook the hatch, then two M3x8. Stick on six 12 mm feet.", (800, -1100, -900), (0, -80, 10), 88),
    ("Close the arm around the thumbwheel", "Press the 1/4\"-20 bolt into the wheel first. Four M3x18 and one M2x20.", (1000, -1150, 650), (20, -300, 125), 118),
    ("Hang the arm in the yoke", "M4x45 through the pivot. Knob and M4x50 through the hole for the angle you want.", (950, -1300, 700), (0, -210, 120), 84),
    ("Build the phone vise", "Body to shoe: two M4x30. Slide the clamp screw into the body, lock it with two 2 x 10 mm pins, then wind the jaw on.", (900, -1150, 620), (10, -350, 225), 96)]


def step(i, f):
    t, note, c, tg, lens = STEPS[i]; reset(R(1500, 1100), N(96), floor=False); sc = bpy.context.scene; sc.render.film_transparent = True
    sc.world.node_tree.nodes["Background"].inputs[0].default_value = (1, 1, 1, 1); sc.world.node_tree.nodes["Background"].inputs[1].default_value = 0.8; lights(0.95)
    if c[2] < 0: softbox((300, -700, -900), (0, -80, 0), (9, 9), 700)
    ar = []                                                                  # arrows: (from, to) in world mm
    def put(g, only, off=(0, 0, 0), xf=None, arrow=None, skip=()):
        o = load(g, xf, only=only, skip=skip, offset=lambda n: off)
        if any(off) and arrow is not False:
            m = xf or Matrix.Identity(4); d = (m.to_3x3() @ Vector(off)); p = Vector(arrow) if arrow else centre(o[0]) - d; ar.append((p + d * .72, p + d * .22))
        return o
    B = ("P_Base", "P_Splice", "H_Dowel", "H_M3x12_0", "H_M3x12_1", "H_M3x12_2", "H_M3_nut", "I_"); deck = ("E_NEMA", "P_Motor", "H_M3x8_05", "H_M3x8_06", "H_M3x8_19", "H_M3x8_20")
    brg = ("B_608", "P_Axle"); el = ("E_ESP", "E_LM", "E_A4", "E_Cap", "E_DC")
    a = arm_xf(15)
    if i == 0:
        put("static", ("P_Base_Rear",)); put("static", ("P_Base_Front",), (0, -110, 0), arrow=(0, -60, 20)); put("static", ("H_Dowel",), (0, -48, 0), arrow=False); put("static", ("P_Splice_Bar", "H_M3_nut"), (0, 0, 130), arrow=(67, -46, 14)); ar.append(((-67, -46, 14 + 94), (-67, -46, 14 + 28)))
    if i == 1:
        put("static", ("P_Base", "P_Splice")); put("static", ("E_NEMA",), (0, 0, 75), arrow=(0, 60, 55)); put("static", ("P_Motor", "H_M3x8_05", "H_M3x8_06", "H_M3x8_19", "H_M3x8_20"), (0, 0, 130), arrow=False); put("drive", None, (0, 0, 165), arrow=False)
    if i == 2:
        put("static", ("P_Base", "P_Splice") + deck); put("drive", None)
        for o in brg: put("static", (o,), (0, 0, 62), arrow=False)
        for q in (35, 145, 185, 355, 235, 305): v = Vector((98 * math.cos(math.radians(q)), 98 * math.sin(math.radians(q)), 57)); ar.append((v + Vector((0, 0, 46)), v + Vector((0, 0, 16))))
        ar.append(((0, 0, 100), (0, 0, 72)))
    if i == 3:
        put("static", ("P_Base", "P_Splice") + deck + brg); put("drive", None); put("static", ("E_ESP",), (0, 0, 85)); put("static", ("E_LM",), (0, 0, 85)); put("static", ("E_A4",), (0, 0, 85)); put("static", ("E_Cap",), (0, 0, 85), arrow=False); put("static", ("E_DC",), (0, 60, 0), arrow=False)
    if i == 4:
        put("static", ("P_Base", "P_Splice") + deck + brg + el); put("drive", None); put("platter", ("P_Platter",), (0, 0, 130), arrow=(60, -60, 82)); put("platter", ("P_Pilot",), (0, 0, 70), arrow=False)
    if i == 5:
        put("static", None, skip=("E_Batt", "P_Battery", "F_Foot", "H_M3x8_29", "H_M3x8_31")); put("platter", None); put("static", ("E_Batt",), (0, 0, -85), arrow=(0, -86, 8)); put("static", ("P_Battery",), (0, 0, -150), arrow=False); put("static", ("H_M3x8_29", "H_M3x8_31"), (0, 0, -190), arrow=False); put("static", ("F_Foot",), (0, 0, -30), arrow=False)
    if i == 6:
        put("arm", ("P_Arm_L", "I_"), (0, 0, 0), a); put("arm", ("P_Arm_R",), (75, 0, 0), a, arrow=a @ Vector((14, -150, -8))); put("arm", ("H_M3", "H_M2"), (125, 0, 0), a, arrow=False); put("arm", ("P_Thumb", "H_UNC"), (34, 0, 0), a, arrow=False)
    if i == 7:
        put("static", None, skip=("H_M4x45",)); put("platter", None); u = Matrix.Translation((0, -70, 75)); put("arm", None, xf=u @ a); d = a @ Vector((0, 0, 0)); ar.append((d + Vector((0, -52, 56)), d + Vector((0, -20, 20)))); put("static", ("H_M4x45",), (75, 0, 0)); put("lock15", None, (85, 0, 0))
    if i == 8:
        put("arm", None, xf=a); put("vise", ("P_Vise_Shoe", "H_UNC", "I_M4"), (0, 0, 0), a); put("vise", ("P_Vise_Body", "F_Pad_Back", "F_Pad_Fixed", "H_Dowel"), (0, -55, 0), a, arrow=a @ Vector((25, -258, 112))); put("vise", ("H_M4x30",), (0, -115, 0), a, arrow=False); put("vise", ("P_Vise_Jaw", "F_Pad_Jaw"), (85, -55, 0), a, arrow=False); put("vise", ("P_Clamp",), (-85, -55, 0), a, arrow=False)
        s_, e_ = a @ Vector((90, -320, 90)), a @ Vector((52, -320, 90)); ar.append((s_, e_))
    cam(c, tg, lens); A2 = [(project(tuple(p)), project(tuple(q))) for p, q in ar]; shoot(f)
    im = Image.open(f).convert("RGBA"); bg = Image.new("RGB", im.size, (248, 247, 245)); bg.paste(im, (0, 0), im); d = ImageDraw.Draw(bg); k = Q
    for (x0, y0), (x1, y1) in A2:
        L = math.hypot(x1 - x0, y1 - y0) or 1; ux, uy = (x1 - x0) / L, (y1 - y0) / L; h = 24 * k
        d.line((x0, y0, x1 - ux * h, y1 - uy * h), fill=ACC, width=int(9 * k)); d.polygon([(x1, y1), (x1 - ux * h - uy * h * .55, y1 - uy * h + ux * h * .55), (x1 - ux * h + uy * h * .55, y1 - uy * h - ux * h * .55)], fill=ACC)
    bg.save(f)


def wrap(d, t, f, w):
    out, cur = [], ""
    for x in t.split():
        if d.textlength(cur + " " + x, font=f) > w and cur: out.append(cur); cur = x
        else: cur = (cur + " " + x).strip()
    return out + [cur]


def steps():
    want = [int(x[4:]) - 1 for x in A if x.startswith("step") and x[4:].isdigit()] or range(9)
    for i in want: step(i, W / f"step{i + 1}.png")
    k = Q * .62; cw, ch = int(1500 * k), int(1100 * k); H = int(ch + 210 * k); sh = Image.new("RGB", (3 * cw + int(80 * k), 3 * H + int(170 * k)), (248, 247, 245)); d = ImageDraw.Draw(sh)
    d.text((50 * k, 80 * k), "Desktop 3D scanner, Rev 3: build sequence", font=font(64 * k, True), fill=INK, anchor="lm")
    for i, (t, note, *_) in enumerate(STEPS):
        x, y = int(40 * k) + i % 3 * cw, int(150 * k) + i // 3 * H; sh.paste(Image.open(W / f"step{i + 1}.png").resize((cw, ch), Image.LANCZOS), (x, y)); d.text((x + 30 * k, y + 40 * k), str(i + 1), font=font(90 * k, True), fill=ACC, anchor="lm"); d.text((x + 110 * k, y + 40 * k), t, font=font(44 * k, True), fill=INK, anchor="lm")
        for j, l in enumerate(wrap(d, note, font(34 * k), cw - 80 * k)): d.text((x + 30 * k, y + ch + (20 + j * 44) * k), l, font=font(34 * k), fill=MUTE, anchor="lm")
    sh.save(DOCS / "assembly_steps.png")


if __name__ == "__main__":
    import trimesh, numpy as np
    bb = lambda g, xf=None, only=None: np.array([(lambda P: [P.min(0), P.max(0)])(trimesh.transform_points(trimesh.load(MESH / f).vertices, np.array(xf) if xf is not None else np.eye(4))) for n, f, _ in json.loads((MESH / "manifest.json").read_text())[g] if not only or n.startswith(only)])
    s_ = bb("static", only="P_Base"); al = np.concatenate([s_, bb("phone", arm_xf(15)), bb("vise", arm_xf(15)), bb("platter")])
    f_ = lambda a: [float(v) for v in (a[:, 0, 0].min(), a[:, 1, 0].max(), a[:, 0, 1].min(), a[:, 1, 1].max(), a[:, 0, 2].min(), a[:, 1, 2].max())]
    json.dump(dict(base=f_(s_), all=f_(al)), open(W / "bbox.json", "w")); print(f_(s_), f_(al))
    for n in ("hero", "modes", "ortho", "exploded", "plates", "steps"):
        if n in A: globals()[n](); print(n, flush=True)
    if any(x.startswith("step") and x[4:].isdigit() for x in A): steps()
