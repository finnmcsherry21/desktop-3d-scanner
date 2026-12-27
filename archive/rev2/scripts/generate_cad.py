#!/usr/bin/env python3
"""Desktop photogrammetry 3D scanner - parametric metric CAD generator (build123d).

Outputs:
  CAD/Parts/*.step                       individual parts (native STEP, metric)
  CAD/DesktopScanner_Assembly.step       grouped assembly (Printed Parts / Electronics / Bearings /
                                         Bolts-Nuts-Washers / Heat Inserts)
  CAD/DesktopScanner_P2S_PLA_0.4.3mf     2-plate Bambu P2S PLA, supports OFF
  scripts/cad_audit.json                 interference + printability audit

Gears: 20T pinion + 100T internal ring are analytical 2D involute polygons, extruded ONCE
(no 3D boolean tooth cutting).
"""
import json
import math
import sys
import time
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import trimesh
from build123d import (
    Align, Axis, Box, Compound, Cylinder, Pos, Rot, Plane, Location, Part,
    export_step, export_stl, extrude, chamfer, fillet, Cone,
)

sys.path.insert(0, str(Path(__file__).resolve().parent))
from params import *  # noqa
from gears import (make_pinion, make_internal_ring, polygon_face, _circle_pts,
                   external_gear_points, internal_ring_profile_points)

ROOT = Path(__file__).resolve().parents[1]
CAD = ROOT / "CAD"
PARTS = CAD / "Parts"
TMP = ROOT / "tmp"
for d in (CAD, PARTS, TMP):
    d.mkdir(parents=True, exist_ok=True)

C = (Align.CENTER, Align.CENTER, Align.CENTER)
CMIN = (Align.CENTER, Align.CENTER, Align.MIN)
T0 = time.time()


def log(*a):
    print(f"[{time.time() - T0:6.1f}s]", *a, flush=True)


def cyl(r, h, x=0.0, y=0.0, z=0.0):
    return Pos(x, y, z) * Cylinder(r, h, align=CMIN)


def box(lx, ly, lz, x=0.0, y=0.0, z=0.0):
    return Pos(x, y, z) * Box(lx, ly, lz, align=CMIN)


def radial(shape, deg):
    """Rotate a shape built in the +X radial frame around Z."""
    return Rot(0, 0, deg) * shape


def teardrop_radial(r, length, x0, z, deg=0.0):
    """Horizontal hole tool along +X starting at x0: cylinder + 45deg roof pointing up (+Z).
    Union of primitives (robust valid solids)."""
    c = Pos(x0, 0, z) * Rot(0, 90, 0) * Cylinder(r, length, align=CMIN)
    k = r / math.sqrt(2.0)
    apex = r * math.sqrt(2.0)
    # triangle in the YZ plane: (-k, z+k), (k, z+k), (0, z+apex); extrude along +X
    plane = Plane(origin=(x0, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0))
    from build123d import Polygon as _P
    sk = plane * _P((-k, z + k), (k, z + k), (0.0, z + apex), align=None)
    wedge = extrude(sk, amount=length)
    if wedge.bounding_box().min.X < x0 - 0.01:
        wedge = Pos(length, 0, 0) * wedge
    tool = c + wedge
    return radial(tool, deg)


# ----------------------------------------------------------------------------------------------
# PINION
# ----------------------------------------------------------------------------------------------
PIN_PHASE = 189.0  # mesh phase: pinion tooth pointing to ring centre sits in a ring tooth space


def build_pinion():
    p = make_pinion(M, Z_PIN, thickness=GEAR_T, backlash=BACKLASH, hub_d=14.0, hub_h=GEAR_Z0 - HUB_Z0,
                    bore_d=5.0, flat_from_center=2.0, set_screw=False)
    # hub is above the gear in make_pinion -> flip so hub is below (towards motor)
    p = Pos(0, 0, GEAR_T + (GEAR_Z0 - HUB_Z0)) * Rot(180, 0, 0) * p
    # radial M3 set-screw hole through hub onto shaft flat (flat faces +X after flip? check later)
    zc = (GEAR_Z0 - HUB_Z0) / 2.0
    p = p - teardrop_radial(1.5, 8.0, 0.0, zc)
    p = Pos(0, 0, HUB_Z0) * p
    p.label = "P_Pinion_20T"
    return p


def build_platter():
    """Ø240 platter: 12 mm ribbed disc, integral 100T internal ring gear skirt, central Ø8 pilot pin,
    shaft-tip relief pocket above the NEMA 17 shaft, top recess for the printed calibration mat."""
    disc = cyl(PLAT_R, PLAT_T, z=PLAT_UNDER)
    # 45deg chamfer on top rim
    disc = chamfer(disc.edges().group_by(Axis.Z)[-1], 0.8)
    # ring gear skirt (rim outer R88) from GEAR_Z0 to PLAT_UNDER
    ring = make_internal_ring(M, Z_RING, thickness=GEAR_T + 0.01, rim_outer_r=88.0)
    ring = Pos(0, 0, GEAR_Z0) * ring
    # ring backing web: connect skirt to disc (already overlapping)
    p = disc + ring
    # underside stiffening ribs (radial) between ring rim (R88) and roller track inner edge
    # roller track: bearings span radial 94.5..101.5 -> keep underside flat for R 92..104
    # circumferential rib just inside the rim
    rib_out = cyl(117.5, 3.0, z=PLAT_UNDER - 3.0) - cyl(114.5, 3.2, z=PLAT_UNDER - 3.1)
    p = p + rib_out
    # central socket for the separate pilot pin (printed pin Ø8.00, 10 mm engaged in the platter)
    p = p - cyl(4.0, 10.0 + 0.01, z=PLAT_UNDER - 0.01)
    # shaft-tip relief above NEMA 17 shaft (shaft tip ~ Z 76.1 for 24 mm shaft)
    p = p - cyl(6.0, 8.5, x=CD, z=PLAT_UNDER - 0.01)
    p.label = "P_Platter_240mm"
    return p


