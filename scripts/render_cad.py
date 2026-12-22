#!/usr/bin/env python3
"""Studio-lit renders of the desktop photogrammetry scanner from tmp/render/*.stl (assembly positions).
  docs/assembly_iso.png      3/4 hero view, arm at 30 deg and 75 deg, bowling-ball capacity envelope
  CAD/Assembly_Exploded.png  exploded technical view with callouts
  docs/assembly_steps.png    build sequence + 3-plate Bambu P2S layout
"""
import io, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
import numpy as np
import trimesh
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.patches import Rectangle, FancyBboxPatch

ROOT = Path(__file__).resolve().parents[1]
RD = ROOT / "tmp" / "render"
DOCS, CAD = ROOT / "docs", ROOT / "CAD"
BG = "#0F141B"
FG = "#F3F6FA"

PLA_DARK = np.array([0.24, 0.28, 0.35])
PLA_MID = np.array([0.40, 0.45, 0.53])
PLA_LIGHT = np.array([0.80, 0.82, 0.86])
CYAN = np.array([0.10, 0.66, 0.88])
ORANGE = np.array([0.96, 0.56, 0.14])
STEEL = np.array([0.74, 0.77, 0.82])
BRASS = np.array([0.88, 0.68, 0.22])
BLACK = np.array([0.10, 0.10, 0.12])
PCB_BLUE = np.array([0.10, 0.25, 0.55])
PCB_RED = np.array([0.70, 0.12, 0.12])
PCB_GREEN = np.array([0.12, 0.45, 0.24])


def color_for(name):
    if name.startswith("B_"): return STEEL
    if "Insert" in name: return BRASS
    if name.startswith("H_"): return STEEL
    if name == "E_NEMA17_Motor": return BLACK
    if name == "E_ESP32_DevKit_V1": return PCB_BLUE
    if name == "E_A4988_Driver": return PCB_RED
    if name == "E_LM2596_Buck": return PCB_GREEN
    return {"P_Base": PLA_DARK, "P_Platter_240mm": PLA_LIGHT, "P_Camera_Tower": CYAN,
            "P_Camera_Swing_Arm": CYAN, "P_Phone_Clamp_Slider": ORANGE,
            "P_Electronics_Cover": ORANGE, "P_Motor_Deck": PLA_MID, "P_Pinion_20T": ORANGE,
            "P_Pilot_Pin": PLA_MID, "P_Pivot_Pin": PLA_MID}.get(name, PLA_MID)


def load(name):
    return trimesh.load(RD / f"{name}.stl")


def assembly_items(elev=30, skip=()):
    items = []
    for p in sorted(RD.glob("*.stl")):
        n = p.stem
        if n.startswith(("arm_elev", "slider_elev")) or n in skip:
            continue
        items.append([n, trimesh.load(p), np.zeros(3), 1.0])
    items.append(["P_Camera_Swing_Arm", load(f"arm_elev_{elev}"), np.zeros(3), 1.0])
    items.append(["P_Phone_Clamp_Slider", load(f"slider_elev_{elev}"), np.zeros(3), 1.0])
    return items


def sphere(center, r, subdiv=4):
    s = trimesh.creation.icosphere(subdivisions=subdiv, radius=r)
    s.apply_translation(center)
    return s


def cylinder(center, r, h, axis="z"):
    c = trimesh.creation.cylinder(radius=r, height=h, sections=96)
    c.apply_translation(center)
    return c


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


def render(ax, items, elev=28.0, azim=-55.0, bg=BG, zoom=1.08, fit=True):
    cam, right, up = cam_basis(elev, azim)
    l_key = np.array([0.45, -0.35, 0.82]); l_key /= np.linalg.norm(l_key)
    l_fill = np.array([-0.6, 0.5, 0.35]); l_fill /= np.linalg.norm(l_fill)
    P, D, C, E = [], [], [], []
    for name, mesh, off, alpha in items:
        V = mesh.vertices + np.asarray(off, float)
        N = mesh.face_normals
        vis = (N @ cam) > -0.08
        if not vis.any():
            continue
        tris = V[mesh.faces[vis]]; Nv = N[vis]
        P.append(np.stack([tris @ right, tris @ up], -1))
        D.append((tris @ cam).mean(1) - (0.0 if alpha >= 0.99 else 1e4))  # draw transparent last-ish
        base = color_for(name) if not name.startswith("X_") else np.array([0.55, 0.75, 0.95])
        dk = np.clip(Nv @ l_key, 0, 1); df = np.clip(Nv @ l_fill, 0, 1)
        hv = l_key + cam; hv /= np.linalg.norm(hv)
        sp = np.clip(Nv @ hv, 0, 1) ** 18
        lum = 0.24 + 0.62 * dk + 0.22 * df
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
    return ["X_Ball", sphere([0, 0, 81.0 + 109.0], 109.0, 4), np.zeros(3), 0.42]


