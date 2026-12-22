#!/usr/bin/env python3
"""Photo-based wiring schematic for the desktop 3D scanner turntable (Rev 2: zero overlapping wires).

Composites real board photos and routes colour-coded pad-to-pad wires with visibly spaced parallel runs.
Pin map matches firmware/turntable_ble_shutter/turntable_ble_shutter.ino:
  GPIO26 -> STEP, GPIO27 -> DIR, GPIO25 -> ENABLE, GPIO33 -> MS1/MS2/MS3.

An automated geometric check asserts 0 overlapping/collinear wire segments and reports point crossings.
"""
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
BP = ROOT / "scripts" / "board_photos"
OUT = ROOT / "docs" / "electronics_wiring_photo.png"
FB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FR = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
def font(sz, bold=True): return ImageFont.truetype(FB if bold else FR, sz)

W, H = 3550, 2250
canvas = Image.new("RGB", (W, H), (246, 247, 250))
pads, boxes = {}, {}

def cutout(img, thresh=232):
    img = img.convert("RGB")
    mask = img.convert("L").point(lambda v: 0 if v >= thresh else 255)
    mask = mask.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1.2))
    out = img.convert("RGBA"); out.putalpha(mask); return out

def place(name, img, xy, scale, pts, rot=0, transparent=True):
    img = cutout(img) if transparent else img.convert("RGBA")
    Wp, Hp = img.size
    img = img.resize((int(Wp * scale), int(Hp * scale)), Image.LANCZOS)
    s = img.width / Wp
    w, h = img.size
    img = img.rotate(rot, expand=True)
    canvas.paste(img, xy, img)
    boxes[name] = (xy[0], xy[1], xy[0] + img.width, xy[1] + img.height)
    for k, (x, y) in pts.items():
        x *= s; y *= s
        if rot == 0: X, Y = x, y
        elif rot == 90: X, Y = y, w - x
        elif rot == 270: X, Y = h - y, x
        elif rot == 180: X, Y = w - x, h - y
        pads[f"{name}.{k}"] = (xy[0] + X, xy[1] + Y)

esp_pts = {
    "3V3": (1278, 46), "GND_T": (1210, 46),
    "VIN": (1350, 718), "GND_B": (1278, 718),
    "D27": (995, 728), "D26": (928, 727), "D25": (857, 726), "D33": (785, 726),
}
a_pts = {
    "DIR": (33.5, 17.0), "STP": (30.1, 97.4), "SLP": (32.8, 183.7), "RST": (32.4, 262.4),
    "MS3": (33.6, 350.0), "MS2": (31.3, 433.2), "MS1": (33.1, 514.1), "EN": (35.6, 596.2),
    "GND_L": (771.9, 27.9), "VDD": (759.9, 111.1), "1B": (758.6, 190.3), "1A": (758.8, 272.8),
    "2A": (754.8, 354.9), "2B": (754.0, 434.2), "GND_M": (756.5, 515.7), "VMOT": (753.7, 596.8),
}
lm_pts = {
    "IN-": (495.5 - 440, 242.1 - 110), "IN+": (492.9 - 440, 638.3 - 110),
    "OUT+": (1369.7 - 440, 220.1 - 110), "OUT-": (1369.9 - 440, 641.3 - 110),
}
dc_pts = {"CENTER": (485 - 300, 525 - 150), "SLEEVE": (352 - 300, 505 - 150)}
nm_pts = {"L1": (368, 690), "L2": (414, 699), "L3": (424, 690), "L4": (429, 700)}
cap_pts = {"PLUS": (62, 625 - 150), "MINUS": (108, 640 - 150)}