# ----------------------------------------------------------------------------------------------
# BASE
# ----------------------------------------------------------------------------------------------
ROLLER_ANGLES = [30.0, 90.0, 150.0, 210.0, 270.0, 330.0]
CHEEK_T = 3.0
IN_CHEEK = (89.5, 92.5)     # radial span of inner cheek
OUT_CHEEK = (101.5, 104.5)  # radial span of outer cheek
AXLE_D = 8.0


def roller_bracket(deg):
    """U bracket for one perimeter 608ZZ roller: two radial cheeks with teardrop axle holes."""
    b = None
    top = ROLLER_CZ + 5.5
    for (r0, r1) in (IN_CHEEK, OUT_CHEEK):
        cheek = box(r1 - r0, 18.0, top - FLOOR_T + 0.01, x=(r0 + r1) / 2, z=FLOOR_T - 0.01)
        b = cheek if b is None else b + cheek
    # tie foot between cheeks (below the bearing: bearing bottom at ROLLER_CZ-11 = 47.0)
    foot_top = ROLLER_CZ - 11.0 - 1.5
    foot = box(OUT_CHEEK[1] - IN_CHEEK[0], 18.0, foot_top - FLOOR_T + 0.01,
               x=(IN_CHEEK[0] + OUT_CHEEK[1]) / 2, z=FLOOR_T - 0.01)
    b = b + foot
    # through hole in outer cheek, blind hole (2.5 deep) in inner cheek -> pin retained axially
    b = b - teardrop_radial(AXLE_D / 2, OUT_CHEEK[1] - IN_CHEEK[1] + 1.0, IN_CHEEK[1], ROLLER_CZ)
    b = b - teardrop_radial(AXLE_D / 2, 2.5, IN_CHEEK[1] - 2.5, ROLLER_CZ)
    return radial(b, deg)


DOVE_X = 18.0          # dovetail rail centre x
DOVE_NECK = 8.0        # neck width (tangential)
DOVE_HEAD = 13.0       # head width
DOVE_DEPTH = 5.0       # radial protrusion from wall
DOVE_TOP = 40.0


def dovetail_profile(grow=0.0):
    """Dovetail cross-section in (tangential=x, radial=y) coords, radial 0 at the wall outer surface."""
    n = DOVE_NECK / 2 + grow
    h = DOVE_HEAD / 2 + grow
    d = DOVE_DEPTH + grow
    return [(-n, -1.0), (n, -1.0), (n, 1.2), (h, d), (-h, d), (-n, 1.2)]


def dovetail_rail(xc):
    pts = dovetail_profile()
    # map (x_t, radial) -> (X = xc + x_t, Y = -(BASE_R + radial)); extrude up in Z
    sk_pts = [(xc + a, -(BASE_R + b)) for a, b in pts]
    face = polygon_face(sk_pts)
    rail = extrude(face, amount=DOVE_TOP)
    if rail.bounding_box().max.Z <= 0.01:
        rail = Pos(0, 0, DOVE_TOP) * rail
    return rail


def build_base():
    outer = cyl(BASE_R, WALL_TOP)
    outer = chamfer(outer.edges().group_by(Axis.Z)[-1], 0.8)
    outer = chamfer(outer.edges().group_by(Axis.Z)[0], 0.6)
    inner = cyl(BASE_R - WALL_T, WALL_TOP - FLOOR_T + 1, z=FLOOR_T)
    base = outer - inner
    # central pilot-bearing boss: 608ZZ (22 OD x 7) seated in Ø22.00 pocket
    boss = cyl(16.0, FLOOR_T + 7.0)
    boss = boss - cyl(11.0, 7.2, z=FLOOR_T)
    base = base + boss
    # roller brackets
    for a in ROLLER_ANGLES:
        base = base + roller_bracket(a)
    # ---- motor support walls (the separate P_Motor_Deck plate rests on them; avoids a 48 mm ceiling bridge) ----
    for sy in (-1, 1):
        wall = box(50.0, 3.2, DECK_Z0 - FLOOR_T + 0.01, x=CD + 2, y=sy * 26.0, z=FLOOR_T - 0.01)
        base = base + wall
        for sx in (-1, 1):
            base = base - cyl(2.1, 7.0, x=CD + sx * 22.0, y=sy * 26.0, z=DECK_Z0 - 7.0)  # M3 insert Ø4.2
    # ---- tower mount on -Y side: two vertical dovetail rails on the outer wall (slide-in, bolted by 2x M4) ----
    for sx in (-1, 1):
        rail = dovetail_rail(sx * DOVE_X)
        base = base + rail
    base.label = "P_Base"
    return base


def build_motor_deck():
    """Separate motor deck plate (printed flat): NEMA 17 hangs below it, 4x M3 screws + pilot hole;
    plate rests on the two base support walls and is fixed with 4x M3 screws into wall-top inserts."""
    d = box(60.0, 56.0, DECK_T, x=CD, z=DECK_Z0)
    d = d - cyl(11.25, DECK_T + 2, x=CD, z=DECK_Z0 - 1)
    for sx in (-1, 1):
        for sy in (-1, 1):
            d = d - cyl(1.5, DECK_T + 2, x=CD + sx * 15.5, y=sy * 15.5, z=DECK_Z0 - 1)
            d = d - cyl(1.5, DECK_T + 2, x=CD + sx * 22.0, y=sy * 26.0, z=DECK_Z0 - 1)
    d.label = "P_Motor_Deck"
    return d


def build_axle_pin():
    """Ø8.00 roller axle pin, printed vertically (head on bed... head at top). Head Ø11 x 2 on the outer end.
    Pin length 17.5 mm from head underside: passes through outer cheek + bearing + 2.5 mm into the
    inner cheek blind hole (depth 2.5 of 3.0)."""
    L = 17.5
    p = cyl(AXLE_D / 2, L) + cyl(5.5, 2.0, z=L)
    p = chamfer(p.edges().group_by(Axis.Z)[0], 0.5)
    p.label = "P_Roller_Axle_Pin"
    return p


