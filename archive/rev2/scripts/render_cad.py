#!/usr/bin/env python3
"""Studio-lit Rev 2 renders of the desktop photogrammetry scanner from tmp/render_rev2/*.stl.
  docs/assembly_iso.png      3/4 hero view: arm at 15 deg (with bowling-ball envelope) & 75 deg
  CAD/Assembly_Exploded.png  exploded technical view with Rev 2 callouts
  docs/assembly_steps.png    6-step build sequence + 4-plate Bambu P2S layout
"""
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
import numpy as np
import trimesh
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.patches import Rectangle

ROOT = Path(__file__).resolve().parents[1]
RD = ROOT / "tmp" / "render_rev2"
DOCS, CAD = ROOT / "docs", ROOT / "CAD"
BG = "#0F141B"
FG = "#F3F6FA"

PLA_DARK = np.array([0.24, 0.28, 0.35])
PLA_MID = np.array([0.42, 0.47, 0.55])
PLA_LIGHT = np.array([0.82, 0.84, 0.88])
CYAN = np.array([0.12, 0.66, 0.88])
ORANGE = np.array([0.96, 0.56, 0.14])
STEEL = np.array([0.74, 0.77, 0.82])
BRASS = np.array([0.88, 0.68, 0.22])
BLACK = np.array([0.12, 0.12, 0.14])
PCB_BLUE = np.array([0.10, 0.28, 0.60])
PCB_RED = np.array([0.74, 0.14, 0.14])
PCB_GREEN = np.array([0.12, 0.48, 0.26])
PHONE_COL = np.array([0.18, 0.20, 0.24])
BAND_COL = np.array([0.85, 0.72, 0.35])


def color_for(name):
    if name.startswith("B_"): return STEEL
    if name.startswith("I_"): return BRASS
    if name.startswith("H_"): return STEEL
    if name.startswith("R_"): return BAND_COL
    if name == "X_Phone": return PHONE_COL
    if name == "E_NEMA17_Motor": return BLACK
    if name == "E_ESP32_DevKit_V1": return PCB_BLUE
    if name == "E_A4988_Driver": return PCB_RED
    if name == "E_LM2596_Buck": return PCB_GREEN
    if name.startswith("P_Wall"): return PLA_MID
    if name.startswith("P_Tower_Cheek"): return CYAN
    if name.startswith("P_Motor_Post"): return PLA_MID
    if name.startswith("P_Roller_Axle"): return PLA_MID
    return {
        "P_Base_Bottom_Plate": PLA_DARK,
        "P_Stabilizer_Rail": PLA_DARK,
        "P_Splice_Plate": ORANGE,
        "P_Platter_240mm": PLA_LIGHT,
        "P_Swing_Arm": CYAN,
        "P_Cradle_Backplate": CYAN,
        "P_Cradle_Sliding_Jaw": ORANGE,
        "P_Lock_Knob": ORANGE,
        "P_Electronics_Cover": ORANGE,
        "P_Motor_Bridge_Plate": PLA_MID,
        "P_Pinion_20T": ORANGE,
        "P_Pilot_Pin": PLA_MID,
    }.get(name, PLA_MID)


def assembly_items(elev=35, include_phone=True, skip_prefixes=()):
    items = []
    prefix = f"e{elev}__"
    for p in sorted(RD.glob(f"{prefix}*.stl")):
        parts = p.stem.split("__")
        name = parts[2] if len(parts) >= 3 else p.stem
        if not include_phone and name == "X_Phone":
            continue
        if any(name.startswith(sp) for sp in skip_prefixes):
            continue
        items.append([name, trimesh.load(p), np.zeros(3), 1.0])
    return items


def sphere(center, r, subdiv=4):
    s = trimesh.creation.icosphere(subdivisions=subdiv, radius=r)
    s.apply_translation(center)
    return s