def shadow(ax, items, elev, azim):
    pass


# ------------------------------------------------------------------ hero
def hero():
    fig = plt.figure(figsize=(16, 9), dpi=170, facecolor=BG)
    fig.suptitle("Desktop Photogrammetry 3D Scanner  —  Ø240 mm motorized turntable + detented multi-height phone arm",
                 color=FG, fontsize=16, fontweight="bold", y=0.965)
    ax1 = fig.add_axes([0.01, 0.06, 0.60, 0.84])
    items = assembly_items(30) + [bowling_ball()]
    render(ax1, items, elev=24, azim=-58, zoom=1.06)
    ax1.text(0.5, 0.02, "Camera arm at 30° detent  •  translucent envelope = bowling ball (Ø218 mm) on the platter",
             transform=ax1.transAxes, ha="center", color="#B9C4D0", fontsize=11)
    ax2 = fig.add_axes([0.62, 0.06, 0.37, 0.84])
    render(ax2, assembly_items(75), elev=18, azim=-50, zoom=1.06)
    ax2.text(0.5, 0.02, "Camera arm at 75° detent (top-down pass)", transform=ax2.transAxes,
             ha="center", color="#B9C4D0", fontsize=11)
    fig.savefig(DOCS / "assembly_iso.png", facecolor=BG)
    plt.close(fig)