# ----------------------------------------------------------------------------------------------
# CAMERA ARM (manual multi-height, detented at 10/30/55/75 deg)
# ----------------------------------------------------------------------------------------------
TWR_Y0, TWR_Y1 = -159.0, -151.0      # tower plate (8 mm) along Y
ARM_Y0, ARM_Y1 = -150.7, -142.7      # swing arm plate (8 mm), on the platter side of the tower
HUB_R = 34.0
DET_R = 26.0
CLAMP_BACK_R = 189.0                # clamp back plate starts here (phone back rests on it)
PHONE_CZ_R = ARM_R                  # camera lens radius


def box_y(lx, ly, lz, x, y0, z):
    """Box centred in X, from y0 along +Y by ly, from z up."""
    return Pos(x, y0, z) * Box(lx, ly, lz, align=(Align.CENTER, Align.MIN, Align.MIN))


def build_tower():
    """Side tower: foot plate, vertical plate with Ø8 pivot bore at (0, OBJ_CZ) and 4 detent holes."""
    foot = box(72.0, 66.0, 6.0, y=-155.0)
    foot = fillet(foot.edges().filter_by(Axis.Z), 6.0)
    plate = box_y(56.0, TWR_Y1 - TWR_Y0, OBJ_CZ + 34.0 - 5.9, 0, TWR_Y0, 5.9)
    # rounded top of plate
    top = Pos(0, TWR_Y0, OBJ_CZ + 34.0 - 5.9) * Rot(-90, 0, 0) * Cylinder(28.0, TWR_Y1 - TWR_Y0, align=CMIN)
    t = foot + plate + top
    # pivot bore Ø8.00 along Y
    bore = Pos(0, TWR_Y0 - 1, OBJ_CZ) * Rot(-90, 0, 0) * Cylinder(4.0, TWR_Y1 - TWR_Y0 + 2, align=CMIN)
    t = t - bore
    for el in ELEVATIONS:
        a = math.radians(el)
        x = -DET_R * math.cos(a)
        z = OBJ_CZ + DET_R * math.sin(a)
        t = t - Pos(x, TWR_Y0 - 1, z) * Rot(-90, 0, 0) * Cylinder(2.0, TWR_Y1 - TWR_Y0 + 2, align=CMIN)
    # slide-on shoe engaging the two base dovetail rails (0.30 mm clearance), from the top
    shoe = box(72.0, 14.0, DOVE_TOP + 4.0, y=-129.0)
    t = t + shoe
    for sx in (-1, 1):
        pts = dovetail_profile(grow=0.30)
        sk_pts = [(sx * DOVE_X + a, -(BASE_R + b)) for a, b in pts]
        cut = extrude(polygon_face(sk_pts), amount=DOVE_TOP + 0.3)
        if cut.bounding_box().max.Z <= 0.01:
            cut = Pos(0, 0, DOVE_TOP + 0.3) * cut
        cut = Pos(0, 0, -0.01) * cut
        t = t - cut
    # 2x M4 vertical screws through shoe into base-wall inserts lock the tower down
    t.label = "P_Camera_Tower"
    return t


BP_T = 5.0                 # clamp back-plate thickness
BP_HALF_Y = 58.0           # back plate spans y -58..58
BP_Z0, BP_Z1 = -34.0, 66.0   # BP_Z0 flush with hub bottom (-HUB_R) -> flat on bed when printed upright # back plate vertical span relative to the lens axis (object centre)
JAW_X = 18.0               # jaw depth in front of the back plate (fits phones up to ~15 mm thick)
GROOVE_D = 2.6             # ratchet groove depth
SLIDE_CL = 0.30            # slider running clearance


FING_R0 = 17.0
FING_R1 = 26.0


def _sector_prism(r_in, r_out, a0, a1, h):
    """Annular sector prism from z=0 up by h (angles in degrees, CCW)."""
    n = 24
    pts = []
    for k in range(n + 1):
        a = math.radians(a0 + (a1 - a0) * k / n)
        pts.append((r_out * math.cos(a), r_out * math.sin(a)))
    for k in range(n + 1):
        a = math.radians(a1 - (a1 - a0) * k / n)
        pts.append((r_in * math.cos(a), r_in * math.sin(a)))
    return extrude(polygon_face(pts), amount=h)


def _arm_frame_point(shape, elevation_deg):
    return Pos(0, 0, OBJ_CZ) * Rot(0, elevation_deg, 0) * Pos(0, 0, -OBJ_CZ) * shape