# Clean left-to-right board layout:
#   Left       : LM2596 Buck (top-left), 12 V DC Jack (bottom-left)
#   Center-left: ESP32 DevKit V1 (rot=180: VIN, GND_B, D27, D26, D25, D33 along top; 3V3 bottom-right)
#   Center-rt  : A4988 Stepper Driver (logic left, power & motor right)
#   Bottom-rt  : 1000 uF / 25 V Capacitor (rot=90)
#   Far-right  : NEMA 17 Stepper Motor
place("DC", Image.open(BP / "dcjack_adafruit_373.jpg").crop((300, 150, 660, 620)), (95, 1150), 0.62, dc_pts)
place("LM", Image.open(BP / "lm2596_commons.jpg").crop((440, 110, 1480, 700)), (160, 320), 0.56, lm_pts, rot=0)
place("ESP", Image.open(BP / "esp32_level.png"), (420, 940), 0.66, esp_pts, rot=180, transparent=False)
place("A", Image.open(ROOT / "tmp" / "a4988_side.png"), (1740, 820), 0.96, a_pts, transparent=False)
place("CAP", Image.open(BP / "capacitor_commons.jpg").convert("RGB").crop((0, 150, 150, 660)), (1920, 1460), 0.86, cap_pts, rot=0)
place("NM", Image.open(BP / "nema17_commons.jpg").crop((0, 0, 1500, 1280)), (2780, 760), 0.48, nm_pts, transparent=False)

d = ImageDraw.Draw(canvas)
COL = {
    "step": (25, 105, 225),
    "dir": (240, 130, 15),
    "en": (145, 50, 195),
    "ms": (0, 155, 165),
    "v12": (215, 30, 40),
    "gnd": (28, 28, 32),
    "v5": (225, 35, 145),
    "v33": (210, 155, 0),
    "coil1b": (55, 185, 95),
    "coil1a": (20, 145, 65),
    "coil2a": (135, 80, 35),
    "coil2b": (180, 115, 55),
    "bridge": (105, 115, 125),
}

WIRES = []

def wire(name, points, color, width=9):
    pts = [tuple(map(float, points[0]))]
    for p in points[1:]:
        p = tuple(map(float, p))
        if abs(p[0] - pts[-1][0]) > 0.01 or abs(p[1] - pts[-1][1]) > 0.01:
            pts.append(p)
    WIRES.append((name, pts))
    d.line(pts, fill=(255, 255, 255), width=width + 6, joint="curve")
    d.line(pts, fill=color, width=width, joint="curve")

def dot(p, color, r=9):
    d.ellipse((p[0]-r-2, p[1]-r-2, p[0]+r+2, p[1]+r+2), fill=(255, 255, 255))
    d.ellipse((p[0]-r, p[1]-r, p[0]+r, p[1]+r), fill=color, outline=(255, 255, 255), width=2)

def tag(xy, text, color, size=22, anchor="mm", fg=(255, 255, 255)):
    f = font(size)
    bb = d.textbbox(xy, text, font=f, anchor=anchor)
    d.rounded_rectangle((bb[0]-9, bb[1]-5, bb[2]+9, bb[3]+5), radius=7, fill=color)
    d.text(xy, text, font=f, fill=fg, anchor=anchor)

def title(xy, text, size=25, anchor="mm"):
    d.text(xy, text, font=font(size), fill=(20, 30, 50), anchor=anchor)

def P(k): return pads[k]

# ---------------- 1. 12 V & MOTOR GND POWER BUS ----------------
j_dc_gnd = (60.0, P("DC.SLEEVE")[1])
j_cap_gnd = (P("CAP.MINUS")[0], 1995.0)
wire("DC_GND_LM", [P("DC.SLEEVE"), j_dc_gnd, (60, P("LM.IN-")[1]), P("LM.IN-")], COL["gnd"], 10)
wire("GND_MOTOR_BUS", [
    j_dc_gnd, (60, 1995), j_cap_gnd, (2675, 1995), (2675, P("A.GND_M")[1]), P("A.GND_M")
], COL["gnd"], 10)
wire("CAP_MINUS_TAP", [j_cap_gnd, P("CAP.MINUS")], COL["gnd"], 10)

j_cap_12v = (P("CAP.PLUS")[0], 1925.0)
wire("DC_12V_LM", [P("DC.CENTER"), (P("DC.CENTER")[0], 780), (115, 780), (115, P("LM.IN+")[1]), P("LM.IN+")], COL["v12"], 10)
wire("V12_MOTOR_BUS", [
    P("DC.CENTER"), (P("DC.CENTER")[0], 1925), j_cap_12v, (2615, 1925), (2615, P("A.VMOT")[1]), P("A.VMOT")
], COL["v12"], 10)
wire("CAP_PLUS_TAP", [j_cap_12v, P("CAP.PLUS")], COL["v12"], 10)

