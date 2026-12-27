#!/usr/bin/env python3
"""Build docs/ASSEMBLY_GUIDE.pdf: an IKEA-style picture guide for the Rev 3 desktop 3D scanner.
Line art comes from scripts/guide_art.py (tmp/guide/*.png); run that first with a Python that has vtk."""
import json, math
from pathlib import Path
from PIL import Image as PILImage
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "tmp" / "guide"
PTS = json.loads((ART / "pts.json").read_text())
pdfmetrics.registerFont(TTFont("R", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("B", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"))
PW, PH = 612, 792
ACC = (0.77, 0.33, 0.11)
GREY = (.3, .3, .32)
c = canvas.Canvas(str(ROOT / "docs" / "ASSEMBLY_GUIDE.pdf"), pagesize=(PW, PH))
c.setTitle("Desktop 3D scanner Rev 3 assembly guide"); c.setAuthor("Finn McSherry")
PAGE = [0]


def T(x, y, s, size=11, b=False, a="l", col=(0, 0, 0)):
    c.setFont("B" if b else "R", size); c.setFillColorRGB(*col)
    {"l": c.drawString, "c": c.drawCentredString, "r": c.drawRightString}[a](x, y, s)


def end(num=True):
    PAGE[0] += 1
    if num and PAGE[0] > 1: T(PW / 2, 26, str(PAGE[0]), 10, True, "c")
    c.showPage()


def step_head(n, title):
    T(40, PH - 92, str(n), 58, True, col=ACC); T(92 if n < 10 else 128, PH - 74, title, 20, True)


def box(x, y, w, h, r=10, lw=1.4, fill=None):
    c.setLineWidth(lw); c.setStrokeColorRGB(0, 0, 0)
    if fill is not None: c.setFillColorRGB(*fill)
    c.roundRect(x, y, w, h, r, fill=int(fill is not None), stroke=1)


def arrow(p, q, w=2.4, col=ACC, head=9):
    (x0, y0), (x1, y1) = p, q; L = math.hypot(x1 - x0, y1 - y0) or 1; ux, uy = (x1 - x0) / L, (y1 - y0) / L
    c.setStrokeColorRGB(*col); c.setFillColorRGB(*col); c.setLineWidth(w); c.setLineCap(1)
    c.line(x0, y0, x1 - ux * head, y1 - uy * head)
    k = c.beginPath(); k.moveTo(x1, y1); k.lineTo(x1 - ux * head - uy * head * .5, y1 - uy * head + ux * head * .5); k.lineTo(x1 - ux * head + uy * head * .5, y1 - uy * head - ux * head * .5); k.close(); c.drawPath(k, fill=1, stroke=0)
    c.setLineCap(0)


def art(name, bx, path=None):
    """Fit an image inside bx = (x, y, w, h), centred. Returns a mapper from image pixels to page points."""
    f = Path(path) if path else ART / f"{name}.png"
    iw, ih = PILImage.open(f).size; x, y, w, h = bx
    s = min(w / iw, h / ih); dw, dh = iw * s, ih * s; ox, oy = x + (w - dw) / 2, y + (h - dh) / 2
    c.drawImage(ImageReader(str(f)), ox, oy, dw, dh, mask="auto")
    return lambda p: (ox + p[0] * s, oy + dh - p[1] * s)


def tag(x, y, s, size=9.5, a="c", to=None, qty=None):
    """White callout label at (x, y) baseline; optional leader to a page point."""
    wq = pdfmetrics.stringWidth(f"{qty}x  ", "B", size) if qty is not None else 0
    w = wq + pdfmetrics.stringWidth(s, "B", size) + 12; x0 = {"c": x - w / 2, "l": x, "r": x - w}[a]
    if to is not None:
        if x0 <= to[0] <= x0 + w:
            ax, ay = to[0], (y - 5 if to[1] < y else y + size + 3)
        else:
            ax, ay = (x0 if to[0] < x0 else x0 + w), y + size * .35
        c.setLineWidth(.8); c.setStrokeColorRGB(.25, .25, .25); c.line(ax, ay, *to)
        c.setFillColorRGB(*ACC); c.circle(*to, 2.2, fill=1, stroke=0)
    c.setFillColorRGB(1, 1, 1); c.setStrokeColorRGB(0, 0, 0); c.setLineWidth(1); c.roundRect(x0, y - 5, w, size + 8, 5, fill=1, stroke=1)
    if qty is not None:
        T(x0 + 6, y, f"{qty}x", size, True, col=ACC); T(x0 + 6 + wq, y, s, size, True)
    else:
        T(x0 + 6, y, s, size, True)


def warn(y, lines, x=40, w=532, title=None):
    h = 20 + 15 * len(lines) + (16 if title else 0)
    box(x, y - h, w, h, 9, 2.2)
    c.setFillColorRGB(0, 0, 0); k = c.beginPath(); k.moveTo(x + 14, y - h / 2 - 11); k.lineTo(x + 27, y - h / 2 + 12); k.lineTo(x + 40, y - h / 2 - 11); k.close(); c.drawPath(k, fill=1)
    T(x + 27, y - h / 2 - 8, "!", 14, True, "c", (1, 1, 1))
    yy = y - 20
    if title: T(x + 52, yy, title, 11, True); yy -= 17
    for l in lines: T(x + 52, yy, l, 10); yy -= 15
    return y - h


def badge(x, y, big, small, w=118, h=46):
    box(x, y, w, h, 9, 1.2); T(x + w / 2, y + 24, big, 14, True, "c"); T(x + w / 2, y + 9, small, 8, False, "c", GREY)


def foot(lines, y=70):
    for i, l in enumerate(lines):
        T(40, y - i * 15, l, 10.5, col=(.15, .15, .17))


# ---------------- icons ----------------
def icon(kind, cx, cy):
    c.saveState(); c.translate(cx, cy); c.setStrokeColorRGB(0, 0, 0); c.setFillColorRGB(0, 0, 0); c.setLineWidth(2.2); c.setLineJoin(1); c.setLineCap(1)
    if kind == "hex":
        c.setLineWidth(6); c.line(-20, 24, -20, -16); c.line(-20, -16, 26, -16)
    elif kind == "iron":
        c.setLineWidth(8); c.line(6, 26, 28, 4); c.setLineWidth(3); c.line(6, 26, -14, 6); c.setLineWidth(1.6); c.rect(-30, -26, 14, 10); c.line(-30, -21, -16, -21)
    elif kind == "multi":
        c.roundRect(-22, -28, 44, 56, 5); c.rect(-15, 8, 30, 14); c.circle(0, -10, 9); c.line(0, -10, 5, -3)
    elif kind == "scissors":
        c.setLineWidth(3); c.line(-22, -24, 8, 10); c.line(22, -24, -8, 10); c.circle(-14, 18, 8); c.circle(14, 18, 8)
    elif kind == "usb":
        c.rect(-12, -26, 24, 34); c.rect(-7, 8, 14, 16); c.line(-3, 14, -3, 19); c.line(3, 14, 3, 19)
    elif kind == "printer":
        c.rect(-28, -10, 56, 24); c.rect(-18, 14, 36, 14); c.rect(-18, -26, 36, 16); c.circle(20, 2, 2, fill=1)
    elif kind == "phone":
        c.roundRect(-15, -28, 30, 56, 5); c.line(-5, 22, 5, 22)
    elif kind == "ruler":
        c.rect(-30, -10, 60, 20); [c.line(-30 + k * 10, 10, -30 + k * 10, 2 if k % 2 else -2) for k in range(1, 6)]
    c.restoreState()


def screw_icon(cx, cy, L, d, kind="shcs"):
    c.saveState(); c.translate(cx, cy); c.setStrokeColorRGB(0, 0, 0); c.setFillColorRGB(1, 1, 1); c.setLineWidth(1.2)
    if kind == "nut":
        c.rect(-d * .4, -d * .9, d * .8, d * 1.8); c.circle(0, 0, d * .5)
    elif kind == "insert":
        c.rect(-L / 2, -d / 2, L, d); [c.line(-L / 2 + k * L / 6, -d / 2, -L / 2 + k * L / 6 + 2, d / 2) for k in range(1, 6)]
    elif kind == "dowel":
        c.roundRect(-L / 2, -d / 2, L, d, d / 2)
    elif kind == "hexbolt":
        c.rect(-L / 2 - 5, -d * .95, 5, d * 1.9); c.rect(-L / 2, -d / 2, L, d); [c.line(-L / 2 + k * 3, -d / 2, -L / 2 + k * 3 + 1.5, d / 2) for k in range(1, int(L / 3))]
    else:
        hd = d * 1.6; c.rect(-L / 2 - hd * .6, -hd / 2, hd * .6, hd); c.rect(-L / 2 - hd * .45, -d * .25, hd * .3, d * .5)
        c.rect(-L / 2, -d / 2, L, d); [c.line(-L / 2 + k * 3, -d / 2, -L / 2 + k * 3 + 1.5, d / 2) for k in range(1, int(L / 3))]
    c.restoreState()


# ======================= pages =======================
def cover():
    T(40, PH - 110, "DESKTOP 3D SCANNER", 34, True)
    T(40, PH - 140, "Assembly guide, Rev 3", 16, False, col=GREY)
    im = PILImage.open(ROOT / "docs" / "assembly_iso.png"); W, H = im.size
    crop = im.crop((int(W * .03), int(H * .12), int(W * .99), int(H * .86)))
    tmp = ART / "cover_crop.png"; crop.save(tmp)
    art(None, (20, 250, 572, 380), tmp)
    for x, (b, s) in zip([40, 176, 312, 448], [("48 h", "print time (estimate)"), ("2 to 3 h", "build time (estimate)"), ("1,390 g", "PLA, 6 plates"), ("1", "person")]):
        badge(x, 170, b, s)
    T(40, 130, 'Holds a phone 58 to 95 mm wide, or a camera on a standard 1/4"-20 screw.', 10.5)
    T(40, 114, "All parts print in PLA on a Bambu Lab P2S with a 0.4 mm nozzle, no supports.", 10.5)
    end(False)


def you_need():
    T(40, PH - 70, "You need", 24, True)
    tools = [("hex", "Hex keys", "2, 2.5, 3 mm"), ("iron", "Soldering iron", "insert tips"), ("multi", "Multimeter", "set 5.00 V, Vref"), ("scissors", "Scissors", "cut the foam pads"),
             ("printer", "Paper printer", "calibration mat"), ("usb", "USB cable", "ESP32 to PC"), ("phone", "Phone or camera", '58 to 95 mm / 1/4"-20'), ("ruler", "Ruler", "check the mat scale")]
    for i, (k, n, s) in enumerate(tools):
        x = 40 + (i % 4) * 135; y = PH - 200 - (i // 4) * 125
        box(x, y, 126, 112, 9, 1.2); icon(k, x + 63, y + 66); T(x + 63, y + 22, n, 10.5, True, "c"); T(x + 63, y + 9, s, 8, False, "c", GREY)
    y0 = PH - 362
    T(40, y0, "Hardware", 16, True)
    hw = [("M2x20 screw", "shcs", 20, 2, "1"), ("M3x8 screw", "shcs", 8, 3, "8"), ("M3x12 screw", "shcs", 12, 3, "12"), ("M3x18 screw", "shcs", 18, 3, "4"), ("M3 grub screw", "shcs", 6, 3, "1"),
          ("M4x30 screw", "shcs", 30, 4, "2"), ("M4x45 pivot screw", "shcs", 45, 4, "1"), ("M4x50 lock screw", "shcs", 50, 4, "1"), ("M3 nut", "nut", 0, 5.5, "8"), ("M4 nut", "nut", 0, 7, "5"),
          ('1/4"-20 x 3/4" bolt', "hexbolt", 19, 6.35, "1"), ('1/4"-20 nut', "nut", 0, 11, "1"),
          ("M2x6x3.2 insert", "insert", 6, 3.2, "1"), ("M3x6x4.2 insert", "insert", 6, 4.2, "12"), ("M4x8x6 insert", "insert", 8, 6, "2"),
          ("Dowel pin 6x30", "dowel", 30, 6, "2"), ("Dowel pin 2x10", "dowel", 10, 2, "2"), ("608ZZ bearing", "brg", 0, 22, "7")]
    for i, (n, k, L, d, q) in enumerate(hw):
        col, row = i % 5, i // 5
        x = 40 + col * 108; y = y0 - 86 - row * 74
        box(x, y, 100, 66, 7, 1)
        if k == "brg":
            c.setLineWidth(1.2); c.setStrokeColorRGB(0, 0, 0); c.circle(x + 50, y + 40, 13); c.circle(x + 50, y + 40, 9); c.circle(x + 50, y + 40, 4.5)
        else:
            screw_icon(x + 50, y + 40, max(L * 1.2, 8), d * 1.5, k)
        fs = 8.2
        while fs > 5.5 and pdfmetrics.stringWidth(f"{q}x ", "B", fs) + pdfmetrics.stringWidth(n, "B", fs) > 92: fs -= 0.2
        wq = pdfmetrics.stringWidth(f"{q}x ", "B", fs); wn = pdfmetrics.stringWidth(n, "B", fs); x0 = x + 50 - (wq + wn) / 2
        T(x0, y + 7, f"{q}x", fs, True, col=ACC); T(x0 + wq, y + 7, n, fs, True)
    yb = y0 - 86 - 3 * 74
    T(40 + 3 * 108 + 8, yb + 50, "Also", 10, True)
    for k, l in enumerate(["2 mm adhesive EVA foam (6 pads)", "Six 12 x 2 mm rubber feet", "12 V battery pack", "Electronics: see CAD/BOM.csv"]):
        T(40 + 3 * 108 + 8, yb + 37 - k * 12, l, 8.6, col=(.2, .2, .22))
    warn(yb - 14, ["Set the LM2596 to 5.00 V before you connect the ESP32, and Vref to 0.40 V before the first run.",
                   "Inserts go in hot, about 225 °C. Hold the iron by its handle only.",
                   "Hold the arm with one hand before you pull the angle-lock bolt. Without it the arm swings freely."], title="Before you start")
    end()


PARTS = [("P_Base_Front", "Base, front half", 1), ("P_Base_Rear", "Base, rear half", 1), ("P_Splice_Bar", "Splice bar", 2), ("P_Motor_Deck", "Motor deck", 1),
         ("P_Platter_240mm", "Platter", 1), ("P_Arm_L", "Arm, left half", 1), ("P_Arm_R", "Arm, right half", 1), ("P_Battery_Hatch", "Battery hatch", 1),
         ("P_Vise_Body", "Vise body", 1), ("P_Vise_Jaw", "Sliding jaw", 1), ("P_Vise_Shoe", "Quick-release shoe", 1), ("P_Clamp_Screw", "Clamp screw", 1),
         ("P_Lock_Knob", "Angle-lock knob", 1), ("P_Thumbwheel", "Camera thumbwheel", 1), ("P_Camera_Stop", "Camera stop", 1), ("P_Pinion_20T", "Pinion, 20 teeth", 1),
         ("P_Pilot_Pin", "Pilot pin", 1), ("P_Axle_Pin", "Axle pin", 6)]


def printed_parts():
    T(40, PH - 70, "Printed parts", 24, True)
    T(40, PH - 90, "24 parts, 18 shapes. Shown in their print orientation.", 10.5, col=GREY)
    for i, (n, label, q) in enumerate(PARTS):
        x = 40 + (i % 4) * 135; y = PH - 240 - (i // 4) * 128
        box(x, y, 126, 118, 8, 1)
        art("part_" + n, (x + 6, y + 26, 114, 86))
        T(x + 8, y + 10, f"{q}x", 9.5, True, col=ACC)
        fs = 8.6
        while fs > 5.5 and pdfmetrics.stringWidth(label, "B", fs) > 92: fs -= 0.2
        T(x + 26, y + 10, label, fs, True)
    end()


def plates():
    T(40, PH - 70, "Print", 24, True)
    T(112, PH - 66, "PLA, 0.4 mm nozzle, 0.20 mm layers, no supports. Settings are in the file.", 10, col=GREY)
    art(None, (30, 250, 552, 450), ROOT / "docs" / "plate_layout.png")
    rows = [("1", "Base front, 2 splice bars, motor deck", "376 g", "11.5 h"), ("2", "Base rear", "351 g", "10.3 h"), ("3", "Platter", "235 g", "7.9 h"),
            ("4", "Two arm halves", "221 g", "9.5 h"), ("5", "Phone vise, battery hatch", "157 g", "6.3 h"), ("6", "Knobs, clamp screw, thumbwheel, stop, pinion, pins", "50 g", "2.8 h")]
    y = 225
    T(44, y, "Plate", 9.5, True); T(90, y, "Parts", 9.5, True); T(470, y, "PLA", 9.5, True, "r"); T(540, y, "Time", 9.5, True, "r")
    for r in rows:
        y -= 17; T(44, y, r[0], 9.5); T(90, y, r[1], 9.5); T(470, y, r[2], 9.5, a="r"); T(540, y, r[3], 9.5, a="r")
    warn(y - 14, ["Print plate 6 first and check the fits: a bearing on an axle pin, the pinion on the motor shaft.",
                  "Push a screw through the thin 0.2 mm skins in stepped holes.",
                  "Open CAD/DesktopScanner_P2S_PLA_0.4.3mf in Bambu Studio."])
    end()



INSERTS = [("Motor posts, inside the base", "M3x6x4.2", 4), ("Battery hatch screws", "M3x6x4.2", 2), ("Arm half", "M3x6x4.2", 4),
           ("Camera stop holes, under the arm deck", "M3x6x4.2", 2), ("Arm deck seam", "M2x6x3.2", 1), ("Vise shoe", "M4x8x6", 2)]


def inserts():
    step_head(1, "Heat-set inserts")
    T(40, PH - 112, "Press each insert in straight with the iron at about 225 °C. Stop when it is flush.", 10.5)
    cells = [("part_P_Base_Front", "Base, front half", (40, 420)), ("part_P_Base_Rear", "Base, rear half", (312, 420)),
             ("step7", "Arm halves", (40, 190)), ("part_P_Vise_Shoe", "Vise shoe", (312, 190))]
    for n, t, (x, y) in cells:
        box(x, y, 260, 220, 9, 1.1); art(n, (x + 8, y + 26, 244, 186)); T(x + 130, y + 9, t, 10, True, "c")
    y = 160
    T(44, y, "Where", 9.5, True); T(420, y, "Insert", 9.5, True); T(560, y, "Qty", 9.5, True, "r")
    c.setLineWidth(.6); c.setStrokeColorRGB(.6, .6, .6); c.line(40, y - 5, 572, y - 5)
    for w, ins, q in INSERTS:
        y -= 16; T(44, y, w, 9.5); T(420, y, ins, 9.5); T(560, y, str(q), 9.5, a="r")
    end()


def step_page(n, title, img, labels, arrows, lines, bx=(30, 150, 552, 520), extra=None):
    step_head(n, title)
    m = art(img, bx)
    for (x0, y0), (x1, y1) in arrows:
        arrow((x0, y0), (x1, y1))
    for lab in labels:
        text, lx, ly, key = lab[:4]; qty = lab[4] if len(lab) > 4 else None; a = lab[5] if len(lab) > 5 else "c"
        to = m(PTS[img][key]) if key else None
        tag(lx, ly, text, 9.5, a, to, qty)
    if extra: extra(m)
    foot(lines, 104 if len(lines) > 2 else 90)
    end()


def steps():
    step_page(2, "Join the base halves", "step1",
              [("Base, front half", 120, 250, "front"), ("Base, rear half", 500, 600, "rear"), ("Dowel pin 6x30", 150, 560, "dowel", 2),
               ("Splice bar with 4x M3 nuts", 330, 660, "splice", 2)],
              [],
              ["Press the two dowels into one half and push the halves together.",
               "Drop four M3 nuts into each splice bar. Pull the bars down with eight M3x12 screws from below."])
    step_page(3, "Fit the motor and pinion", "step2",
              [("NEMA 17 motor", 150, 300, "motor"), ("Motor deck", 500, 560, "deck"), ("Pinion, 20 teeth", 470, 640, "pinion"),
               ("Motor posts with M3 inserts", 470, 230, "posts", 4)],
              [],
              ["Bolt the motor under the deck with four M3x8 screws.",
               "Bolt the deck to the posts with four M3x12 screws.",
               "Slide the pinion onto the shaft and tighten the grub screw onto the flat."])
    step_page(4, "Drop in seven 608ZZ bearings", "step3",
              [("Roller: bearing on axle pin", 470, 640, "roller145", 6), ("Centre pilot bearing", 200, 640, "pilot", 1)],
              [],
              ["Put six 608ZZ bearings on the printed axle pins and drop them into the slotted posts.",
               "Press the seventh bearing into the centre seat."])
    step_page(5, "Lay in the electronics", "step4",
              [("ESP32, USB to the rear", 520, 640, "esp"), ("A4988 driver and LM2596", 150, 640, "small1")], [],
              ["Set the LM2596 to 5.00 V before connecting the ESP32. Wire from docs/WIRING.md.",
               "Put the ESP32 with its USB socket toward the rear wall."])
    step_page(6, "Lower the platter", "step5",
              [("Platter", 150, 640, "platter"), ("Pilot pin", 470, 300, "pilot")], [],
              ["Lower the platter onto the rollers with the pilot pin in the centre bearing.",
               "Turn it by hand until the teeth drop into mesh.",
               "Glue on the calibration mat, printed at 100 % scale."])
    step_page(7, "Fit the battery from below", "step6",
              [("12 V battery pack", 120, 640, "batt"), ("Battery hatch, 2x M3x8", 470, 640, "hatch"), ("Rubber feet", 520, 200, "feet", 6)], [],
              ["Turn the base over. Slide the 12 V pack in, plug it in through the opening, hook the hatch and add two M3x8 screws.",
               "Stick on the six 12 mm rubber feet."])
    step_page(8, "Close the arm around the thumbwheel", "step7",
              [("Arm, left half", 150, 640, "left"), ("Arm, right half", 470, 640, "right"), ('Camera thumbwheel, 1/4"-20 bolt', 170, 200, "wheel"),
               ("Arm screws", 500, 200, "screws", 5)],
              [],
              ['Press the 1/4"-20 x 3/4" bolt into the thumbwheel first. Trap the wheel between the arm halves.',
               "Join the halves with four M3x18 screws and one M2x20 screw."])
    step_page(9, "Hang the arm in the yoke", "step8",
              [("Arm", 120, 600, "arm"), ("M4x45 pivot screw + nut", 500, 230, "pivot_bolt", 1), ("Lock knob, M4x50", 500, 600, "knob", 1)],
              [],
              ["Put the M4x45 screw through the pivot with a nut. Snug, but free to swing.",
               "Press the M4x50 screw into the knob. Push it through the hole for your angle and turn it into the captive nut."])
    step_page(10, "Build the phone vise", "step9",
              [("Clamp screw", 110, 640, "clamp"), ("Vise body", 330, 640, "body"), ("Sliding jaw", 520, 640, "jaw"), ("Quick-release shoe", 470, 200, "shoe")],
              [],
              ['Press a 1/4"-20 nut into the shoe. Bolt the body to the shoe with two M4x30 screws.',
               "Slide the clamp screw into the body, lock it with two 2 x 10 mm pins, then wind the jaw on.",
               "Stick 2 mm foam on the jaws, the lips and the ledge."])


def phone_page():
    step_head(11, "Mount the phone")
    m = art("vise_close", (30, 170, 552, 500))
    tag(120, 640, "Side knob closes the jaw", 9.5, to=m(PTS["vise_close"]["knob"]))
    tag(480, 640, "Sliding jaw, foam faced", 9.5, to=m(PTS["vise_close"]["jaw"]))
    tag(300, 150, "Ledge under the phone", 9.5, to=m(PTS["vise_close"]["ledge"]))
    foot(["Hook the vise over the back edge of the deck and turn the thumbwheel until it is snug.",
          "Open the jaw, stand the phone on the ledge, and turn the side knob until it is firm. Tug the phone before you let go.",
          "Fits phones 58 to 95 mm wide, case included."], 110)
    end()


def camera_page():
    step_head(12, "Mount a camera")
    src = PILImage.open(ROOT / "docs" / "mount_modes_closeup.png"); W_, H_ = src.size
    cp = ART / "modes_camera.png"; src.crop((int(W_ * .47), int(H_ * .08), W_, H_)).save(cp)
    art(None, (20, 230, 270, 420), cp)
    m = art("camera_close", (300, 200, 290, 460))
    tag(440, 640, 'Captive thumbwheel, 1/4"-20', 9.5, to=m(PTS["camera_close"]["wheel"]))
    tag(440, 180, "Anti-twist stop (optional)", 9.5, to=m(PTS["camera_close"]["stop"]))
    foot(["Undo the thumbwheel and lift the vise off. Put the foam pad on the deck.",
          "Set the camera on the deck and turn the wheel into its tripod socket. Up to 750 g.",
          "Bolt on the camera stop with two M3x8 screws if the body can twist."], 120)
    end()


def angle_page():
    step_head(13, "Change the angle")
    m = art("lock_close", (40, 330, 532, 330))
    tag(200, 640, "Lock knob", 9.5, to=m(PTS["lock_close"]["knob"]))
    tag(470, 640, "Pivot", 9.5, to=m(PTS["lock_close"]["pivot"]))
    # four angles
    for i, el in enumerate((15, 35, 55, 75)):
        x = 40 + i * 135
        box(x, 170, 126, 120, 9, 1.1)
        cx, cy, R = x + 63, 215, 40
        c.setLineWidth(1.2); c.setStrokeColorRGB(.5, .5, .5); c.line(cx, cy, cx - R * 1.1, cy)
        a = math.radians(el); c.setStrokeColorRGB(*ACC); c.setLineWidth(3); c.line(cx, cy, cx - R * math.cos(a), cy + R * math.sin(a))
        c.setStrokeColorRGB(0, 0, 0); c.setLineWidth(1); c.circle(cx, cy, 3, fill=0)
        T(x + 63, y_ := 178, f"{el}°", 13, True, "c")
    foot(["Hold the arm with one hand, pull the lock knob out, swing the arm to the next hole and screw the knob back in.",
          "Scan passes: 15°, 35°, 55°, 75°. At 75° a camera clears objects only up to 154 mm tall."], 130)
    end()


def done_page():
    T(40, PH - 80, "Done", 28, True)
    art("iso_phone", (20, 400, 280, 280)); art("iso_camera", (312, 400, 280, 280))
    T(160, 380, "Phone", 12, True, "c"); T(452, 380, "Camera", 12, True, "c")
    art(None, (30, 60, 552, 300), ROOT / "CAD" / "Assembly_Exploded.png")
    end()


def build():
    cover(); you_need(); printed_parts(); plates(); inserts(); steps(); phone_page(); camera_page(); angle_page(); done_page()


if __name__ == "__main__":
    build(); c.save(); print("pages", PAGE[0])