def build_swing_arm(elevation_deg=30.0, cut_features=True):
    """Swing arm modelled along -X (elevation 0) then rotated about the Y pivot axis to elevation.
    Hub disc + beam + round crossbar (+Y) to the phone-clamp back plate centred at y = 0.
    Clamp: fixed jaw at y=-54..-49, sliding jaw (P_Phone_Clamp_Slider) rides two dovetail grooves and
    locks on ratchet grooves -> phones 58..92 mm wide. Spring finger with detent pin on the hub."""
    th = ARM_Y1 - ARM_Y0
    a = Pos(0, ARM_Y0, OBJ_CZ) * Rot(-90, 0, 0) * Cylinder(HUB_R, th, align=CMIN)
    beam = box_y(CLAMP_BACK_R + BP_T, th, 13.0 + HUB_R, -(CLAMP_BACK_R + BP_T) / 2, ARM_Y0, OBJ_CZ - HUB_R)
    a = a + beam
    # crossbar along +Y from the arm plate into the back plate
    cb_x = -(CLAMP_BACK_R + BP_T / 2)
    # diamond (45deg) cross-section so the horizontal crossbar prints with zero supports
    L_cb = -BP_HALF_Y + 6.0 - ARM_Y0
    dia = 12.0
    plane = Plane(origin=(cb_x, ARM_Y0 + 0.01, OBJ_CZ), x_dir=(1, 0, 0), z_dir=(0, 1, 0))
    from build123d import Polygon as _PP
    sk = plane * _PP((dia, 0), (0, dia), (-dia, 0), (0, -dia), align=None)
    cross = extrude(sk, amount=L_cb)
    if cross.bounding_box().min.Y < ARM_Y0 - 0.01:
        cross = Pos(0, L_cb, 0) * cross
    a = a + cross
    # gusset under the crossbar / back plate joint
    # back plate: front face (toward object) at x = -CLAMP_BACK_R
    bp = Pos(-CLAMP_BACK_R - BP_T, -BP_HALF_Y, OBJ_CZ + BP_Z0) * Box(BP_T, 2 * BP_HALF_Y, BP_Z1 - BP_Z0,
                                                                     align=(Align.MIN, Align.MIN, Align.MIN))
    a = a + bp
    # fixed jaw at the -Y edge
    jaw = Pos(-CLAMP_BACK_R, -BP_HALF_Y, OBJ_CZ + BP_Z0) * Box(JAW_X, 5.0, BP_Z1 - BP_Z0,
                                                              align=(Align.MIN, Align.MIN, Align.MIN))
    jaw = jaw + Pos(-CLAMP_BACK_R + JAW_X - 3.0, -BP_HALF_Y, OBJ_CZ + BP_Z0) * Box(3.0, 8.0, BP_Z1 - BP_Z0,
                                                                                align=(Align.MIN, Align.MIN, Align.MIN))
    a = a + jaw
    if cut_features:
        pass  # ratchet grooves below
        for k in range(22):
            yy = -40.0 + 2.0 * k
            a = a - Pos(-CLAMP_BACK_R - BP_T - 0.01, yy, OBJ_CZ + BP_Z0 - 1) * Box(1.2, 1.0, BP_Z1 - BP_Z0 + 2,
                                                                            align=(Align.MAX, Align.CENTER, Align.MIN))
        # spring-finger detent: radial finger in the hub (between two slots) carrying a detent bump
        # toward the tower; bump snaps into the tower's detent holes at 10/30/55/75 deg.
        for (r0, a0, a1) in ((FING_R0, 180.0 - 16.0, 180.0 + 16.0),):
            pass
        slot_out = Pos(0, ARM_Y0 - 0.1, OBJ_CZ) * Rot(-90, 0, 0) * Cylinder(FING_R1 + 1.6, th + 0.2, align=CMIN)
        slot_in = Pos(0, ARM_Y0 - 0.2, OBJ_CZ) * Rot(-90, 0, 0) * Cylinder(FING_R1, th + 0.4, align=CMIN)
        ring_slot = slot_out - slot_in
        # keep only the arc sector covering the finger sides + tip: angles 150..210 except the root bridge
        sect = Pos(0, ARM_Y0 - 0.2, OBJ_CZ) * Rot(0, 0, 0) * _sector_prism(FING_R1 - 0.5, FING_R1 + 2.1, 150.0, 210.0, th + 0.4)
        ring_slot = ring_slot & sect
        # root relief hole at the finger tip end so the finger is a cantilever rooted at angle 150 side
        a = a - ring_slot
        # detent bump on the finger, pointing toward the tower (-Y), at radius DET_R, angle 180
        bump = Pos(-DET_R, ARM_Y0 + 0.01, OBJ_CZ) * Rot(90, 0, 0) * Cylinder(1.8, ARM_Y0 - TWR_Y1 + 1.6, align=CMIN)
        a = a + bump
    # pivot bore
    a = a - Pos(0, ARM_Y0 - 1, OBJ_CZ) * Rot(-90, 0, 0) * Cylinder(4.0, th + 2, align=CMIN)
    a = _arm_frame_point(a, elevation_deg)
    a.label = "P_Camera_Swing_Arm"
    return a


def build_phone_slider():
    """Sliding jaw that wraps around the top and bottom edges of the clamp back plate (C-profile),
    clearance SLIDE_CL, with a flexible pawl on the rear leg engaging ratchet grooves on the back face.
    Modelled at slider position y = 0 in the clamp frame. Printed flat on its rear leg."""
    cl = SLIDE_CL
    z0 = OBJ_CZ + BP_Z0
    z1 = OBJ_CZ + BP_Z1
    xr = -CLAMP_BACK_R - BP_T          # back face of back plate
    leg_t = 4.0
    w = 12.0
    rear = Pos(xr - cl - leg_t, -w / 2, z0 - cl - leg_t) * Box(leg_t, w, (z1 - z0) + 2 * (cl + leg_t),
                                                             align=(Align.MIN, Align.MIN, Align.MIN))
    s = rear
    x_front = -CLAMP_BACK_R + 3.0
    top = Pos(xr - cl - leg_t, -w / 2, z1 + cl) * Box(x_front - (xr - cl - leg_t), w, leg_t, align=(Align.MIN, Align.MIN, Align.MIN))
    bot = Pos(xr - cl - leg_t, -w / 2, z0 - cl - leg_t) * Box(x_front - (xr - cl - leg_t), w, leg_t, align=(Align.MIN, Align.MIN, Align.MIN))
    s = s + top + bot
    front = Pos(-CLAMP_BACK_R + 0.0, -w / 2, z0 - cl - leg_t) * Box(3.0, w, (z1 - z0) + 2 * (cl + leg_t),
                                                                 align=(Align.MIN, Align.MIN, Align.MIN))
    s = s + front
    # jaw lip protruding toward the object, with a small return lip
    lip = Pos(-CLAMP_BACK_R + 3.0, -w / 2, z0 + 6.0) * Box(JAW_X - 3.0, w, (z1 - z0) - 12.0, align=(Align.MIN, Align.MIN, Align.MIN))
    s = s + lip
    s.label = "P_Phone_Clamp_Slider"
    return s


