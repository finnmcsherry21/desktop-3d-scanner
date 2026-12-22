#!/usr/bin/env python3
"""Desktop photogrammetry 3D scanner - Rev 2 parametric metric CAD generator (build123d).

Rev 2 goals (Finn): standard, uniform, right-angle printed parts; simple bolted joints;
clevis + M3 pivot bolt + index-hole plate with one removable M3 locking bolt for the 4 camera
angles (15/35/55/75 deg); rubber-band clip-in phone cradle; anti-tip stabilizer rail.

Outputs:
  CAD/Parts/*.step                       individual printed parts (metric STEP, print orientation)
  CAD/DesktopScanner_Assembly.step       grouped assembly (Printed Parts / Electronics / Bearings /
                                         Bolts-Nuts-Washers / Heat Inserts / Rubber Bands)
  CAD/DesktopScanner_P2S_PLA_0.4.3mf     Bambu P2S 256x256 plates, PLA, supports OFF
  tmp/render/*.stl                       assembly-position meshes for renders + verification

Gears reused from Rev 1: 20T pinion + 100T internal ring, analytical 2D involute polygons.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
import trimesh
from build123d import (
    Align, Axis, Box, Compound, Cylinder, Pos, Rot, Plane, Polygon, export_step, export_stl, extrude,
)

sys.path.insert(0, str(Path(__file__).resolve().parent))
from params import *  # noqa
from gears import make_pinion, make_internal_ring, polygon_face, _teardrop_prism

ROOT = Path(__file__).resolve().parents[1]
CAD = ROOT / "CAD"
PARTS = CAD / "Parts"
TMP = ROOT / "tmp"
RDIR = TMP / "render"
for d in (CAD, PARTS, TMP, RDIR):
    d.mkdir(parents=True, exist_ok=True)

CMIN = (Align.CENTER, Align.CENTER, Align.MIN)
MIN3 = (Align.MIN, Align.MIN, Align.MIN)

M3_CLEAR = 3.2
M4_CLEAR = 4.3
M3_INSERT = 4.2
B608_OD = 22.0
B608_ID = 8.0


def box(x0, x1, y0, y1, z0, z1):
    return Pos(x0, y0, z0) * Box(x1 - x0, y1 - y0, z1 - z0, align=MIN3)


def cylz(r, z0, z1, x=0.0, y=0.0):
    return Pos(x, y, z0) * Cylinder(r, z1 - z0, align=CMIN)


def cyl_y(r, y0, y1, x=0.0, z=0.0):
    """Cylinder along +Y."""
    return Pos(x, y0, z) * Rot(-90, 0, 0) * Cylinder(r, y1 - y0, align=CMIN)


def cyl_x(r, x0, x1, y=0.0, z=0.0):
    """Cylinder along +X."""
    return Pos(x0, y, z) * Rot(0, 90, 0) * Cylinder(r, x1 - x0, align=CMIN)


def _roof_x(r, x0, x1, y=0.0, z=0.0):
    k = r / math.sqrt(2.0)
    pl = Plane(origin=(x0, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0))
    sk = pl * Polygon((-k, z + k), (k, z + k), (0.0, z + r * math.sqrt(2.0)), align=None)
    w = extrude(sk, amount=x1 - x0)
    if w.bounding_box().min.X < x0 - 0.01:
        w = Pos(x1 - x0, 0, 0) * w
    return Pos(0, y, 0) * w


def _roof_y(r, y0, y1, x=0.0, z=0.0):
    k = r / math.sqrt(2.0)
    pl = Plane(origin=(0, y0, 0), x_dir=(1, 0, 0), z_dir=(0, 1, 0))
    sk = pl * Polygon((x - k, -(z + k)), (x + k, -(z + k)), (x, -(z + r * math.sqrt(2.0))), align=None)
    w = extrude(sk, amount=y1 - y0)
    if w.bounding_box().min.Y < y0 - 0.01:
        w = Pos(0, y1 - y0, 0) * w
    return w


def teardrop_x(r, x0, x1, y=0.0, z=0.0):
    """Horizontal hole along X: exact cylinder + 45 deg roof pointing +Z."""
    return cyl_x(r, x0, x1, y, z) + _roof_x(r, x0, x1, y, z)


def teardrop_y(r, y0, y1, x=0.0, z=0.0):
    """Horizontal hole along Y: exact cylinder + 45 deg roof pointing +Z."""
    return cyl_y(r, y0, y1, x, z) + _roof_y(r, y0, y1, x, z)


# ==============================================================================================
# BASE: bottom plate + walls + motor bridge + roller forks + stabilizer rail + splice plates
# ==============================================================================================
ROLLER_ANGLES = [35.0, 145.0, 210.0, 250.0, 290.0, 330.0]
IN_CHEEK = (89.0, 94.0)
OUT_CHEEK = (102.0, 107.0)
AXLE_D = 8.0
POCKET = (-27.0, 27.0, 33.0, 87.0, 4.0)     # motor-body relief pocket in the bottom plate
MX, MY = MOTOR_XY


def roller_fork(deg):
    """Rectangular fork for one perimeter 608ZZ roller: two radial-normal plates + tie foot."""
    top = ROLLER_CZ + 5.5
    b = None
    for (r0, r1) in (IN_CHEEK, OUT_CHEEK):
        c = box(r0, r1, -13.0, 13.0, BASE_T - 0.01, top)
        b = c if b is None else b + c
    foot_top = ROLLER_CZ - 11.0 - 1.5
    b = b + box(IN_CHEEK[0], OUT_CHEEK[1], -13.0, 13.0, BASE_T - 0.01, foot_top)
    # axle: through hole in outer plate, blind hole (2.5 deep) in inner plate -> pin retained
    b = b - teardrop_x(AXLE_D / 2, IN_CHEEK[1], OUT_CHEEK[1] + 1.0, 0.0, ROLLER_CZ)
    b = b - teardrop_x(AXLE_D / 2, IN_CHEEK[1] - 2.5, IN_CHEEK[1] + 0.01, 0.0, ROLLER_CZ)
    return Rot(0, 0, deg) * b


def wall_screw_pts():
    pts = []
    for sy in (-70.0, 0.0, 70.0):
        pts += [(-107.0, sy), (107.0, sy)]
    for sx in (-70.0, 0.0, 70.0):
        pts.append((sx, 107.0))
    return pts


def build_bottom_plate():
    p = box(-BASE_HALF, BASE_HALF, -BASE_HALF, BASE_HALF, 0, BASE_T)
    # motor relief pocket (leaves 4 mm floor)
    p = p - box(POCKET[0], POCKET[1], POCKET[2], POCKET[3], POCKET[4], BASE_T + 1)
    # central pilot bearing boss: 608ZZ pocket dia 22.00
    boss = cylz(16.0, BASE_T - 0.01, BASE_T + 7.0)
    p = p + boss
    p = p - cylz(B608_OD / 2, BASE_T, BASE_T + 7.2)
    for a in ROLLER_ANGLES:
        p = p + roller_fork(a)
    # M3 insert holes for wall feet and motor-bridge posts
    for (x, y) in wall_screw_pts():
        p = p - cylz(M3_INSERT / 2, BASE_T - 6.5, BASE_T + 0.01, x, y)
    for x in (-27.0, 27.0):
        for y in (MY - 20.0, MY + 20.0):
            p = p - cylz(M3_INSERT / 2, BASE_T - 6.5, BASE_T + 0.01, x, y)
    # splice plate screws into the front edge (2 inserts)
    p = p - cylz(M3_INSERT / 2, BASE_T - 6.5, BASE_T + 0.01, 0.0, -114.0)
    p.label = "P_Base_Bottom_Plate"
    return p


def build_wall_side(sx):
    x0, x1 = (BASE_HALF - WALL_T, BASE_HALF) if sx > 0 else (-BASE_HALF, -BASE_HALF + WALL_T)
    w = box(x0, x1, -BASE_HALF + WALL_T, BASE_HALF - WALL_T, BASE_T, WALL_TOP)
    f0, f1 = (x0 - 14.0, x0 + 0.01) if sx > 0 else (x1 - 0.01, x1 + 14.0)
    w = w + box(f0, f1, -BASE_HALF + 3 * WALL_T, BASE_HALF - 3 * WALL_T, BASE_T, BASE_T + 6.0)
    for sy in (-70.0, 0.0, 70.0):
        w = w - cylz(M3_CLEAR / 2, BASE_T - 1, BASE_T + 7.0, sx * 107.0, sy)
    w.label = "P_Wall_Side"
    return w


def build_wall_back():
    w = box(-BASE_HALF + WALL_T, BASE_HALF - WALL_T, BASE_HALF - WALL_T, BASE_HALF, BASE_T, WALL_TOP)
    w = w + box(-BASE_HALF + 3 * WALL_T, BASE_HALF - 3 * WALL_T, BASE_HALF - WALL_T - 14.0, BASE_HALF - WALL_T + 0.01,
                BASE_T, BASE_T + 6.0)
    for sx in (-70.0, 0.0, 70.0):
        w = w - cylz(M3_CLEAR / 2, BASE_T - 1, BASE_T + 7.0, sx, 107.0)
    # cable opening for USB-C + DC jack leads
    w = w - box(-30.0, 30.0, BASE_HALF - WALL_T - 1, BASE_HALF + 1, 20.0, 40.0)
    w.label = "P_Wall_Back"
    return w


def build_motor_post(sx):
    """Rectangular post holding the motor bridge plate; foot flange screwed down into base inserts."""
    x = sx * 36.0
    p = box(x - 5.0, x + 5.0, MY - 26.0, MY + 26.0, BASE_T, DECK_Z0)
    f0, f1 = (x - 5.0, x + 14.0) if sx < 0 else (x - 14.0, x + 5.0)
    p = p + box(f0, f1, MY - 26.0, MY + 26.0, BASE_T, BASE_T + 6.0)
    for y in (MY - 20.0, MY + 20.0):
        p = p - cylz(M3_CLEAR / 2, BASE_T - 1, BASE_T + 7.0, sx * 27.0, y)
        p = p - cylz(M3_INSERT / 2, DECK_Z0 - 6.5, DECK_Z0 + 0.01, x, y)       # bridge screw insert in post top
    p.label = "P_Motor_Post"
    return p


def build_motor_bridge():
    """Flat rectangular bridge plate: NEMA 17 hangs below (4x M3x8), plate screwed to the 2 posts (4x M3x8)."""
    d = box(MX - 46.0, MX + 46.0, MY - 27.0, MY + 27.0, DECK_Z0, DECK_Z1)
    d = d - cylz(11.25, DECK_Z0 - 1, DECK_Z1 + 1, MX, MY)
    for sx in (-1, 1):
        for sy in (-1, 1):
            d = d - cylz(M3_CLEAR / 2, DECK_Z0 - 1, DECK_Z1 + 1, MX + sx * 15.5, MY + sy * 15.5)
            d = d - cylz(M3_CLEAR / 2, DECK_Z0 - 1, DECK_Z1 + 1, MX + sx * 36.0, MY + sy * 20.0)
    d.label = "P_Motor_Bridge_Plate"
    return d


def build_stabilizer():
    """Anti-tip rail under the camera arm: flat rectangular plate, butts the bottom plate front edge."""
    s = box(-STAB_HALF_X, STAB_HALF_X, STAB_Y0, STAB_Y1, 0, STAB_T)
    s = s - cylz(M3_INSERT / 2, STAB_T - 6.5, STAB_T + 0.01, 0.0, -133.0)
    # tower cheek feet: 2 inserts each side
    for sx in (-1, 1):
        for y in (-142.0, -190.0):
            s = s - cylz(M3_INSERT / 2, STAB_T - 6.5, STAB_T + 0.01, sx * 30.0, y)
    s.label = "P_Stabilizer_Rail"
    return s


SPL_Z0 = STAB_T


def build_splice_plate(sx=1):
    """Flat central splice plate between the tower cheeks, bridging bottom plate <-> stabilizer joint."""
    s = box(-11.0, 11.0, -146.0, -100.0, SPL_Z0, SPL_Z0 + 6.0)
    for y in (-114.0, -133.0):
        s = s - cylz(M3_CLEAR / 2, SPL_Z0 - 1, SPL_Z0 + 7.0, 0.0, y)
    s.label = "P_Splice_Plate"
    return s


# ==============================================================================================
# PLATTER, PINION, PINS
# ==============================================================================================
PIN_PHASE = 189.0


def build_pinion():
    p = make_pinion(M, Z_PIN, thickness=GEAR_T, backlash=BACKLASH, hub_d=14.0, hub_h=GEAR_Z0 - HUB_Z0,
                    bore_d=5.0, flat_from_center=2.0, set_screw=False)
    p = Pos(0, 0, GEAR_T + (GEAR_Z0 - HUB_Z0)) * Rot(180, 0, 0) * p
    zc = (GEAR_Z0 - HUB_Z0) / 2.0
    p = p - teardrop_x(1.5, 0.0, 8.0, 0.0, zc)
    p = Pos(0, 0, HUB_Z0) * p
    p.label = "P_Pinion_20T"
    return p


def build_platter():
    """dia 240 flat platter disc with integral 100T internal ring-gear skirt underneath."""
    p = cylz(PLAT_R, PLAT_UNDER, PLAT_TOP)
    ring = make_internal_ring(M, Z_RING, thickness=GEAR_T + 0.01, rim_outer_r=88.0)
    p = p + Pos(0, 0, GEAR_Z0) * ring
    # shallow top recess (1.0 mm) locating the printed dia 236 calibration mat
    p = p - cylz(118.0, PLAT_TOP - 1.0, PLAT_TOP + 0.01)
    # central socket for the pilot pin (dia 8.00, 8 mm engagement)
    p = p - cylz(4.0, PLAT_UNDER - 0.01, PLAT_UNDER + 8.0)
    # shaft-tip relief above the NEMA 17 shaft
    p = p - cylz(6.0, PLAT_UNDER - 0.01, PLAT_TOP - 1.2, MX, MY)
    p.label = "P_Platter_240mm"
    return p


def build_pilot_pin():
    top = PLAT_UNDER + 8.0
    tip = BASE_T + 2.0
    p = cylz(4.0, tip, top)
    p.label = "P_Pilot_Pin"
    return p


AXLE_TIP_R = IN_CHEEK[1] - 2.5
AXLE_LEN = 18.0


def build_axle_pin():
    """dia 8.00 roller axle pin with dia 11 x 2 head, printed vertically."""
    p = cylz(AXLE_D / 2, 0, AXLE_LEN) + cylz(5.5, AXLE_LEN, AXLE_LEN + 2.0)
    p.label = "P_Roller_Axle_Pin"
    return p


def placed_axle_pin(deg):
    p = Rot(0, 90, 0) * build_axle_pin()       # +Z -> +X, head at outer end
    p = Pos(AXLE_TIP_R, 0, ROLLER_CZ) * p
    return Rot(0, 0, deg) * p


def bearing_roller(deg):
    b = cylz(11.0, -3.5, 3.5) - cylz(4.0, -4.5, 4.5)
    b = Rot(0, 90, 0) * b
    b = Pos(ROLLER_R, 0, ROLLER_CZ) * b
    return Rot(0, 0, deg) * b


def bearing_central():
    return cylz(11.0, BASE_T, BASE_T + 7.0) - cylz(4.0, BASE_T - 1, BASE_T + 8.0)


# ==============================================================================================
# CAMERA TOWER (2 cheeks + feet), ARM, CRADLE
# ==============================================================================================

PY_ = TOWER_Y
PZ = PIVOT_Z
CHEEK_Y0, CHEEK_Y1 = -236.0, -136.0
CHEEK_TOP = 182.0
FOOT_T = 6.0
ARM_H = 20.0                               # arm bar height (vertical at elevation 0)


def idx_point(el):
    a = math.radians(el)
    return (PY_ - IDX_R * math.cos(a), PZ + IDX_R * math.sin(a))


def cheek_blank(sx):
    xi, xo = CHEEK_X
    x0, x1 = (xi, xo) if sx > 0 else (-xo, -xi)
    c = box(x0, x1, CHEEK_Y0, CHEEK_Y1, STAB_T, CHEEK_TOP)
    f0, f1 = (xo - 0.01, xo + 18.0) if sx > 0 else (-xo - 18.0, -xo + 0.01)
    c = c + box(f0, f1, -200.0, CHEEK_Y1, STAB_T, STAB_T + FOOT_T)
    return c


def cheek_holes(c):
    c = c - cyl_x(M4_CLEAR / 2, -25, 25, PY_, PZ)
    for el in ELEVATIONS:
        y, z = idx_point(el)
        c = c - cyl_x(M4_CLEAR / 2, -25, 25, y, z)
    return c


def build_cheek(sx):
    c = cheek_holes(cheek_blank(sx))
    for y in (-142.0, -190.0):
        c = c - cylz(M3_CLEAR / 2, STAB_T - 1, STAB_T + FOOT_T + 1, sx * 30.0, y)
    c.label = "P_Tower_Cheek"
    return c


def at_elev(shape, el):
    """Rotate about the X pivot axis at (TOWER_Y, PIVOT_Z) so the arm rises toward +Z by elevation el."""
    return Pos(0, PY_, PZ) * Rot(-el, 0, 0) * Pos(0, -PY_, -PZ) * shape


# cradle frame (elevation 0): phone long axis horizontal (X), width vertical
BP_YF = PY_ - ARM_L            # cradle backplate front (phone-screen side) face
BP_YB = BP_YF - 5.0            # back face
BP_X = 90.0                    # backplate half width (X)
BP_Z0 = PZ + ARM_H / 2         # backplate bottom = arm top (134.0)
BP_Z1 = BP_Z0 + 80.0
LEDGE_TOP = BP_Z0 + 5.0
SLOT_Z0, SLOT_Z1 = BP_Z0 + 50.0, BP_Z0 + 58.0
SLOT_X0 = 10.0
JAW_CL = 0.3
ARM_CR_X0, ARM_CR_X1 = -45.0, 45.0     # arm widened under the cradle (cradle support plate)
ARM_SCREWS = [-32.0, 32.0]


def build_swing_arm(el=0.0, label="P_Swing_Arm"):
    """Straight rectangular arm: 24 wide bar from the clevis pivot, widening to 90 under the cradle.
    Cradle backplate is screwed to the arm's widened end from behind (2x M3x16 into inserts)."""
    z0, z1 = PZ - ARM_H / 2, PZ + ARM_H / 2
    a = box(-ARM_T / 2, ARM_T / 2, BP_YB + 30.0, PY_ + 22.0, z0, z1)
    a = a + box(ARM_CR_X0, ARM_CR_X1, BP_YB, BP_YF, z0, z1)                # widened end under cradle
    # 45 deg transitions between 24 and 90 widths (vertical faces -> printable)
    from build123d import Polygon as _P
    for sx in (-1, 1):
        pts = [(sx * ARM_T / 2, BP_YB + 30.0), (sx * ARM_CR_X1, BP_YB + 30.0), (sx * ARM_T / 2, BP_YB + 30.0 + (ARM_CR_X1 - ARM_T / 2))]
        # transition: from wide end at BP_YB+30 going toward pivot (+Y), taper to ARM_T
    trans_len = ARM_CR_X1 - ARM_T / 2
    pl = Plane(origin=(0, 0, z0), x_dir=(1, 0, 0), z_dir=(0, 0, 1))
    trap = pl * _P((ARM_CR_X0, BP_YB), (ARM_CR_X1, BP_YB), (ARM_T / 2, BP_YB + 30.0 + trans_len),
                   (-ARM_T / 2, BP_YB + 30.0 + trans_len), align=None)
    a = a + extrude(trap, amount=ARM_H)
    a = a - cyl_x(M4_CLEAR / 2, -15, 15, PY_, PZ)
    a = a - cyl_x(M4_CLEAR / 2, -15, 15, PY_ - IDX_R, PZ)
    # clearance holes for 2x M3x16 cradle screws coming up from below the arm into backplate inserts
    for x in ARM_SCREWS:
        a = a - cylz(M3_CLEAR / 2, z0 - 1, z1 + 1, x, BP_YB + 2.5)
        a = a - cylz(3.1, z0 - 0.01, z0 + 3.2, x, BP_YB + 2.5)          # head counterbore underneath
    a.label = label
    return at_elev(a, el)


