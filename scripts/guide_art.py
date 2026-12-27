#!/usr/bin/env python3
"""Line-art illustrations for docs/ASSEMBLY_GUIDE.pdf. Writes tmp/guide/*.png and tmp/guide/pts.json
(projected pixel positions of named 3D points, for callouts). Run with a Python that has vtk."""
import json, math, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from lineart import *

OUT = ROOT / "tmp" / "guide"; OUT.mkdir(parents=True, exist_ok=True)
PTS = {}
ISO = (0.8, -1.0, 0.62)
PRINT = ROOT / "tmp" / "print"


def P3(M, p):
    v = np.asarray(M, float) @ np.array([*p, 1.0]); return tuple(v[:3])


def save(name, sc, im, pts):
    im.save(OUT / f"{name}.png")
    PTS[name] = {k: [round(float(v), 1) for v in sc.cpx(p)] for k, p in pts.items()}
    PTS[name]["_size"] = list(im.size)


def step_scene(i):
    """Same staging as the Cycles build-sequence renders (render_rev3.step). Returns scene and callout points."""
    sc = Scene(1700, 1250); pts = {}
    deck = ("E_NEMA", "P_Motor", "H_M3x8_05", "H_M3x8_06", "H_M3x8_19", "H_M3x8_20")
    brg = ("B_608", "P_Axle"); el = ("E_ESP", "E_LM", "E_A4", "E_Cap", "E_DC")
    a = arm_xf(15)
    g = lambda grp, **k: sc.group(grp, **k)
    if i == 0:
        g("static", only=("P_Base_Rear",)); g("static", only=("P_Base_Front",), M=T(0, -110, 0)); g("static", only=("H_Dowel",), M=T(0, -48, 0))
        g("static", only=("P_Splice_Bar", "H_M3_nut"), M=T(0, 0, 130))
        pts = {"dowel": (40, -48 - 15, 30), "front": (60, -200, 30), "rear": (90, 60, 60), "splice": (67, -46, 134), "splice2": (-67, -46, 134)}
    if i == 1:
        g("static", only=("P_Base", "P_Splice")); g("static", only=("E_NEMA",), M=T(0, 0, 75)); g("static", only=("P_Motor", "H_M3x8_05", "H_M3x8_06", "H_M3x8_19", "H_M3x8_20"), M=T(0, 0, 130)); g("drive", M=T(0, 0, 165))
        pts = {"motor": (0, 60 - 20, 75 + 20), "deck": (20, 60, 132), "pinion": (0, 60, 172), "posts": (40, 40, 40)}
    if i == 2:
        g("static", only=("P_Base", "P_Splice") + deck); g("drive")
        for o in brg: g("static", only=(o,), M=T(0, 0, 62))
        for q in (35, 145, 185, 355, 235, 305):
            pts[f"roller{q}"] = (98 * math.cos(math.radians(q)), 98 * math.sin(math.radians(q)), 57 + 62 + 3)
        pts["pilot"] = (0, 0, 60 + 62)
    if i == 3:
        g("static", only=("P_Base", "P_Splice") + deck + brg); g("drive"); g("static", only=("E_ESP",), M=T(0, 0, 85)); g("static", only=("E_LM",), M=T(0, 0, 85)); g("static", only=("E_A4",), M=T(0, 0, 85)); g("static", only=("E_Cap",), M=T(0, 0, 85)); g("static", only=("E_DC",), M=T(0, 60, 0))
    if i == 4:
        g("static", only=("P_Base", "P_Splice") + deck + brg + el); g("drive"); g("platter", only=("P_Platter",), M=T(0, 0, 130)); g("platter", only=("P_Pilot",), M=T(0, 0, 70))
        pts = {"platter": (60, -60, 140), "pilot": (0, 0, 80)}
    if i == 5:
        g("static", skip=("E_Batt", "P_Battery", "F_Foot", "H_M3x8_29", "H_M3x8_31")); g("platter"); g("static", only=("E_Batt",), M=T(0, 0, -85)); g("static", only=("P_Battery",), M=T(0, 0, -150)); g("static", only=("H_M3x8_29", "H_M3x8_31"), M=T(0, 0, -190)); g("static", only=("F_Foot",), M=T(0, 0, -30))
    if i == 6:
        g("arm", only=("P_Arm_L", "I_"), M=a); g("arm", only=("P_Arm_R",), M=a @ T(75, 0, 0)); g("arm", only=("H_M3", "H_M2"), M=a @ T(125, 0, 0)); g("arm", only=("P_Thumb", "H_UNC"), M=a @ T(34, 0, 0))
        pts = {"left": P3(a, (-14, -120, 30)), "right": P3(a @ T(75, 0, 0), (14, -120, 30)), "wheel": P3(a @ T(34, 0, 0), (0, -224, 118)), "screws": P3(a @ T(125, 0, 0), (20, -150, 0))}
    if i == 7:
        g("static", skip=("H_M4x45",)); g("platter"); u = T(0, -70, 75); g("arm", M=u @ a); g("static", only=("H_M4x45",), M=T(75, 0, 0)); g("lock15", M=T(85, 0, 0))
        pts = {"pivot": (0, PY - 70, PZ + 75), "pivot_bolt": (75 + 30, PY, PZ), "knob": (85 + 30, -215, 60), "arm": P3(u @ a, (0, -150, 20))}
    if i == 8:
        g("arm", M=a); g("vise", only=("P_Vise_Shoe", "H_UNC", "I_M4"), M=a); g("vise", only=("P_Vise_Body", "F_Pad_Back", "F_Pad_Fixed", "H_Dowel"), M=a @ T(0, -55, 0)); g("vise", only=("H_M4x30",), M=a @ T(0, -115, 0)); g("vise", only=("P_Vise_Jaw", "F_Pad_Jaw"), M=a @ T(85, -55, 0)); g("vise", only=("P_Clamp",), M=a @ T(-85, -55, 0))
        pts = {"shoe": P3(a, (0, -224, 125)), "body": P3(a @ T(0, -55, 0), (0, -260, 110)), "jaw": P3(a @ T(85, -55, 0), (60, -270, 110)), "clamp": P3(a @ T(-85, -55, 0), (-70, -256, 97))}
    cams = [((900, -1250, 900), (0, -110, 60), 560), ((900, -1100, 950), (0, -55, 90), 470), ((800, -1000, 1050), (0, -70, 50), 470),
            ((700, -1000, 1150), (0, -65, 45), 470), ((900, -1200, 900), (0, 0, 120), 520), ((800, -1100, -900), (0, -80, 10), 540),
            ((1000, -1150, 650), (20, -300, 125), 330), ((950, -1300, 700), (0, -210, 120), 560), ((900, -1150, 620), (10, -350, 225), 330)]
    c, tg, hgt = cams[i]
    sc.camera(tg, tuple(np.array(c) - np.array(tg)), hgt)
    return sc, pts