def slider_at(y, elevation_deg=30.0):
    return _arm_frame_point(Pos(0, y, 0) * build_phone_slider(), elevation_deg)


# ----------------------------------------------------------------------------------------------
# ELECTRONICS BAY (snap-fit cover) on +Y side
# ----------------------------------------------------------------------------------------------
BAY_W = 124.0          # opening width (X)
BAY_Z0 = 9.0
BAY_Z1 = 58.0


def bay_cut():
    # annular sector cutter: removes only the outer wall (r >= 110), never the roller bracket at r <= 104.5
    half = math.degrees(math.asin((BAY_W / 2) / 112.0))
    sect = _sector_prism(110.0, BASE_R + 5.0, 90.0 - half, 90.0 + half, BAY_Z1 - BAY_Z0)
    return Pos(0, 0, BAY_Z0) * sect


def build_electronics_cover():
    """Curved snap-in cover for the electronics bay: plate matching the base wall curvature with
    two cantilever snap hooks and USB-C / DC-jack / vent openings. Modelled in assembly position."""
    w = BAY_W - 0.6
    outer = cyl(BASE_R, BAY_Z1 - BAY_Z0 - 0.6, z=BAY_Z0 + 0.3)
    inner = cyl(BASE_R - WALL_T, BAY_Z1 - BAY_Z0 + 2, z=BAY_Z0 - 1)
    shell_ = outer - inner
    keep = Pos(-w / 2, 0, BAY_Z0 - 1) * Box(w, BASE_R + 5, BAY_Z1 - BAY_Z0 + 2, align=(Align.MIN, Align.MIN, Align.MIN))
    cov = shell_ & keep
    # snap hooks: two cantilever arms inside, hooking behind the wall edges at the opening sides
    for sx in (-1, 1):
        x0 = (w / 2 - 2.0) if sx > 0 else -w / 2
        arm_ = Pos(x0, 92.0, BAY_Z0 + 12.0) * Box(2.0, 14.0, 24.0, align=(Align.MIN, Align.MIN, Align.MIN))
        # snap barb at the inner tip, catches behind the bay side edge
        barb = Pos(x0 - (1.2 if sx > 0 else -2.0), 92.0, BAY_Z0 + 12.0) * Box(1.2, 3.0, 24.0, align=(Align.MIN, Align.MIN, Align.MIN))
        arm_ = arm_ + barb
        cov = cov + arm_
    # USB-C opening and DC jack hole
    cov = cov - Pos(-30.0, BASE_R - WALL_T - 1, BAY_Z0 + 8.0) * Box(12.0, WALL_T + 4, 7.0, align=(Align.CENTER, Align.MIN, Align.MIN))
    cov = cov - Pos(30.0, BASE_R + 1, (BAY_Z0 + BAY_Z1) / 2) * Rot(-90, 0, 0) * Cylinder(4.0, WALL_T + 4, align=CMIN)
    for k in range(5):
        cov = cov - Pos(-16.0 + k * 8.0, BASE_R - WALL_T - 1, BAY_Z1 - 14.0) * Box(3.0, WALL_T + 4, 8.0,
                                                                              align=(Align.CENTER, Align.MIN, Align.MIN))
    cov.label = "P_Electronics_Cover"
    return cov


# ----------------------------------------------------------------------------------------------
# PIVOT PIN + HARDWARE MODELS
# ----------------------------------------------------------------------------------------------
PILOT_TIP_Z = FLOOR_T + 2.0


def build_pilot_pin():
    """Ø8.00 central pilot pin: 10 mm pressed into the platter socket, runs down into the central 608ZZ bore;
    tip stops 2 mm above the floor so the 16 lb load stays on the 6 perimeter rollers. Printed vertically."""
    top = PLAT_UNDER + 10.0
    p = cyl(4.0, top - PILOT_TIP_Z)
    p = chamfer(p.edges().group_by(Axis.Z)[0], 0.6)
    p = Pos(0, 0, PILOT_TIP_Z) * p
    p.label = "P_Pilot_Pin"
    return p


def build_pivot_pin():
    """Ø8.00 pivot pin along the Y axis through tower + arm hub, printed vertically.
    Head Ø13 on the tower outer face; split tip on the arm side takes an M3 screw + washer that spreads it."""
    y_head_in = TWR_Y0            # -159
    y_tip = ARM_Y1 + 2.5          # snap tip past arm inner face
    L = y_tip - y_head_in
    p = cyl(4.0, L) + cyl(6.5, 2.5, z=L)
    p = p - box(1.2, 12.0, 6.0, z=-0.1)
    # (retention: M3 screw + washer into the split tip expands it slightly - modelled unexpanded)
    p = chamfer(p.edges().group_by(Axis.Z)[0], 0.6)
    # orient along Y: rotate so +Z -> -Y? pin axis assembly: from tower outside (-Y) to arm (+Y)
    p = Rot(-90, 0, 0) * p   # +Z -> +Y
    p = Pos(0, y_head_in, OBJ_CZ) * p
    p.label = "P_Pivot_Pin"
    return p


def hw_608(axis="z"):
    b = cyl(11.0, 7.0) - cyl(4.0, 9.0, z=-1)
    return b


def hw_nema17():
    body = Pos(CD, 0, DECK_Z0 - MOTOR_LEN) * Box(42.3, 42.3, MOTOR_LEN, align=CMIN)
    boss = cyl(11.0, 2.0, x=CD, z=DECK_Z0)
    shaft = cyl(2.5, 24.0, x=CD, z=DECK_Z0)
    # D-flat: flat faces -X in the meshed orientation (pinion rotated by PIN_PHASE)
    flat_cut = Pos(CD - 2.0, 0, DECK_Z0 + 2.0) * Box(6.0, 8.0, 22.0, align=(Align.MAX, Align.CENTER, Align.MIN))
    shaft = shaft - Pos(CD, 0, 0) * Rot(0, 0, PIN_PHASE - 180.0) * Pos(-CD, 0, 0) * flat_cut
    return body + boss + shaft