# ---------------- 2. LM2596 5 V & LOGIC GND ----------------
wire("V5_ESP", [
    P("LM.OUT+"), (P("LM.OUT+")[0], 265), (460, 265), (460, 820), (P("ESP.VIN")[0], 820), P("ESP.VIN")
], COL["v5"], 10)

j_gnd_split = (760.0, P("LM.OUT-")[1])
wire("GND_LM_ESP", [
    P("LM.OUT-"), j_gnd_split, (760, 820), (P("ESP.GND_B")[0], 820), P("ESP.GND_B")
], COL["gnd"], 10)
wire("GND_A_LOGIC", [
    j_gnd_split, (2605, P("LM.OUT-")[1]), (2605, P("A.GND_L")[1]), P("A.GND_L")
], COL["gnd"], 10)

# ---------------- 3. ESP32 -> A4988 SIGNALS & 3.3 V LOGIC ----------------
# Spaced parallel horizontal channels: y=690, 745, 800, 855 and clean right-side vertical channels
wire("SIG_DIR", [
    P("ESP.D27"), (P("ESP.D27")[0], 695), (1535, 695), (1535, P("A.DIR")[1]), P("A.DIR")
], COL["dir"], 9)

wire("SIG_STEP", [
    P("ESP.D26"), (P("ESP.D26")[0], 750), (1500, 750), (1500, P("A.STP")[1]), P("A.STP")
], COL["step"], 9)

bus_ms_x = P("A.MS1")[0] - 34.0
j_ms1 = (bus_ms_x, P("A.MS1")[1])
j_ms2 = (bus_ms_x, P("A.MS2")[1])
j_ms3 = (bus_ms_x, P("A.MS3")[1])
wire("SIG_MS", [
    P("ESP.D33"), (P("ESP.D33")[0], 810), (1465, 810), (1465, j_ms1[1]), j_ms1, P("A.MS1")
], COL["ms"], 9)
wire("JMP_MS12", [j_ms1, j_ms2, P("A.MS2")], COL["ms"], 8)
wire("JMP_MS23", [j_ms2, j_ms3, P("A.MS3")], COL["ms"], 8)

wire("JMP_SLPRST", [
    P("A.SLP"), (P("A.SLP")[0] - 30, P("A.SLP")[1]), (P("A.RST")[0] - 30, P("A.RST")[1]), P("A.RST")
], COL["bridge"], 8)

# D25 -> EN (cleanly routed out the top of ESP32, right into its own vertical lane x=1605 -> A.EN)
wire("SIG_EN", [
    P("ESP.D25"), (P("ESP.D25")[0], 865), (1605, 865), (1605, P("A.EN")[1]), P("A.EN")
], COL["en"], 9)

# ESP.3V3 -> A.VDD (routed around the right of ESP32 at x=1415, up to y=550, over A4988 to x=2665 -> A.VDD)
wire("V33_VDD", [
    P("ESP.3V3"), (P("ESP.3V3")[0], 1625), (1415, 1625), (1415, 550), (2665, 550), (2665, P("A.VDD")[1]), P("A.VDD")
], COL["v33"], 9)

# ---------------- 4. A4988 -> NEMA 17 STEPPER COILS ----------------
wire("COIL_1B", [P("A.1B"), (P("NM.L1")[0], P("A.1B")[1]), P("NM.L1")], COL["coil1b"], 8)
wire("COIL_1A", [P("A.1A"), (2725, P("A.1A")[1]), (2725, 1150), (2945, 1150), P("NM.L2")], COL["coil1a"], 8)
wire("COIL_2A", [P("A.2A"), (2700, P("A.2A")[1]), (2700, 1190), (2980, 1190), P("NM.L3")], COL["coil2a"], 8)
wire("COIL_2B", [P("A.2B"), (3015, P("A.2B")[1]), P("NM.L4")], COL["coil2b"], 8)

# ---------------- PROGRAMMATIC OVERLAP & SPACING CHECK ----------------
def _orient(a, b, c):
    v = (b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0])
    return 0 if abs(v) < 1e-6 else (1 if v > 0 else -1)