def build_cradle_backplate(el=0.0):
    """Flat rectangular cradle plate (phone screen rests on it) + fixed left jaw + bottom ledge + rubber peg."""
    bp = box(-BP_X, BP_X, BP_YB, BP_YF, BP_Z0, BP_Z1)
    bp = bp + box(-BP_X, -60.0, BP_YF, BP_YF + 18.0, LEDGE_TOP, BP_Z1 - 10.0)   # fixed left jaw
    ledge = box(-BP_X, BP_X, BP_YF - 0.01, BP_YF + 18.0, BP_Z0, LEDGE_TOP)
    ledge = ledge - box(-14.0, 14.0, BP_YF + 4.0, BP_YF + 19.0, BP_Z0 - 1, LEDGE_TOP + 1)   # charging-port notch
    bp = bp + ledge
    bp = bp - box(SLOT_X0, BP_X + 1.0, BP_YB - 1, BP_YF + 1, SLOT_Z0, SLOT_Z1)   # slider slot, open at +X edge
    bp = bp + box(-84.0, -76.0, BP_YB - 5.0, BP_YF - 1.5, BP_Z1 - 0.01, BP_Z1 + 18.0)  # rubber-band peg (rearward, tall; front trimmed 1.5 so the band loop clears it)
    for x in ARM_SCREWS:                                                        # inserts in backplate bottom edge
        bp = bp - cylz(M3_INSERT / 2, BP_Z0 - 0.01, BP_Z0 + 7.0, x, BP_YB + 2.5)
    bp.label = "P_Cradle_Backplate"
    return at_elev(bp, el)