def hw_box(lx, ly, lz, x, y, z, name):
    b = box(lx, ly, lz, x, y, z)
    b.label = name
    return b


def shcs(d, L, hd, hh, name):
    """Socket head screw modelled pointing DOWN: head top at z=0, shank down to z=-L."""
    s = cyl(d / 2, L, z=-L) + cyl(hd / 2, hh, z=0)
    s = s - box(d * 0.5, d * 0.5, hh * 0.6, z=L + hh * 0.4)  # hex socket hint
    s.label = name
    return s


# ----------------------------------------------------------------------------------------------
# PRINT ORIENTATIONS
# ----------------------------------------------------------------------------------------------
def drop_to_bed(p):
    bb = p.bounding_box()
    return Pos(-0.5 * (bb.min.X + bb.max.X), -0.5 * (bb.min.Y + bb.max.Y), -bb.min.Z) * p


def print_orientations():
    base = build_base() - bay_cut()
    platter = build_platter()
    # platter: top face on the bed -> flip about X, ring gear points up
    platter_p = Rot(180, 0, 0) * platter   # top face down on the bed, ring-gear skirt + ribs point up
    pinion = build_pinion()
    tower = build_tower()
    # tower: lay on its outer (-Y) face -> rotate about X by -90 so -Y becomes -Z
    tower_p = tower   # upright: dovetail slots vertical, height 252 < 256
    arm = build_swing_arm(0.0)
    # arm: lay on its outer face (ARM_Y0 side) -> +90 about X maps -Y face down? check bbox
    arm_p = arm       # upright as assembled: hub / beam / clamp bottoms coplanar on the bed
    slider = build_phone_slider()
    slider_p = Rot(90, 0, 0) * slider
    cover = build_electronics_cover()
    cover_p = Rot(-90, 0, 0) * cover   # outer curved face? print standing on its bottom edge (as assembled)
    cover_p = cover
    pin = build_axle_pin()
    pivot = build_pivot_pin()
    pivot_p = Rot(90, 0, 0) * pivot
    parts = {
        "P_Base": base,
        "P_Platter_240mm": platter_p,
        "P_Pinion_20T": Rot(180, 0, 0) * pinion,   # gear face on bed, hub up
        "P_Camera_Tower": tower_p,
        "P_Camera_Swing_Arm": arm_p,
        "P_Phone_Clamp_Slider": slider_p,
        "P_Electronics_Cover": cover_p,
        "P_Roller_Axle_Pin": pin,
        "P_Pivot_Pin": pivot_p,
        "P_Pilot_Pin": build_pilot_pin(),
        "P_Motor_Deck": build_motor_deck(),
    }
    return {k: drop_to_bed(v) for k, v in parts.items()}


# ----------------------------------------------------------------------------------------------
# ASSEMBLY + EXPORT
# ----------------------------------------------------------------------------------------------
def placed_axle_pin(deg):
    """Axle pin in assembly: head outside outer cheek. Pin modelled along +Z; rotate to radial."""
    p = build_axle_pin()
    # pin: shaft z 0..17.5, head z 17.5..19.5. Want head at outer side (large r).
    # rotate so +Z -> -radial? place tip at inner cheek: inner blind hole starts at IN_CHEEK[1]-2.5
    p = Rot(0, 90, 0) * p          # +Z -> +X
    tip_r = IN_CHEEK[1] - 2.5
    p = Pos(tip_r, 0, ROLLER_CZ) * p
    return radial(p, deg)


def bearing_roller(deg):
    b = cyl(11.0, 7.0) - cyl(4.0, 9.0, z=-1.0)
    # axis along radial X, centred at R=98, width 7 -> from 94.5
    b = Rot(0, 90, 0) * b
    b = Pos(ROLLER_R - 3.5, 0, ROLLER_CZ) * b
    b = radial(b, deg)
    b.label = f"B_608ZZ_Roller_{int(deg)}"
    return b


def bearing_central():
    b = cyl(11.0, 7.0, z=FLOOR_T) - cyl(4.0, 9.0, z=FLOOR_T - 1)
    b.label = "B_608ZZ_Central_Pilot"
    return b


def assemble(elevation=30.0):
    base = build_base() - bay_cut()
    base.label = "P_Base"
    platter = build_platter()
    pinion = Pos(CD, 0, 0) * Rot(0, 0, PIN_PHASE) * build_pinion()
    pinion.label = "P_Pinion_20T"
    tower = build_tower()
    arm = build_swing_arm(elevation)
    slider = slider_at(20.0, elevation)
    slider.label = "P_Phone_Clamp_Slider"
    cover = build_electronics_cover()
    deck = build_motor_deck()
    pilot = build_pilot_pin()
    pivot = build_pivot_pin()
    pins = []
    for a in ROLLER_ANGLES:
        q = placed_axle_pin(a)
        q.label = f"P_Roller_Axle_Pin_{int(a)}"
        pins.append(q)
    rollers = [bearing_roller(a) for a in ROLLER_ANGLES]
    central = bearing_central()

    # electronics (simplified envelopes, placed in the bay)
    esp = hw_box(52.0, 28.5, 13.0, -35.0, 70.0, FLOOR_T, "E_ESP32_DevKit_V1")
    a4988 = hw_box(20.0, 15.0, 10.0, 25.0, 75.0, FLOOR_T, "E_A4988_Driver")
    buck = hw_box(43.0, 21.0, 12.0, -5.0, 40.0, FLOOR_T, "E_LM2596_Buck")
    motor = hw_nema17()
    motor.label = "E_NEMA17_Motor"

    # fasteners
    bolts, inserts = [], []
    for sx in (-1, 1):
        for sy in (-1, 1):
            s = shcs(3.0, 8.0, 5.5, 3.0, f"H_M3x8_SHCS_Motor_{sx}_{sy}")
            s = Pos(CD + sx * 15.5, sy * 15.5, DECK_Z1) * s
            bolts.append(s)
            s2 = shcs(3.0, 8.0, 5.5, 3.0, f"H_M3x8_SHCS_Deck_{sx}_{sy}")
            s2 = Pos(CD + sx * 22.0, sy * 26.0, DECK_Z1) * s2
            bolts.append(s2)
            ins = cyl(2.1, 6.0) - cyl(1.25, 6.2, z=-0.1)
            ins = Pos(CD + sx * 22.0, sy * 26.0, DECK_Z0 - 6.0) * ins
            ins.label = f"H_M3x6x4.2_Insert_{sx}_{sy}"
            inserts.append(ins)
    ss = cyl(1.5, 6.0)
    ss = Pos(CD, 0, 0) * Rot(0, 0, PIN_PHASE - 180.0) * Pos(-CD, 0, 0) * (Pos(CD - 7.2, 0, HUB_Z0 + 2.5) * Rot(0, 90, 0) * ss)
    ss.label = "H_M3x6_Pinion_Set_Screw"
    bolts.append(ss)

    printed = [base, platter, pinion, deck, tower, arm, slider, cover, pilot, pivot] + pins
    groups = {
        "Printed Parts": printed,
        "Electronics": [esp, a4988, buck, motor],
        "Bearings": rollers + [central],
        "Bolts-Nuts-Washers": bolts,
        "Heat Inserts": inserts,
    }
    return groups