def _on(a, b, p):
    return min(a[0], b[0])-1e-6 <= p[0] <= max(a[0], b[0])+1e-6 and min(a[1], b[1])-1e-6 <= p[1] <= max(a[1], b[1])+1e-6

def check_wires(wires, min_parallel_gap=18.0, tol=2.0):
    overlaps = []
    point_crossings = []
    for i in range(len(wires)):
        for j in range(i + 1, len(wires)):
            n1, w1 = wires[i]; n2, w2 = wires[j]
            for a in range(len(w1) - 1):
                for b in range(len(w2) - 1):
                    p1, p2, p3, p4 = w1[a], w1[a+1], w2[b], w2[b+1]
                    # Check if both segments are horizontal or both vertical (parallel runs)
                    h1 = abs(p1[1] - p2[1]) < 1e-3
                    h2 = abs(p3[1] - p4[1]) < 1e-3
                    v1 = abs(p1[0] - p2[0]) < 1e-3
                    v2 = abs(p3[0] - p4[0]) < 1e-3
                    if h1 and h2:
                        dy = abs(p1[1] - p3[1])
                        ov = min(max(p1[0], p2[0]), max(p3[0], p4[0])) - max(min(p1[0], p2[0]), min(p3[0], p4[0]))
                        if ov > 2.0 and dy < min_parallel_gap:
                            overlaps.append((n1, n2, f"horiz gap={dy:.1f}px overlap={ov:.1f}px"))
                    elif v1 and v2:
                        dx = abs(p1[0] - p3[0])
                        ov = min(max(p1[1], p2[1]), max(p3[1], p4[1])) - max(min(p1[1], p2[1]), min(p3[1], p4[1]))
                        if ov > 2.0 and dx < min_parallel_gap:
                            overlaps.append((n1, n2, f"vert gap={dx:.1f}px overlap={ov:.1f}px"))
                    else:
                        # Check perpendicular/general point crossing
                        o1, o2, o3, o4 = _orient(p1, p2, p3), _orient(p1, p2, p4), _orient(p3, p4, p1), _orient(p3, p4, p2)
                        if o1 != o2 and o3 != o4 and o1 != 0 and o2 != 0 and o3 != 0 and o4 != 0:
                            shared = any(abs(e1[0]-e2[0]) <= tol and abs(e1[1]-e2[1]) <= tol
                                         for e1 in (p1, p2) for e2 in (p3, p4))
                            if not shared:
                                point_crossings.append((n1, n2))
    return overlaps, point_crossings

overlaps, point_crossings = check_wires(WIRES)
print(f"Wire count: {len(WIRES)} | Overlapping/too-close parallel runs: {len(overlaps)} | Point crossings: {len(point_crossings)}")
for o in overlaps:
    print("  OVERLAP:", o)
assert len(overlaps) == 0, f"Found {len(overlaps)} overlapping wire runs!"

# ---------------- PAD DOTS, CALLOUTS & TITLES ----------------
for k, col in [
    ("DC.CENTER", COL["v12"]), ("DC.SLEEVE", COL["gnd"]),
    ("LM.IN+", COL["v12"]), ("LM.IN-", COL["gnd"]), ("LM.OUT+", COL["v5"]), ("LM.OUT-", COL["gnd"]),
    ("CAP.PLUS", COL["v12"]), ("CAP.MINUS", COL["gnd"]),
    ("ESP.VIN", COL["v5"]), ("ESP.GND_B", COL["gnd"]), ("ESP.3V3", COL["v33"]),
    ("ESP.D27", COL["dir"]), ("ESP.D26", COL["step"]), ("ESP.D25", COL["en"]), ("ESP.D33", COL["ms"]),
    ("A.DIR", COL["dir"]), ("A.STP", COL["step"]), ("A.SLP", COL["bridge"]), ("A.RST", COL["bridge"]),
    ("A.MS3", COL["ms"]), ("A.MS2", COL["ms"]), ("A.MS1", COL["ms"]), ("A.EN", COL["en"]),
    ("A.GND_L", COL["gnd"]), ("A.VDD", COL["v33"]),
    ("A.1B", COL["coil1b"]), ("A.1A", COL["coil1a"]), ("A.2A", COL["coil2a"]), ("A.2B", COL["coil2b"]),
    ("A.GND_M", COL["gnd"]), ("A.VMOT", COL["v12"]),
    ("NM.L1", COL["coil1b"]), ("NM.L2", COL["coil1a"]), ("NM.L3", COL["coil2a"]), ("NM.L4", COL["coil2b"]),
]:
    dot(P(k), col, 9)