SL_W = 14.0
TONGUE_W = 12.0


def build_sliding_jaw(inner_x=39.0, el=0.0):
    """Rectangular sliding jaw + tongue through the backplate slot + rear retainer plate with rubber-band peg.
    inner_x = X of the jaw face touching the phone edge."""
    jaw = box(inner_x, inner_x + SL_W, BP_YF, BP_YF + 18.0, LEDGE_TOP, BP_Z1 - 10.0)
    # retaining lip on the camera side (holds phone against the backplate)
    jaw = jaw + box(inner_x, inner_x + 3.0, BP_YF + 13.0, BP_YF + 18.0, LEDGE_TOP + 5.0, BP_Z1 - 15.0)
    tx = inner_x + SL_W / 2
    tongue = box(tx - TONGUE_W / 2, tx + TONGUE_W / 2, BP_YB - 4.0, BP_YF + 0.01,
                 SLOT_Z0 + JAW_CL, SLOT_Z1 - JAW_CL)
    s = jaw + tongue
    ret = box(tx - 11.0, tx + 11.0, BP_YB - 9.0, BP_YB - 4.0 + 0.01, SLOT_Z0 - 8.0, BP_Z1)
    ret = ret + box(tx - 4.0, tx + 4.0, BP_YB - 9.0, BP_YB - 5.0, BP_Z1 - 0.01, BP_Z1 + 18.0)
    s = s + ret
    s.label = "P_Cradle_Sliding_Jaw"
    return at_elev(s, el)


