#!/usr/bin/env python3
"""Photo-based wiring schematic for the desktop 3D scanner turntable.
Composites real board photos and routes colour-coded pad-to-pad wires.
Pin map matches firmware/turntable_ble_shutter/turntable_ble_shutter.ino."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
BP = ROOT / "scripts" / "board_photos"
OUT = ROOT / "docs" / "electronics_wiring_photo.png"
FB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FR = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
def font(sz, bold=True): return ImageFont.truetype(FB if bold else FR, sz)

W, H = 2600, 2060
canvas = Image.new("RGB", (W, H), (246, 247, 250))
pads = {}

def cutout(img, thresh=232):
    img = img.convert("RGB")
    mask = img.convert("L").point(lambda v: 0 if v >= thresh else 255)
    mask = mask.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1.2))
    out = img.convert("RGBA"); out.putalpha(mask); return out

def place(name, img, xy, scale, pts, transparent=True):
    img = cutout(img) if transparent else img.convert("RGBA")
    nw, nh = int(img.width * scale), int(img.height * scale)
    img = img.resize((nw, nh), Image.LANCZOS)
    canvas.paste(img, xy, img)
    for k, (x, y) in pts.items():
        pads[f"{name}.{k}"] = (xy[0] + x * scale, xy[1] + y * scale)
    return (xy[0], xy[1], xy[0] + nw, xy[1] + nh)

esp = Image.open(BP / "esp32_level.png").convert("RGB").rotate(180)
esp_pts = {"VIN": (271, 207), "GND_T": (343, 209), "D27": (626, 198), "D26": (693, 199),
           "D25": (764, 200), "D33": (836, 200), "3V3": (451, 877), "GND_B": (523, 880)}
esp_box = place("ESP", esp, (90, 270), 0.80, esp_pts, transparent=False)

a = Image.open(ROOT / "tmp" / "a4988_side.png").convert("RGB").rotate(180)
a_pts = {"EN": (33.5, 17.0), "MS1": (30.1, 97.4), "MS2": (32.8, 183.7), "MS3": (32.4, 262.4),
         "RST": (33.6, 350.0), "SLP": (31.3, 433.2), "STP": (33.1, 514.1), "DIR": (35.6, 596.2),
         "VMOT": (771.9, 27.9), "GND_M": (759.9, 111.1), "2B": (758.6, 190.3), "2A": (758.8, 272.8),
         "1A": (754.8, 354.9), "1B": (754.0, 434.2), "VDD": (756.5, 515.7), "GND_L": (753.7, 596.8)}
a_box = place("A", a, (1560, 270), 0.95, a_pts, transparent=False)

lm = Image.open(BP / "lm2596_commons.jpg").convert("RGB").crop((440, 110, 1480, 700))
lm_pts = {"IN-": (495.5 - 440, 242.1 - 110), "IN+": (492.9 - 440, 638.3 - 110),
          "OUT+": (1369.7 - 440, 220.1 - 110), "OUT-": (1369.9 - 440, 641.3 - 110)}
lm_box = place("LM", lm, (90, 1180), 0.62, lm_pts, transparent=False)

dc = Image.open(BP / "dcjack_adafruit_373.jpg").convert("RGB").crop((300, 150, 660, 620))
dc_pts = {"CENTER": (485 - 300, 525 - 150), "SLEEVE": (352 - 300, 505 - 150)}
dc_box = place("DC", dc, (1000, 1180), 0.72, dc_pts, transparent=True)

nm = Image.open(BP / "nema17_commons.jpg").convert("RGB").crop((0, 0, 1500, 1280))
nm_pts = {"L1": (368, 690), "L2": (414, 699), "L3": (424, 690), "L4": (429, 700)}
nm_box = place("NM", nm, (1560, 1090), 0.56, nm_pts, transparent=False)

d = ImageDraw.Draw(canvas)
COL = {"step": (30, 110, 230), "dir": (245, 140, 20), "en": (150, 60, 200), "ms": (0, 160, 170),
       "v12": (215, 30, 40), "gnd": (25, 25, 25), "v5": (230, 40, 150), "v33": (225, 175, 0),
       "coilA": (20, 150, 60), "coilB": (120, 75, 30), "bridge": (110, 110, 110)}

def wire(points, color, width=9):
    d.line(points, fill=(255, 255, 255), width=width + 6, joint="curve")
    d.line(points, fill=color, width=width, joint="curve")

def dot(p, color, r=9):
    d.ellipse((p[0]-r-2, p[1]-r-2, p[0]+r+2, p[1]+r+2), fill=(255, 255, 255))
    d.ellipse((p[0]-r, p[1]-r, p[0]+r, p[1]+r), fill=color, outline=(255, 255, 255), width=2)

def P(k): return pads[k]

def tag(xy, text, color, size=24, anchor="mm", fg=(255, 255, 255)):
    f = font(size)
    bb = d.textbbox(xy, text, font=f, anchor=anchor)
    d.rounded_rectangle((bb[0]-8, bb[1]-5, bb[2]+8, bb[3]+5), radius=7, fill=color)
    d.text(xy, text, font=f, fill=fg, anchor=anchor)

# ---------------- titles ----------------
d.text((W/2, 48), "Desktop 3D Scanner Turntable - Electronics Wiring (photo-based, pad to pad)", font=font(50), fill=(20, 30, 50), anchor="mm")
d.text((W/2, 108), "Pin map matches firmware/turntable_ble_shutter/turntable_ble_shutter.ino   |   BLE shutter needs no wiring (phone pairs with \"Scanner Turntable\")", font=font(28, False), fill=(60, 70, 90), anchor="mm")
for box, title, anc in [(esp_box, "ESP32 DevKit V1 (Type-C)  -  USB to PC", "c"), (a_box, "A4988 stepper driver (1/16 microstep)", "c"),
                   (lm_box, "LM2596 buck: set OUT = 5.0 V first", "l"),
                   (dc_box, "12 V DC jack (rear lugs)", "c"), (nm_box, "NEMA 17 bipolar stepper", "c")]:
    if anc == "l":
        d.text((box[0] + 60, box[1]-26), title, font=font(28), fill=(20, 30, 50), anchor="lm")
    elif title.startswith("12 V DC jack"):
        d.text(((box[0]+box[2])/2, box[1]-62), title, font=font(28), fill=(20, 30, 50), anchor="mm")
        anc = "done"
    elif anc != "done":
        d.text(((box[0]+box[2])/2, box[1]-26), title, font=font(28), fill=(20, 30, 50), anchor="mm")

# ---------------- logic signals ESP32 -> A4988 ----------------
gap_l = esp_box[2]
def logic(src, dst, color, chan, text):
    s, t = P(src), P(dst)
    x = gap_l + 25 + chan * 42
    wire([s, (x, s[1]), (x, t[1]), t], color)
    dot(s, color); dot(t, color)
    tag(((x + t[0]) / 2 - 10, (s[1] + t[1]) / 2), text, color, 22)

logic("ESP.D26", "A.STP", COL["step"], 3, "GPIO26 -> STEP")
logic("ESP.D27", "A.DIR", COL["dir"], 2, "GPIO27 -> DIR")
logic("ESP.D25", "A.EN", COL["en"], 1, "GPIO25 -> ENABLE")
logic("ESP.D33", "A.MS1", COL["ms"], 0, "GPIO33 -> MS1")

# MS1-MS2-MS3 bridge (left edge of A4988)
ms = [P("A.MS1"), P("A.MS2"), P("A.MS3")]
bx = a_box[0] - 24
wire([(bx, ms[0][1]), (bx, ms[2][1])], COL["ms"], 7)
for m in ms[1:]:
    wire([m, (bx, m[1])], COL["ms"], 7)
for m in ms: dot(m, COL["ms"], 8)
tag((bx - 8, ms[2][1] + 42), "bridge MS1=MS2=MS3", COL["ms"], 20, anchor="rm")

# RST-SLP bridge
rs, sl = P("A.RST"), P("A.SLP")
bx2 = a_box[0] - 24
wire([rs, (bx2, rs[1]), (bx2, sl[1]), sl], COL["bridge"], 6)
dot(rs, COL["bridge"], 7); dot(sl, COL["bridge"], 7)
tag((bx2 - 8, sl[1] + 40), "bridge RESET-SLEEP", COL["bridge"], 20, anchor="rm")

# ---------------- power ----------------
# 12 V + : jack centre -> LM IN+ and A4988 VMOT
cen, slv = P("DC.CENTER"), P("DC.SLEEVE")
inp, inn = P("LM.IN+"), P("LM.IN-")
vm, gm = P("A.VMOT"), P("A.GND_M")
yb = 1790
# +12 from centre lug down to bottom bus, left to IN+, right up to VMOT
wire([cen, (cen[0], yb)], COL["v12"], 10)
wire([(inp[0], yb), (2360, yb)], COL["v12"], 10)
wire([inp, (inp[0], yb)], COL["v12"], 10)
wire([(2360, yb), (2360, vm[1]), vm], COL["v12"], 10)
dot(cen, COL["v12"]); dot(inp, COL["v12"]); dot(vm, COL["v12"])
# GND: sleeve -> IN- and A4988 GND (motor)
yg = 1745
wire([slv, (slv[0], yg)], COL["gnd"], 10)
wire([(inn[0], yg), (2410, yg)], COL["gnd"], 10)
wire([inn, (inn[0], yg)], COL["gnd"], 10)
wire([(2410, yg), (2410, gm[1]), gm], COL["gnd"], 10)
dot(slv, COL["gnd"]); dot(inn, COL["gnd"]); dot(gm, COL["gnd"])
tag((560, yb), "+12 V", COL["v12"], 24)
tag((560, yg), "GND (12 V return)", COL["gnd"], 24)
tag((cen[0]+70, cen[1]+40), "centre lug = +", COL["v12"], 20)
tag((slv[0]-60, slv[1]+50), "sleeve lug = -", COL["gnd"], 20)

# 5 V: LM OUT+ -> ESP32 VIN ; LM OUT- -> ESP32 GND (top row) - routed up the left outer edge
op, on = P("LM.OUT+"), P("LM.OUT-")
vin, gt = P("ESP.VIN"), P("ESP.GND_T")
wire([op, (880, op[1]), (880, 1112), (62, 1112), (62, vin[1]), vin], COL["v5"], 9)
dot(op, COL["v5"]); dot(vin, COL["v5"])
tag((88, 780), "5.0 V", COL["v5"], 22)
wire([on, (905, on[1]), (905, 1086), (34, 1086), (34, 222), (gt[0], 222), gt], COL["gnd"], 9)
dot(on, COL["gnd"]); dot(gt, COL["gnd"])
tag((60, 640), "GND", COL["gnd"], 22)

# logic power: ESP32 3V3 -> A4988 VDD ; ESP32 GND(top) -> A4988 GND (logic)
v33, gt = P("ESP.3V3"), P("ESP.GND_T")
vdd, gl = P("A.VDD"), P("A.GND_L")
wire([v33, (v33[0], 1010), (1450, 1010), (1450, vdd[1]), vdd], COL["v33"], 9)
dot(v33, COL["v33"]); dot(vdd, COL["v33"])
tag((1180, 1010), "3V3 -> VDD (logic)", COL["v33"], 22, fg=(20, 20, 20))
gb = P("ESP.GND_B")
wire([gb, (gb[0], 1058), (1525, 1058), (1525, gl[1]), gl], COL["gnd"], 9)
dot(gb, COL["gnd"]); dot(gl, COL["gnd"])
tag((1230, 1058), "GND -> A4988 logic GND", COL["gnd"], 22)

# ---------------- motor coils ----------------
leads = [P("NM.L1"), P("NM.L2"), P("NM.L3"), P("NM.L4")]
# coil A = 1A/1B, coil B = 2A/2B. Lead colours vary by motor vendor: find pairs with a multimeter.
L = {"L1": P("NM.L1"), "L2": P("NM.L2"), "L3": P("NM.L3"), "L4": P("NM.L4")}
motor_routes = [
    ("A.1A", COL["coilA"], 2330, "L1", (L["L1"][0] - 6, L["L1"][1] - 4)),
    ("A.1B", COL["coilA"], 2370, "L2", (L["L2"][0] + 2, L["L2"][1] - 6)),
    ("A.2A", COL["coilB"], 2450, "L3", (L["L3"][0] + 8, L["L3"][1] + 2)),
    ("A.2B", COL["coilB"], 2410, "L4", (L["L4"][0] - 2, L["L4"][1] + 8)),
]
for src, col, xr, lead, end in motor_routes:
    s0 = P(src)
    wire([s0, (xr, s0[1]), (xr, end[1] + 60), (end[0], end[1] + 60), end], col, 8)
    dot(s0, col, 8); dot(end, col, 7)
tag((2330, 1010), "1A / 1B = coil A", COL["coilA"], 22)
tag((2430, 1050), "2A / 2B = coil B", COL["coilB"], 22)

# ---------------- legend + notes ----------------
lx, ly = 1560, 1860
d.rounded_rectangle((lx, ly, 2520, ly + 180), radius=14, fill=(255, 255, 255), outline=(190, 195, 205), width=2)
d.text((lx + 16, ly + 12), "Wire colours", font=font(24), fill=(20, 30, 50))
legend = [("step", "GPIO26 STEP"), ("dir", "GPIO27 DIR"), ("en", "GPIO25 ENABLE"), ("ms", "GPIO33 MS1-3"),
          ("v12", "+12 V motor supply"), ("gnd", "GND"), ("v5", "5.0 V buck out"), ("v33", "3V3 logic"),
          ("coilA", "Motor coil A"), ("coilB", "Motor coil B"), ("bridge", "RESET-SLEEP bridge")]
for i, (k, t) in enumerate(legend):
    cx = lx + 20 + (i // 4) * 320
    yy = ly + 62 + (i % 4) * 36
    d.line((cx, yy, cx + 44, yy), fill=COL[k], width=9)
    d.text((cx + 56, yy), t, font=font(21, False), fill=(30, 30, 30), anchor="lm")

nx, ny = 90, 1862
notes = [
    "NOTES",
    "1. Set the LM2596 to 5.0 V with a multimeter before wiring ESP32 VIN. Never put 12 V on the ESP32.",
    "2. Put one 1000 uF / 25 V capacitor (owned) across A4988 VMOT (+) and GND (-); striped side to GND.",
    "3. Never plug/unplug the motor while powered. Motor lead colours vary: find the two coil pairs",
    "    with a multimeter (continuity); pair 1 goes to 1A/1B, pair 2 to 2A/2B. Swap one pair to reverse.",
    "4. Set the A4988 current limit to about 0.6-0.8 A (Vref approx. 0.5-0.65 V) and fit the heatsink.",
]
for i, t in enumerate(notes):
    d.text((nx, ny + i * 34), t, font=font(23, i == 0), fill=(20, 30, 50))

canvas.save(OUT)
canvas.save(ROOT / "tmp" / "wiring_draft.png")
print({k: (round(v[0]), round(v[1])) for k, v in pads.items()})