# ------------------------------------------------------------------ exploded
def exploded():
    fig = plt.figure(figsize=(16, 10), dpi=170, facecolor=BG)
    ax = fig.add_axes([0.0, 0.0, 1.0, 0.93])
    fig.suptitle("Desktop Photogrammetry 3D Scanner  —  Exploded View", color=FG, fontsize=17, fontweight="bold", y=0.965)
    items = assembly_items(30)
    for it in items:
        n = it[0]
        o = np.zeros(3)
        if n == "P_Platter_240mm": o = [0, 0, 150]
        elif n == "P_Pilot_Pin": o = [0, 0, 215]
        elif n.startswith("B_608ZZ_Roller") or n.startswith("P_Roller_Axle_Pin"):
            ang = np.radians(float(n.rsplit("_", 1)[1]))
            o = [15 * np.cos(ang), 15 * np.sin(ang), 50]
        elif n == "B_608ZZ_Central_Pilot": o = [0, 0, 50]
        elif n in ("P_Pinion_20T", "H_M3x6_Pinion_Set_Screw"): o = [110, -30, 60]
        elif n == "P_Motor_Deck" or "Deck" in n or "Insert" in n: o = [150, 0, 30]
        elif "Motor" in n: o = [150, 0, -40]
        elif n == "P_Electronics_Cover": o = [0, 110, 0]
        elif n.startswith("E_"): o = [0, 65, 0]
        elif n == "P_Camera_Tower": o = [0, -95, 0]
        elif n in ("P_Camera_Swing_Arm", "P_Phone_Clamp_Slider"): o = [-40, -175, 40]
        elif n == "P_Pivot_Pin": o = [-40, -250, 40]
        it[2] = np.array(o, float)
    # ghost the base so the internal rollers / pilot / electronics are visible
    for it in items:
        if it[0] == "P_Base":
            it[3] = 0.38
    elev, azim = 24, -60
    render(ax, items, elev=elev, azim=azim, zoom=1.10)

    def pos_of(name, dz=0.0):
        for it in items:
            if it[0] == name:
                return it[1].bounds.mean(0) + it[2] + np.array([0, 0, dz])
        raise KeyError(name)

    callouts = [
        (pos_of("P_Pilot_Pin", 20), "Ø8 printed pilot pin", (0.50, 0.95)),
        (pos_of("P_Platter_240mm") + np.array([-80, -30, 6]), "Ø240 mm platter (fits a bowling ball, Ø218 mm)", (0.17, 0.90)),
        (np.array([-95, -60, 216.0]), "5:1 internal ring gear (100T, module 1.5)\nunder the platter", (0.86, 0.88)),
        (pos_of("B_608ZZ_Roller_150"), "6× 608ZZ perimeter rollers\non printed axle pins", (0.08, 0.62)),
        (pos_of("B_608ZZ_Central_Pilot"), "Central 608ZZ pilot bearing", (0.10, 0.47)),
        (pos_of("P_Pinion_20T"), "20T pinion on NEMA 17 shaft\n(M3 set screw)", (0.90, 0.66)),
        (pos_of("P_Motor_Deck"), "Motor deck: 4× M3×8\ninto heat-set inserts", (0.93, 0.52)),
        (pos_of("E_NEMA17_Motor"), "NEMA 17 stepper\n4× M3×8 to the deck", (0.92, 0.22)),
        (pos_of("E_ESP32_DevKit_V1"), "Electronics bay: ESP32 + A4988 + LM2596", (0.70, 0.12)),
        (pos_of("P_Electronics_Cover") + np.array([0, 12, 20]), "Snap-fit electronics cover", (0.44, 0.05)),
        (pos_of("P_Camera_Swing_Arm") + np.array([55, 0, -75]), "Detented swing arm: 10° / 30° / 55° / 75° + phone clamp", (0.14, 0.30)),
        (pos_of("P_Camera_Tower", -60), "Camera tower on slide-in dovetail rails", (0.18, 0.12)),
        (pos_of("P_Base") + np.array([80, -85, -5]), "Printed base housing", (0.56, 0.25)),
    ]
    for c, text, (tx, ty) in callouts:
        px, py = project(c, elev, azim)
        (x0, x1), (y0, y1) = ax.get_xlim(), ax.get_ylim()
        ax.annotate(text, xy=(px, py), xycoords="data", xytext=(x0 + tx * (x1 - x0), y0 + ty * (y1 - y0)), textcoords="data",
                    color=FG, fontsize=10.5, ha="center", va="center",
                    bbox=dict(boxstyle="round,pad=0.35", fc="#1B2330", ec="#4C8DFF", lw=1.0),
                    arrowprops=dict(arrowstyle="-", color="#4C8DFF", lw=1.1))
        ax.plot([px], [py], marker="o", ms=4, color="#4C8DFF")
    fig.savefig(CAD / "Assembly_Exploded.png", facecolor=BG)
    plt.close(fig)