def cam_basis(elev, azim):
    el, az = np.radians(elev), np.radians(azim)
    cam = np.array([np.cos(el) * np.cos(az), np.cos(el) * np.sin(az), np.sin(el)])
    upw = np.array([0.0, 0.0, 1.0]) if abs(elev) < 88 else np.array([0.0, 1.0, 0.0])
    right = np.cross(upw, cam); right /= np.linalg.norm(right)
    up = np.cross(cam, right); up /= np.linalg.norm(up)
    return cam, right, up


def project(pt, elev, azim):
    cam, right, up = cam_basis(elev, azim)
    p = np.asarray(pt, float)
    return float(p @ right), float(p @ up)


def render(ax, items, elev=24.0, azim=-55.0, bg=BG, zoom=1.08, fit=True):
    cam, right, up = cam_basis(elev, azim)
    l_key = np.array([0.45, -0.35, 0.82]); l_key /= np.linalg.norm(l_key)
    l_fill = np.array([-0.6, 0.5, 0.35]); l_fill /= np.linalg.norm(l_fill)
    P, D, C = [], [], []
    for name, mesh, off, alpha in items:
        V = mesh.vertices + np.asarray(off, float)
        N = mesh.face_normals
        vis = (N @ cam) > -0.08
        if not vis.any():
            continue
        tris = V[mesh.faces[vis]]; Nv = N[vis]
        P.append(np.stack([tris @ right, tris @ up], -1))
        D.append((tris @ cam).mean(1) - (0.0 if alpha >= 0.99 else 1e4))
        base = color_for(name) if name != "X_Ball" else np.array([0.55, 0.78, 0.96])
        dk = np.clip(Nv @ l_key, 0, 1); df = np.clip(Nv @ l_fill, 0, 1)
        hv = l_key + cam; hv /= np.linalg.norm(hv)
        sp = np.clip(Nv @ hv, 0, 1) ** 18
        lum = 0.25 + 0.60 * dk + 0.22 * df
        rgb = np.clip(base[None] * lum[:, None] + 0.22 * sp[:, None], 0, 1)
        C.append(np.concatenate([rgb, np.full((len(rgb), 1), alpha)], 1))
    polys = np.concatenate(P); depths = np.concatenate(D); cols = np.concatenate(C)
    o = np.argsort(depths, kind="stable")
    ax.add_collection(PolyCollection(polys[o], facecolors=cols[o], edgecolors="none", antialiased=False))
    if fit:
        xmin, xmax = polys[:, :, 0].min(), polys[:, :, 0].max()
        ymin, ymax = polys[:, :, 1].min(), polys[:, :, 1].max()
        cx, cy = (xmin + xmax) / 2, (ymin + ymax) / 2
        span = max(xmax - xmin, ymax - ymin) / 2 * zoom
        ax.set_xlim(cx - span, cx + span); ax.set_ylim(cy - span, cy + span)
    ax.set_aspect("equal"); ax.set_facecolor(bg); ax.axis("off")


def bowling_ball():
    return ["X_Ball", sphere([0, 0, 83.5 + 109.0], 109.0, 4), np.zeros(3), 0.36]


# ------------------------------------------------------------------ 1. HERO
def hero():
    fig = plt.figure(figsize=(16, 9), dpi=160, facecolor=BG)
    fig.suptitle("Desktop Photogrammetry 3D Scanner (Rev 2)  —  Right-Angle Boxy Base, Anti-Tip Rail & Clip-In Phone Cradle",
                 color=FG, fontsize=15.5, fontweight="bold", y=0.965)
    ax1 = fig.add_axes([0.01, 0.06, 0.58, 0.84])
    items1 = assembly_items(15, include_phone=True) + [bowling_ball()]
    render(ax1, items1, elev=22, azim=-56, zoom=1.06)
    ax1.text(0.5, 0.02, "Arm pinned at 15° (lowest/most-extended)  •  300 g phone CoM stays 285.5 mm behind front stabilizer edge",
             transform=ax1.transAxes, ha="center", color="#B9C4D0", fontsize=10.5)

    ax2 = fig.add_axes([0.60, 0.06, 0.39, 0.84])
    render(ax2, assembly_items(75, include_phone=True), elev=18, azim=-48, zoom=1.06)
    ax2.text(0.5, 0.02, "Arm pinned at 75° (top-down pass)  •  4 M4 index holes (15° / 35° / 55° / 75°)",
             transform=ax2.transAxes, ha="center", color="#B9C4D0", fontsize=10.5)
    fig.savefig(DOCS / "assembly_iso.png", facecolor=BG)
    plt.close(fig)