def build_lock_knob():
    """Chunky rectangular thumb knob with a pocket for the M3 bolt head (printed flat)."""
    k = box(-12.0, 12.0, -6.0, 6.0, 0, 10.0)
    k = k - cylz(4.3 / 2, 4.5, 10.01)      # M4 clearance through
    k = k - cylz(3.8, 0.0, 4.8)            # M4 head pocket dia 7.6 from bottom
    k.label = "P_Lock_Knob"
    return k



# ==============================================================================================
# COVER, M4 HARDWARE, CRADLE SCREWS, RUBBER BAND
# ==============================================================================================
def build_electronics_cover():
    """Flat rectangular cover for the back-wall cable opening, held by 2x M3x8 into wall inserts."""
    c = box(-45.0, 45.0, BASE_HALF, BASE_HALF + 4.0, 14.0, 46.0)
    for sx in (-1, 1):
        c = c - cyl_y(M3_CLEAR / 2, BASE_HALF - 1, BASE_HALF + 5, sx * 38.0, 30.0)
    c.label = "P_Electronics_Cover"
    return c


def m4_bolt_x(x_head_outer, L, name):
    """M4 SHCS along X: head outer face at x_head_outer, head 4 mm, shank of length L toward -X."""
    s = cyl_x(2.0, x_head_outer - 4.0 - L, x_head_outer - 4.0) + cyl_x(3.5, x_head_outer - 4.0, x_head_outer)
    s.label = name
    return s