for j, col in [
    (j_dc_gnd, COL["gnd"]), (j_cap_gnd, COL["gnd"]),
    (j_cap_12v, COL["v12"]), (j_gnd_split, COL["gnd"]),
    (j_ms1, COL["ms"]), (j_ms2, COL["ms"]),
]:
    dot(j, col, 8)

tag((580, 740), "5.0 V  (LM OUT+ -> ESP VIN)", COL["v5"])
tag((2050, 550), "3.3 V LOGIC  (ESP 3V3 -> A4988 VDD)", COL["v33"], fg=(20, 20, 20))
tag((2050, 617), "COMMON LOGIC GND  (LM OUT- -> ESP GND & A4988 GND)", COL["gnd"])
tag((1220, 695), "D27 -> DIR", COL["dir"])
tag((1220, 750), "D26 -> STEP", COL["step"])
tag((1220, 810), "D33 -> MS1/2/3 (1/16)", COL["ms"])
tag((1220, 865), "D25 -> ENABLE", COL["en"])
tag((1675, 1020), "SLP-RST", COL["bridge"], size=19)
tag((1000, 1925), "+12 V POWER  (DC (+) -> LM IN+ -> 1000 uF (+) -> A4988 VMOT)", COL["v12"])
tag((1000, 1995), "MOTOR GND  (DC (-) -> LM IN- -> 1000 uF (-) -> A4988 GND)", COL["gnd"])
tag((3100, 1445), "COIL 1 (1B/1A) & COIL 2 (2A/2B)", COL["coil1a"])

d.text((W/2, 55), "Desktop 3D Scanner Turntable (Rev 2) — Photo-Based Wiring Schematic (Non-Overlapping)", font=font(46), fill=(20, 30, 50), anchor="mm")
d.text((W/2, 115), "Matches firmware/turntable_ble_shutter/turntable_ble_shutter.ino  |  GPIO26=STEP, GPIO27=DIR, GPIO25=EN, GPIO33=MS1-3  |  BLE shutter needs no wiring", font=font(27, False), fill=(60, 70, 90), anchor="mm")

bx = boxes
title(((bx["LM"][0]+bx["LM"][2])/2, bx["LM"][1]-75), "LM2596 Buck (set OUT = 5.0 V first)")
title(((bx["DC"][0]+bx["DC"][2])/2, bx["DC"][1]-25), "12 V DC Jack")
title(((bx["ESP"][0]+bx["ESP"][2])/2, bx["ESP"][3]+125), "ESP32 DevKit V1 (USB to PC)")
title(((bx["A"][0]+bx["A"][2])/2, bx["A"][1]-30), "A4988 Driver (set Vref ~ 0.6 V)")
title(((bx["NM"][0]+bx["NM"][2])/2, bx["NM"][1]-30), "NEMA 17 Stepper")
title((bx["CAP"][2]+165, (bx["CAP"][1]+bx["CAP"][3])/2), "1000 uF / 25 V Cap")

d.rounded_rectangle((60, 2060, W - 60, 2205), radius=14, fill=(235, 239, 246), outline=(180, 190, 205), width=2)
d.text((100, 2092), "IMPORTANT SETUP NOTES:", font=font(25), fill=(180, 30, 40))
d.text((100, 2130), "1) Adjust LM2596 trimpot to 5.00 V with a multimeter BEFORE connecting ESP32 VIN.   2) Place 1000 uF capacitor close to A4988 VMOT/GND (white stripe = -).", font=font(23, False), fill=(30, 40, 55))
d.text((100, 2166), "3) Never disconnect the NEMA 17 while 12 V power is on.   4) Set A4988 Vref for ~0.8-1.0 A motor current (Vref ~ 0.64-0.80 V on R100 boards).", font=font(23, False), fill=(30, 40, 55))

canvas.save(OUT)
print(f"SUCCESS: Saved non-overlapping wiring diagram to {OUT} ({OUT.stat().st_size} bytes)")