# ------------------------------------------------------------------ 2. EXPLODED
def exploded():
    fig = plt.figure(figsize=(16, 10), dpi=160, facecolor=BG)
    ax = fig.add_axes([0.0, 0.0, 1.0, 0.93])
    fig.suptitle("Desktop Photogrammetry 3D Scanner (Rev 2)  —  Exploded View", color=FG, fontsize=17, fontweight="bold", y=0.965)
    items = assembly_items(35, include_phone=False)
    for it in items:
        n = it[0]
        o = np.zeros(3)
        if n == "P_Platter_240mm": o = [0, 0, 155]
        elif n == "P_Pilot_Pin": o = [0, 0, 220]
        elif n.startswith("B_608ZZ_Roller") or n.startswith("P_Roller_Axle_Pin"):
            ang = np.radians(float(n.rsplit("_", 1)[1]))
            o = [18 * np.cos(ang), 18 * np.sin(ang), 60]
        elif n == "B_608ZZ_Central_Pilot": o = [0, 0, 60]
        elif n in ("P_Pinion_20T", "H_M3x6_Pinion_Set_Screw"): o = [0, 65, 95]
        elif n == "P_Motor_Bridge_Plate" or "Bridge" in n: o = [0, 65, 55]
        elif n.startswith("P_Motor_Post") or "Post" in n: o = [0, 65, 20]
        elif "Motor" in n: o = [0, 65, -25]
        elif n == "P_Wall_Side_R": o = [85, 0, 20]
        elif n == "P_Wall_Side_L": o = [-85, 0, 20]
        elif n == "P_Wall_Back": o = [0, 95, 20]
        elif n == "P_Electronics_Cover" or "Cover" in n: o = [0, 145, 20]
        elif n == "P_Stabilizer_Rail": o = [0, -75, 0]
        elif n == "P_Splice_Plate" or "Splice" in n: o = [0, -40, 35]
        elif n.startswith("P_Tower_Cheek") or "Cheek" in n: o = [0, -110, 40]
        elif n in ("P_Swing_Arm", "P_Cradle_Backplate", "P_Cradle_Sliding_Jaw", "R_Rubber_Band") or "Cradle" in n:
            o = [0, -185, 70]
        elif "Pivot" in n or "Index" in n or n == "P_Lock_Knob":
            o = [55, -150, 55]
        it[2] = np.array(o, float)

    elev, azim = 24, -56
    render(ax, items, elev=elev, azim=azim, zoom=1.08)

    def pos_of(name, dz=0.0):
        for it in items:
            if it[0] == name:
                return it[1].bounds.mean(0) + it[2] + np.array([0, 0, dz])
        raise KeyError(name)

    callouts = [
        (pos_of("P_Pilot_Pin", 15), "Ø8 printed pilot pin", (0.52, 0.94)),
        (pos_of("P_Platter_240mm") + np.array([-80, -30, 8]), "Ø240 mm platter + 100T internal ring gear", (0.20, 0.90)),
        (pos_of("B_608ZZ_Roller_145"), "6× 608ZZ rollers on axle pins\n+ central 608ZZ pilot", (0.85, 0.84)),
        (pos_of("P_Pinion_20T"), "20T pinion + Motor bridge\n& 2× upright posts", (0.88, 0.67)),
        (pos_of("P_Wall_Side_R"), "Modular flat side & back walls\n(M3×10 into base inserts)", (0.90, 0.48)),
        (pos_of("P_Electronics_Cover"), "Bolt-on electronics cover (2× M3×8)", (0.86, 0.30)),
        (pos_of("P_Base_Bottom_Plate") + np.array([60, -60, 0]), "252×252 mm flat base plate\n(10 mm thick, nominal inserts)", (0.68, 0.12)),
        (pos_of("P_Stabilizer_Rail"), "Front anti-tip stabilizer rail\n+ splice plate (extends to Y=-380 mm)", (0.36, 0.08)),
        (pos_of("P_Tower_Cheek_R"), "2× right-angle tower cheeks\n(4× M4 index holes: 15°/35°/55°/75°)", (0.14, 0.25)),
        (pos_of("P_Lock_Knob"), "M4×50 pivot bolt + removable\nM4×50 index lock pin w/ knob", (0.13, 0.43)),
        (pos_of("P_Cradle_Sliding_Jaw"), "Clip-in phone cradle:\nsliding jaw + #33 rubber band", (0.15, 0.67)),
    ]
    for c, text, (tx, ty) in callouts:
        px, py = project(c, elev, azim)
        (x0, x1), (y0, y1) = ax.get_xlim(), ax.get_ylim()
        ax.annotate(text, xy=(px, py), xycoords="data", xytext=(x0 + tx * (x1 - x0), y0 + ty * (y1 - y0)), textcoords="data",
                    color=FG, fontsize=10, ha="center", va="center",
                    bbox=dict(boxstyle="round,pad=0.35", fc="#1B2330", ec="#4C8DFF", lw=1.0),
                    arrowprops=dict(arrowstyle="-", color="#4C8DFF", lw=1.1))
        ax.plot([px], [py], marker="o", ms=4, color="#4C8DFF")
    fig.savefig(CAD / "Assembly_Exploded.png", facecolor=BG)
    plt.close(fig)