def m4_nut_x(x0, name):
    n = Pos(x0, 0, 0) * Rot(0, 90, 0) * Cylinder(7.0 / 2 / math.cos(math.radians(30)), 3.2, align=CMIN)
    n = n - cyl_x(2.0, x0 - 0.1, x0 + 3.3)
    n.label = name
    return n


CHEEK_OUT = CHEEK_X[1]


def pivot_hardware():
    """M4x50 pivot bolt (head outside the +X cheek) + M4 nut outside the -X cheek. Clevis span 38 mm."""
    xo = CHEEK_OUT
    b = Pos(0, PY_, PZ) * m4_bolt_x(xo + 4.0, 50.0, "H_M4x50_Pivot_Bolt")
    n = Pos(0, PY_, PZ) * m4_nut_x(-(xo + 3.2), "H_M4_Pivot_Nut")
    return [b, n]


def lock_hardware(el):
    """Removable M4x50 index bolt, printed knob pressed/glued on its head, M4 nut on the far cheek."""
    y, z = idx_point(el)
    xo = CHEEK_OUT
    head_outer = xo + 12.0
    out = [Pos(0, y, z) * m4_bolt_x(head_outer, 50.0, "H_M4x50_Index_Lock_Bolt")]
    k = Pos(head_outer, y, z) * (Rot(0, -90, 0) * build_lock_knob())
    k.label = "P_Lock_Knob"
    out.append(k)
    out.append(Pos(0, y, z) * m4_nut_x(-(xo + 3.2), "H_M4_Index_Nut"))
    return out