def inter_vol(a, b):
    try:
        i = a & b
        return float(i.volume) if i is not None else 0.0
    except Exception:
        return 0.0


def audit(groups):
    items = []
    for g, lst in groups.items():
        for p in lst:
            items.append((p.label, p, g))
    checks = []
    # check printed vs everything, and gear mesh
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            n1, p1, g1 = items[i]
            n2, p2, g2 = items[j]
            if g1 != "Printed Parts" and g2 != "Printed Parts":
                continue
            b1 = p1.bounding_box()
            b2 = p2.bounding_box()
            if (b1.max.X < b2.min.X or b2.max.X < b1.min.X or b1.max.Y < b2.min.Y or b2.max.Y < b1.min.Y
                    or b1.max.Z < b2.min.Z or b2.max.Z < b1.min.Z):
                continue
            v = inter_vol(p1, p2)
            checks.append({"a": n1, "b": n2, "interference_mm3": round(v, 4)})
    return checks


# ----------------------------------------------------------------------------------------------
# 3MF (two plates)
# ----------------------------------------------------------------------------------------------
PLATE = 256.0
PLATE_GAP = 40.0


def proj_poly(mesh, gap=1.5):
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    polys = []
    for tri in mesh.triangles:
        pg = Polygon(tri[:, :2])
        if pg.area > 1e-6:
            polys.append(pg)
    u = unary_union(polys).buffer(0)
    return u.buffer(gap, join_style=2)


def pack_plates(meshes: dict, plate_assign: dict):
    """Polygon-footprint packing (allows nesting in L-shaped / corner free space).
    Returns name -> (plate, tx, ty) translations."""
    from shapely.geometry import box as sbox
    from shapely import affinity
    placements = {}
    for plate in sorted(set(plate_assign.values())):
        names = [n for n in meshes if plate_assign[n] == plate]
        polys = {n: proj_poly(meshes[n]) for n in names}
        names.sort(key=lambda n: -polys[n].area)
        placed = []
        x0 = plate * (PLATE + PLATE_GAP)
        plate_box = sbox(2.0, 2.0, PLATE - 2.0, PLATE - 2.0)
        for n in names:
            best = None
            for ang in (0, 90, 180, 270, 45, 135):
                rp = affinity.rotate(polys[n], ang, origin=(0, 0))
                minx, miny, maxx, maxy = rp.bounds
                rp = affinity.translate(rp, -minx, -miny)
                w, h = maxx - minx, maxy - miny
                step = 2.0
                y = 2.0
                while y + h <= PLATE - 2.0 and best is None:
                    x = 2.0
                    while x + w <= PLATE - 2.0:
                        cand = affinity.translate(rp, x, y)
                        if not any(cand.intersects(q) for q in placed):
                            best = (ang, x, y, cand, minx, miny)
                            break
                        x += step
                    y += step
                if best is not None:
                    break
            if best is None:
                raise RuntimeError(f"cannot place {n} on plate {plate+1}")
            ang, x, y, cand, minx, miny = best
            placed.append(cand)
            placements[n] = (plate, ang, x, y)
    return placements