# ------------------------------------------------------------------ steps + plates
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
    base = lambda n: [n, load(n), np.zeros(3), 1.0]

    def ghost(it, alpha):
        return [it[0], it[1], it[2], alpha]
    rollers = [base(p.stem) for p in RD.glob("B_608ZZ_Roller_*.stl")]
    pins = [base(p.stem) for p in RD.glob("P_Roller_Axle_Pin_*.stl")]
    deck = [base(p.stem) for p in RD.glob("P_Motor_Deck.stl")] + [base(p.stem) for p in RD.glob("H_*.stl") if "Motor" not in p.stem]
    motor = [base("E_NEMA17_Motor")] + [base(p.stem) for p in RD.glob("H_M3x8_SHCS_Motor_*.stl")]
    elec = [base(n) for n in ("E_ESP32_DevKit_V1", "E_A4988_Driver", "E_LM2596_Buck")]
    gb = ghost(base("P_Base"), 0.30)
    S = [
        ("1  Base + heat-set inserts", [base("P_Base")], "Press 4× M3×6×4.2 inserts into the motor-deck posts", 40, -58),
        ("2  NEMA 17 + motor deck", [gb] + motor + deck,
         "Hang motor under deck (4× M3×8); deck to posts (4× M3×8)", 40, -58),
        ("3  Pinion + 7× 608ZZ + axle pins", [gb] + motor + deck + [base("P_Pinion_20T"), base("B_608ZZ_Central_Pilot")] + rollers + pins,
         "Pinion set screw on shaft flat; rollers on printed axle pins", 40, -58),
        ("4  Drop on Ø240 platter", [base("P_Base")] + [base("P_Platter_240mm"), base("P_Pilot_Pin")],
         "Ring gear meshes with pinion; pilot pin centres the platter", 26, -58),
        ("5  Electronics + snap cover", [gb, ghost(base("P_Platter_240mm"), 0.25)] + elec + [base("P_Electronics_Cover")],
         "Wire per docs/electronics_wiring_photo.png; snap cover on", 40, 122),
        ("6  Tower + detented arm", assembly_items(30), "Slide tower onto dovetails; pivot pin + arm; phone clamp", 26, -58),
    ]
    fig = plt.figure(figsize=(18, 16.5), dpi=150, facecolor=BG)
    fig.suptitle("Desktop Photogrammetry 3D Scanner  —  Build Sequence & Bambu P2S Plate Layout",
                 color=FG, fontsize=17, fontweight="bold", y=0.978)
    for i, (title, items, cap, el, az) in enumerate(S):
        r, c = divmod(i, 3)
        y0 = 0.675 - r * 0.335
        fig.text(0.01 + c * 0.325 + 0.16, y0 + 0.272, title, ha="center", color=FG, fontsize=13, fontweight="bold")
        fig.text(0.01 + c * 0.325 + 0.16, y0 + 0.252, cap, ha="center", color="#B9C4D0", fontsize=9.5)
        ax = fig.add_axes([0.01 + c * 0.325, y0, 0.32, 0.245])
        render(ax, items, elev=el, azim=az, zoom=1.04)
    fig.text(0.5, 0.318, "Bambu P2S  256 × 256 mm  •  Bambu PLA Basic, 0.4 mm nozzle  •  supports OFF",
             ha="center", color=FG, fontsize=14, fontweight="bold")
    objs = plates_from_3mf()
    legend = ["A  Camera swing arm", "B  Camera tower", "C  Motor deck", "D  Phone clamp slider",
              "E  20T pinion", "F  Snap-fit electronics cover", "G  Pivot pin", "H  Pilot pin",
              "I  Roller axle pins ×6"]
    letters = {"P_Camera_Swing_Arm": "A", "P_Camera_Tower": "B", "P_Motor_Deck": "C", "P_Phone_Clamp_Slider": "D",
               "P_Pinion_20T": "E", "P_Electronics_Cover": "F", "P_Pivot_Pin": "G", "P_Pilot_Pin": "H"}
    for pl in range(3):
        x0 = 0.03 + pl * 0.245 if pl < 3 else 0
        ax = fig.add_axes([0.025 + pl * 0.225, 0.02, 0.215, 0.28])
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
            col = color_for(name if not name.startswith("P_Roller") else "P_x")
            ax.add_collection(PolyCollection(top[:, :, :2], facecolors=[col], edgecolors=[np.clip(col * 0.6, 0, 1)], lw=0.2))
            c = mm.bounds.mean(0)
            if pl < 2:
                lab = {"P_Base": "Base", "P_Platter_240mm": "Platter Ø240"}[name]
                ax.text(c[0], c[1], lab, ha="center", va="center", fontsize=11, color="#FFFFFF", fontweight="bold",
                        bbox=dict(boxstyle="round,pad=0.2", fc="#000000", alpha=0.45, ec="none"))
            else:
                lab = "I" if name.startswith("P_Roller_Axle_Pin") else letters[name]
                ax.text(c[0], c[1], lab, ha="center", va="center", fontsize=9, color="#FFFFFF", fontweight="bold",
                        bbox=dict(boxstyle="circle,pad=0.18", fc="#000000", alpha=0.55, ec="#FFFFFF", lw=0.6))
        ax.set_xlim(-6, 262); ax.set_ylim(-6, 262); ax.set_aspect("equal"); ax.axis("off")
        ax.set_title(f"Plate {pl+1}  ({cnt} part{'s' if cnt != 1 else ''})", color=FG, fontsize=12, pad=4)
    fig.text(0.715, 0.27, "Plate 3 parts", color=FG, fontsize=13, fontweight="bold", va="top")
    for k, line in enumerate(legend):
        fig.text(0.715, 0.235 - k * 0.024, line, color="#D5DDE6", fontsize=11, va="top")
    fig.savefig(DOCS / "assembly_steps.png", facecolor=BG)
    plt.close(fig)


if __name__ == "__main__":
    hero(); print("hero ok")
    exploded(); print("exploded ok")
    steps(); print("steps ok")