def cradle_hardware(el):
    """2x M3x30 up through the arm end into inserts in the cradle backplate bottom edge."""
    out_b, out_i = [], []
    z0 = PZ - ARM_H / 2
    for x in ARM_SCREWS:
        s = cylz(1.5, z0 - 3.0, z0 - 3.0 + 30.0, x, BP_YB + 2.5) + cylz(2.75, z0 - 3.0 - 3.0, z0 - 3.0, x, BP_YB + 2.5)
        out_b.append(lbl(at_elev(s, el), f"H_M3x30_Cradle_{x:.0f}"))
        i = cylz(2.1, BP_Z0, BP_Z0 + 6.0, x, BP_YB + 2.5) - cylz(1.65, BP_Z0 - 0.1, BP_Z0 + 6.1, x, BP_YB + 2.5)
        out_i.append(lbl(at_elev(i, el), f"I_M3_Cradle_{x:.0f}"))
    return out_b, out_i


def rubber_band(el, phone_w=78.0):
    """Standard #33 rubber band looped around the backplate peg and the sliding-jaw retainer peg,
    lying flat just above the cradle top, entirely behind the backplate front face (clear of the phone)."""
    tx = phone_w / 2 + SL_W / 2
    p1 = (-80.0, BP_YB - 2.5)
    p2 = (tx, BP_YB - 7.0)
    z0 = BP_Z1 + 9.0
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    L = math.hypot(dx, dy)
    ang = math.degrees(math.atan2(dy, dx))
    r = 8.5
    outer = box(0, L, -r, r, z0, z0 + 3.0) + cylz(r, z0, z0 + 3.0, 0, 0) + cylz(r, z0, z0 + 3.0, L, 0)
    inner = box(0, L, -r + 1.2, r - 1.2, z0 - 1, z0 + 4) + cylz(r - 1.2, z0 - 1, z0 + 4, 0, 0) \
        + cylz(r - 1.2, z0 - 1, z0 + 4, L, 0)
    band = outer - inner
    band = Pos(p1[0], p1[1], 0) * (Rot(0, 0, ang) * band)
    band.label = "R_Rubber_Band"
    return at_elev(band, el)