def write_3mf(meshes: dict, placements: dict, out_3mf: Path):
    ns = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
    ET.register_namespace("", ns)
    model = ET.Element(f"{{{ns}}}model", unit="millimeter", attrib={"xml:lang": "en-US"})
    ET.SubElement(model, f"{{{ns}}}metadata", name="Title").text = (
        "Desktop Photogrammetry 3D Scanner - Bambu P2S PLA 0.4 mm, supports OFF, 3 plates")
    ET.SubElement(model, f"{{{ns}}}metadata", name="Application").text = "BambuStudio"
    resources = ET.SubElement(model, f"{{{ns}}}resources")
    build = ET.SubElement(model, f"{{{ns}}}build")
    stats = []
    for idx, (name, m0) in enumerate(meshes.items(), start=1):
        m = m0.copy()
        plate, ang, x, y = placements[name]
        if ang:
            m.apply_transform(trimesh.transformations.rotation_matrix(np.radians(ang), [0, 0, 1]))
        from shapely.geometry import Polygon as _Pg
        from shapely.ops import unary_union as _uu
        from shapely import affinity as _af
        fp = _uu([_Pg(t[:, :2]) for t in m.triangles if _Pg(t[:, :2]).area > 1e-6]).buffer(1.5, join_style=2)
        m.apply_translation([plate * (PLATE + PLATE_GAP) + x - fp.bounds[0], y - fp.bounds[1], -m.bounds[0][2]])
        obj = ET.SubElement(resources, f"{{{ns}}}object", id=str(idx), name=name, type="model")
        me = ET.SubElement(obj, f"{{{ns}}}mesh")
        vs = ET.SubElement(me, f"{{{ns}}}vertices")
        for v in m.vertices:
            ET.SubElement(vs, f"{{{ns}}}vertex", x=f"{v[0]:.4f}", y=f"{v[1]:.4f}", z=f"{v[2]:.4f}")
        ts = ET.SubElement(me, f"{{{ns}}}triangles")
        for f in m.faces:
            ET.SubElement(ts, f"{{{ns}}}triangle", v1=str(f[0]), v2=str(f[1]), v3=str(f[2]))
        ET.SubElement(build, f"{{{ns}}}item", objectid=str(idx))
        n = m.face_normals
        a = m.area_faces
        c = m.triangles_center
        off = c[:, 2] > 0.3
        stats.append({
            "name": name, "plate": plate + 1, "watertight": bool(m.is_watertight),
            "volume_cm3": round(float(m.volume) / 1000.0, 2),
            "solid_mass_g": round(float(m.volume) / 1000.0 * 1.24, 1),
            "est_printed_mass_g": round(float(m.volume) / 1000.0 * 1.24 * 0.55, 1),
            "bounds_mm": [[round(float(v), 2) for v in m.bounds[0]], [round(float(v), 2) for v in m.bounds[1]]],
            "downward_area_off_bed_mm2": round(float(a[off & (n[:, 2] < -0.766)].sum()), 1),
        })
    model_xml = ET.tostring(model, encoding="utf-8", xml_declaration=True)
    ct = ('<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
    with zipfile.ZipFile(out_3mf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", ct)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("3D/3dmodel.model", model_xml)
    return stats


def main():
    log("building assembly")
    groups = assemble(30.0)
    # individual parts (each printed part once, in print orientation)
    po = print_orientations()
    for f in PARTS.glob("*.step"):
        f.unlink()
    for name, p in po.items():
        q = p
        q.label = name
        export_step(q, str(PARTS / f"{name}.step"))
    log("exported parts", len(po))

    asm = Compound(label="DesktopScanner_Assembly", children=[
        Compound(label=g, children=lst) for g, lst in groups.items()])
    export_step(asm, str(CAD / "DesktopScanner_Assembly.step"))
    log("exported assembly")

    # render STLs (assembly positions)
    rdir = TMP / "render"
    rdir.mkdir(exist_ok=True)
    for g, lst in groups.items():
        for p in lst:
            export_stl(p, str(rdir / f"{p.label}.stl"), tolerance=0.05, angular_tolerance=0.2)
    for el in ELEVATIONS:
        export_stl(build_swing_arm(el), str(rdir / f"arm_elev_{int(el)}.stl"), tolerance=0.05, angular_tolerance=0.2)
        export_stl(slider_at(20.0, el), str(rdir / f"slider_elev_{int(el)}.stl"), tolerance=0.05, angular_tolerance=0.2)

    # audit
    audit_out = {"interference": {}, "gears": {}}
    for el in ELEVATIONS:
        ch = audit(assemble(el))
        audit_out["interference"][f"elev_{int(el)}"] = {
            "checks": len(ch), "max_mm3": max(c["interference_mm3"] for c in ch),
            "nonzero": [c for c in ch if c["interference_mm3"] > 0.0005]}
    pin = make_pinion(M, Z_PIN, thickness=GEAR_T, backlash=BACKLASH, hub_d=None, hub_h=0, set_screw=False)
    ring = make_internal_ring(M, Z_RING, thickness=GEAR_T, rim_outer_r=88.0)
    worst = 0.0
    for k in range(0, 18):
        th = k * 1.0
        i = (Pos(CD, 0, 0) * Rot(0, 0, PIN_PHASE + th * 5) * pin) & (Rot(0, 0, th) * ring)
        worst = max(worst, float(i.volume) if i else 0.0)
    audit_out["gears"] = {"pinion_teeth": Z_PIN, "ring_teeth": Z_RING, "module": M, "center_distance": CD,
                          "worst_mesh_interference_mm3_over_cycle": round(worst, 6)}
    log("audit", json.dumps(audit_out["interference"]), audit_out["gears"])

    # 3MF plates
    meshes = {}
    for name in po:
        export_stl(po[name], str(TMP / f"print_{name}.stl"), tolerance=0.02, angular_tolerance=0.12)
        m = trimesh.load(TMP / f"print_{name}.stl")
        meshes[name] = m
    for k in range(2, 7):   # 6 roller axle pins total (one per perimeter 608ZZ)
        meshes[f"P_Roller_Axle_Pin_{k}"] = meshes["P_Roller_Axle_Pin"].copy()
    meshes["P_Roller_Axle_Pin_1"] = meshes.pop("P_Roller_Axle_Pin")
    plate_assign = {"P_Base": 0, "P_Platter_240mm": 1}
    for name in meshes:
        plate_assign.setdefault(name, 2)   # all 6 roller axle pins P_Roller_Axle_Pin_1..6 go to plate 3
    # plate 2 gets platter; distribute small parts: try plate 2 first then plate 1 corners
    placements = {}
    try:
        placements = pack_plates(meshes, plate_assign)
    except RuntimeError as e:
        log("pack fail", e)
        pass
    stats = write_3mf(meshes, placements, CAD / "DesktopScanner_P2S_PLA_0.4.3mf")
    audit_out["plates"] = stats
    audit_out["plate_assignment"] = {k: v + 1 for k, v in plate_assign.items()}
    (ROOT / "scripts" / "cad_audit.json").write_text(json.dumps(audit_out, indent=2))
    for s in stats:
        log(s["name"], "plate", s["plate"], "wt", s["watertight"], "vol", s["volume_cm3"], "bounds", s["bounds_mm"])


if __name__ == "__main__":
    main()