def assembled(mode="phone", el=15, stop=False, w=1800, h=1300):
    sc = Scene(w, h)
    for grp in ("static", "platter", "drive", f"lock{el}"): sc.group(grp)
    a = arm_xf(el); sc.group("arm", a)
    if mode == "phone": sc.group("vise", a); sc.group("phone", a)
    elif mode == "camera":
        sc.group("camera", a)
        if stop: sc.group("stop", a)
    return sc, a


def main():
    for i in range(9):
        sc, pts = step_scene(i); save(f"step{i + 1}", sc, sc.shot(), pts)
    sc, a = assembled("phone", 15); sc.camera((0, -80, 120), ISO, 560); save("iso_phone", sc, sc.shot(), {"pivot": (0, PY, PZ)})
    sc, a = assembled("camera", 55, stop=True); sc.camera((0, -80, 120), (-0.8, -1.0, 0.62), 560); save("iso_camera", sc, sc.shot(), {})
    # electronics from above, platter removed
    sc = Scene(1500, 1300)
    deck = ("E_NEMA", "P_Motor", "H_M3x8_05", "H_M3x8_06", "H_M3x8_19", "H_M3x8_20"); brg = ("B_608", "P_Axle")
    sc.group("static", only=("P_Base", "P_Splice") + deck + brg); sc.group("drive")
    for n in ("E_ESP", "E_LM", "E_A4", "E_Cap"): sc.group("static", only=(n,))
    sc.group("static", only=("E_DC",))
    sc.camera((0, -20, 40), (0.55, -0.75, 1.0), 330); save("electronics", sc, sc.shot(), {})
    # battery bay from below, closed
    sc = Scene(1500, 1200); sc.group("static"); sc.group("platter"); sc.group("drive")
    sc.camera((0, -80, 10), (0.7, -0.9, -0.8), 520); save("underside", sc, sc.shot(), {})
    # phone vise close-up and camera deck close-up
    sc, a = assembled("phone", 15, w=1500, h=1500); sc.camera(P3(a, (0, -262, 150)), (0.9, -1.0, 0.35), 190)
    save("vise_close", sc, sc.shot(), {"knob": P3(a, (-75, -256, 97)), "jaw": P3(a, (62, -270, 120)), "ledge": P3(a, (-5, -290, 66)), "thumb": P3(a, (0, -224, 100)), "lip": P3(a, (-39, -287, 120))})
    sc, a = assembled("camera", 35, stop=True, w=1500, h=1500); sc.camera(P3(a, (0, -225, 125)), (-0.9, -1.0, 0.45), 200)
    save("camera_close", sc, sc.shot(), {"wheel": P3(a, (0, -224, 100)), "stop": P3(a, (0, -190, 124)), "deck": P3(a, (20, -236, 119))})
    # angle lock close-up
    sc, a = assembled("phone", 35, w=1400, h=1200); sc.camera((0, -190, 70), (1.0, -0.55, 0.25), 170)
    save("lock_close", sc, sc.shot(), {"knob": (28, -215, 62), "pivot": (28, PY, PZ)})
    # printed parts in print orientation
    names = ["P_Base_Front", "P_Base_Rear", "P_Splice_Bar", "P_Motor_Deck", "P_Platter_240mm", "P_Arm_L", "P_Arm_R", "P_Battery_Hatch", "P_Vise_Body", "P_Vise_Jaw", "P_Vise_Shoe", "P_Clamp_Screw", "P_Lock_Knob", "P_Thumbwheel", "P_Camera_Stop", "P_Pinion_20T", "P_Pilot_Pin", "P_Axle_Pin"]
    views = {"P_Base_Front": (0.7, -1, 0.75), "P_Base_Rear": (-0.6, -1, 0.9), "P_Platter_240mm": (0.3, -0.6, 1.0), "P_Arm_L": (0.4, -0.5, 1.0), "P_Arm_R": (-0.4, -0.5, 1.0)}
    for n in names:
        sc = Scene(900, 900); sc.add(str(PRINT / f"{n}.stl"), name=n); sc.camera((0, 0, 0), views.get(n, (0.8, -1, 0.7)), 330)
        save("part_" + n, sc, sc.shot(), {})
    (OUT / "pts.json").write_text(json.dumps(PTS, indent=1))
    print("ok", len(PTS))


if __name__ == "__main__":
    main()