def phone_envelope(el, phone_w=78.0, phone_l=160.0, phone_t=13.0):
    ph = box(-phone_w / 2, phone_w / 2, BP_YF, BP_YF + phone_t, LEDGE_TOP, LEDGE_TOP + phone_l)
    ph.label = "X_Phone"
    return at_elev(ph, el)


def shcs_z(L, name):
    """M3 socket head screw pointing DOWN from z=0 (head on top)."""
    s = cylz(1.5, -L, 0) + cylz(2.75, 0, 3.0)
    s.label = name
    return s


def insert_z(x, y, ztop, name):
    i = cylz(2.1, ztop - 6.0, ztop, x, y) - cylz(1.65, ztop - 6.1, ztop + 0.1, x, y)
    i.label = name
    return i


def nut_x(x0, name, af=5.5, t=2.4):
    n = Pos(x0, 0, 0) * Rot(0, 90, 0) * Cylinder(af / 2 / math.cos(math.radians(30)), t, align=CMIN)
    n = n - cyl_x(1.5, x0 - 0.1, x0 + t + 0.1)
    n.label = name
    return n


def bolt_x(x_head_top, L, name):
    """M3 SHCS along +X: head outer face at x_head_top, shank toward -X."""
    s = cyl_x(1.5, x_head_top - 3.0 - L, x_head_top - 3.0) + cyl_x(2.75, x_head_top - 3.0, x_head_top)
    s.label = name
    return s


def hw_nema17():
    body = box(MX - 21.15, MX + 21.15, MY - 21.15, MY + 21.15, DECK_Z0 - MOTOR_LEN, DECK_Z0)
    boss = cylz(11.0, DECK_Z0, DECK_Z0 + 2.0, MX, MY)
    shaft = cylz(2.5, DECK_Z0 + 2.0, DECK_Z0 + 24.0, MX, MY)
    # D-flat: pinion bore flat is on local +X; pinion is rotated by PIN_PHASE+90 -> flat faces that direction
    cut = Pos(MX + 2.0, MY, DECK_Z0 + 2.0) * Box(3.0, 8.0, 24.0, align=(Align.MIN, Align.CENTER, Align.MIN))
    cut = Pos(MX, MY, 0) * Rot(0, 0, PIN_PHASE + 90.0) * Pos(-MX, -MY, 0) * cut
    shaft = shaft - cut
    # M3 tap holes in the motor face
    for sx in (-1, 1):
        for sy in (-1, 1):
            body = body - cylz(1.6, DECK_Z0 - 5.0, DECK_Z0 + 0.01, MX + sx * 15.5, MY + sy * 15.5)
    return body + boss + shaft


def lbl(s, n):
    s.label = n
    return s