# ------------------------------------------------------------------ 3. STEPS + 4 PLATES
def plates_from_3mf():
    ns = {"m": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}
    root = ET.fromstring(zipfile.ZipFile(CAD / "DesktopScanner_P2S_PLA_0.4.3mf").read("3D/3dmodel.model"))
    out = []
    for o in root.findall(".//m:object", ns):
        v = np.array([[float(x.get(k)) for k in "xyz"] for x in o.findall(".//m:vertex", ns)])
        f = np.array([[int(x.get(k)) for k in ("v1", "v2", "v3")] for x in o.findall(".//m:triangle", ns)])
        out.append((o.get("name"), trimesh.Trimesh(v, f, process=False)))
    return out


def steps():
    all35 = {it[0]: it for it in assembly_items(35, include_phone=True)}
    pick = lambda keys: [all35[k] for k in keys if k in all35]
    match = lambda fn: [v for k, v in all35.items() if fn(k)]

    s1 = pick(["P_Base_Bottom_Plate", "P_Stabilizer_Rail", "P_Splice_Plate"]) + match(lambda k: k.startswith(("I_M3_Wall", "I_M3_Post", "I_M3_Splice", "I_M3_Cheek", "H_M3x12_Splice")))
    s2 = s1 + match(lambda k: k.startswith(("P_Motor_", "E_NEMA17", "H_M3x10_Post", "H_M3x10_Bridge", "H_M3x8_Motor", "I_M3_Bridge")))
    s3 = s2 + match(lambda k: k.startswith(("P_Pinion", "H_M3x6", "B_608ZZ", "P_Roller_Axle")))
    s4 = s3 + match(lambda k: k.startswith(("P_Wall_", "E_ESP32", "E_A4988", "E_LM2596", "P_Electronics_Cover", "H_M3x10_Wall", "H_M3x8_Cover")))
    s5 = s4 + pick(["P_Platter_240mm", "P_Pilot_Pin"])
    s6 = list(all35.values())

    S = [
        ("1  Base + stabilizer rail + splice", s1, "Press M3 heat-set inserts; join rail with splice plate (2× M3×12)", 34, -56),
        ("2  Motor posts, bridge & NEMA 17", s2, "Bolt 2× motor posts & bridge (8× M3×10); mount NEMA 17 (4× M3×8)", 34, -56),
        ("3  Pinion + 7× 608ZZ bearings", s3, "Lock 20T pinion on shaft flat; fit 6 perimeter rollers + central pilot", 34, -56),
        ("4  Flat walls, electronics & cover", s4, "Bolt 3 walls (9× M3×10), wire boards per schematic, bolt rear cover", 34, 130),
        ("5  Drop on Ø240 mm platter", s5, "Mesh 100T ring gear onto 20T pinion; drop in Ø8 pilot pin", 26, -56),
        ("6  Tower cheeks, arm & phone cradle", s6, "Bolt cheeks (4× M3×12), M4×50 pivot + lock knob, band-loaded jaw", 22, -56),
    ]

    fig = plt.figure(figsize=(18, 16.5), dpi=150, facecolor=BG)
    fig.suptitle("Desktop Photogrammetry 3D Scanner (Rev 2)  —  Build Sequence & 4-Plate Bambu P2S Layout",
                 color=FG, fontsize=17, fontweight="bold", y=0.978)
    for i, (title, items, cap, el, az) in enumerate(S):
        r, c = divmod(i, 3)
        y0 = 0.675 - r * 0.335
        fig.text(0.01 + c * 0.325 + 0.16, y0 + 0.272, title, ha="center", color=FG, fontsize=12.5, fontweight="bold")
        fig.text(0.01 + c * 0.325 + 0.16, y0 + 0.252, cap, ha="center", color="#B9C4D0", fontsize=9.2)
        ax = fig.add_axes([0.01 + c * 0.325, y0, 0.32, 0.245])
        render(ax, items, elev=el, azim=az, zoom=1.05)

    fig.text(0.5, 0.318, "Bambu P2S  256 × 256 mm  •  All PLA, 0.4 mm nozzle, supports OFF  •  4 plates, 25 watertight parts (~1,696 g est.)",
             ha="center", color=FG, fontsize=13.5, fontweight="bold")
    objs = plates_from_3mf()
    for pl in range(4):
        ax = fig.add_axes([0.025 + pl * 0.24, 0.02, 0.225, 0.275])
        ax.set_facecolor("#161D27")
        ax.add_patch(Rectangle((0, 0), 256, 256, fc="#1C2430", ec="#6B7A8F", lw=1.5))
        for gx in range(0, 257, 32):
            ax.plot([gx, gx], [0, 256], color="#2A3444", lw=0.6)
            ax.plot([0, 256], [gx, gx], color="#2A3444", lw=0.6)
        cnt = 0
        for name, m in objs:
            p = int(m.bounds[0][0] // 296)
            if p != pl:
                continue
            cnt += 1
            mm = m.copy(); mm.apply_translation([-p * 296, 0, 0])
            top = mm.triangles[mm.face_normals[:, 2] > 0.3]
            if len(top) == 0:
                top = mm.triangles
            col = color_for(name)
            ax.add_collection(PolyCollection(top[:, :, :2], facecolors=[col], edgecolors=[np.clip(col * 0.6, 0, 1)], lw=0.2))
        ax.set_xlim(-6, 262); ax.set_ylim(-6, 262); ax.set_aspect("equal"); ax.axis("off")
        ax.set_title(f"Plate {pl+1}  ({cnt} part{'s' if cnt != 1 else ''})", color=FG, fontsize=12, pad=4)

    fig.savefig(DOCS / "assembly_steps.png", facecolor=BG)
    plt.close(fig)


if __name__ == "__main__":
    hero(); print("hero ok")
    exploded(); print("exploded ok")
    steps(); print("steps ok")