def assemble(el=35.0, phone_w=78.0, with_phone=False):
    printed = []
    printed.append(lbl(build_bottom_plate(), "P_Base_Bottom_Plate"))
    printed.append(lbl(build_wall_side(1), "P_Wall_Side_R"))
    printed.append(lbl(build_wall_side(-1), "P_Wall_Side_L"))
    back = build_wall_back()
    for sx in (-1, 1):
        back = back - cyl_y(M3_INSERT / 2, BASE_HALF - 6.5, BASE_HALF + 0.01, sx * 38.0, 30.0)
    printed.append(lbl(back, "P_Wall_Back"))
    printed.append(build_electronics_cover())
    printed.append(lbl(build_motor_post(1), "P_Motor_Post_R"))
    printed.append(lbl(build_motor_post(-1), "P_Motor_Post_L"))
    printed.append(build_motor_bridge())
    printed.append(build_stabilizer())
    printed.append(lbl(build_splice_plate(), "P_Splice_Plate"))
    printed.append(build_platter())
    printed.append(lbl(Pos(MX, MY, 0) * Rot(0, 0, PIN_PHASE + 90.0) * build_pinion(), "P_Pinion_20T"))
    printed.append(build_pilot_pin())
    for a in ROLLER_ANGLES:
        printed.append(lbl(placed_axle_pin(a), f"P_Roller_Axle_Pin_{int(a)}"))
    printed.append(lbl(build_cheek(1), "P_Tower_Cheek_R"))
    printed.append(lbl(build_cheek(-1), "P_Tower_Cheek_L"))
    printed.append(build_swing_arm(el))
    printed.append(build_cradle_backplate(el))
    printed.append(build_sliding_jaw(phone_w / 2, el))
    lock = lock_hardware(el)
    printed += [q for q in lock if q.label == "P_Lock_Knob"]

    bearings = [lbl(bearing_roller(a), f"B_608ZZ_Roller_{int(a)}") for a in ROLLER_ANGLES]
    bearings.append(lbl(bearing_central(), "B_608ZZ_Central_Pilot"))

    elec = [lbl(hw_nema17(), "E_NEMA17_Motor"),
            lbl(box(-104.0, -52.0, -30.0, -1.5, BASE_T, BASE_T + 13.0), "E_ESP32_DevKit_V1"),
            lbl(box(52.0, 72.0, -30.0, -15.0, BASE_T, BASE_T + 10.0), "E_A4988_Driver"),
            lbl(box(50.0, 93.0, 0.0, 21.0, BASE_T, BASE_T + 12.0), "E_LM2596_Buck")]

    bolts, inserts = [], []

    def down_screw(x, y, ztop, L, name):
        bolts.append(lbl(Pos(x, y, ztop) * shcs_z(L, name), name))

    for (x, y) in wall_screw_pts():
        down_screw(x, y, BASE_T + 6.0, 10.0, f"H_M3x10_Wall_{x:.0f}_{y:.0f}")
        inserts.append(insert_z(x, y, BASE_T, f"I_M3_Wall_{x:.0f}_{y:.0f}"))
    for sx in (-1, 1):
        for y in (MY - 20.0, MY + 20.0):
            down_screw(sx * 27.0, y, BASE_T + 6.0, 10.0, f"H_M3x10_Post_{sx}_{y:.0f}")
            inserts.append(insert_z(sx * 27.0, y, BASE_T, f"I_M3_Post_{sx}_{y:.0f}"))
            down_screw(sx * 36.0, y, DECK_Z1, 10.0, f"H_M3x10_Bridge_{sx}_{y:.0f}")
            inserts.append(insert_z(sx * 36.0, y, DECK_Z0, f"I_M3_Bridge_{sx}_{y:.0f}"))
        for sy in (-1, 1):
            down_screw(MX + sx * 15.5, MY + sy * 15.5, DECK_Z1, 8.0, f"H_M3x8_Motor_{sx}_{sy}")
        # cover screws along -Y into back wall inserts
        cs = Pos(sx * 38.0, BASE_HALF + 4.0 + 3.0, 30.0) * Rot(-90, 0, 0) * shcs_z(8.0, "c")
        bolts.append(lbl(cs, f"H_M3x8_Cover_{sx}"))
        ins = cyl_y(2.1, BASE_HALF - 6.0, BASE_HALF, sx * 38.0, 30.0) - cyl_y(1.65, BASE_HALF - 6.1, BASE_HALF + 0.1, sx * 38.0, 30.0)
        inserts.append(lbl(ins, f"I_M3_Cover_{sx}"))
    for y, zt in ((-114.0, BASE_T), (-133.0, STAB_T)):
        down_screw(0.0, y, SPL_Z0 + 6.0, 12.0, f"H_M3x12_Splice_{y:.0f}")
        inserts.append(insert_z(0.0, y, zt, f"I_M3_Splice_{y:.0f}"))
    for sx in (-1, 1):
        for y in (-142.0, -190.0):
            down_screw(sx * 30.0, y, STAB_T + FOOT_T, 12.0, f"H_M3x12_CheekFoot_{sx}_{y:.0f}")
            inserts.append(insert_z(sx * 30.0, y, STAB_T, f"I_M3_CheekFoot_{sx}_{y:.0f}"))
    bolts += pivot_hardware()
    bolts += [q for q in lock if q.label != "P_Lock_Knob"]
    cb, ci = cradle_hardware(el)
    bolts += cb
    inserts += ci
    ss = cyl_x(1.5, 2.0, 7.0, 0.0, HUB_Z0 + (GEAR_Z0 - HUB_Z0) / 2.0)
    # pinion grub screw along the shaft flat direction
    ss = Pos(MX, MY, 0) * Rot(0, 0, PIN_PHASE + 90.0) * ss
    bolts.append(lbl(ss, "H_M3x6_Pinion_Set_Screw"))
    groups = {"Printed Parts": printed, "Electronics": elec, "Bearings": bearings,
              "Bolts-Nuts-Washers": bolts, "Heat Inserts": inserts,
              "Rubber Bands": [rubber_band(el, phone_w)]}
    if with_phone:
        groups["Reference"] = [phone_envelope(el, phone_w)]
    return groups


def inter_vol(a, b):
    try:
        i = a & b
        return float(i.volume) if i is not None else 0.0
    except Exception as e:
        return -1.0


def audit(groups):
    items = [(p.label, p) for lst in groups.values() for p in lst]
    out = []
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            (n1, p1), (n2, p2) = items[i], items[j]
            b1, b2 = p1.bounding_box(), p2.bounding_box()
            if (b1.max.X < b2.min.X or b2.max.X < b1.min.X or b1.max.Y < b2.min.Y or b2.max.Y < b1.min.Y
                    or b1.max.Z < b2.min.Z or b2.max.Z < b1.min.Z):
                continue
            out.append((n1, n2, round(inter_vol(p1, p2), 4)))
    return out
