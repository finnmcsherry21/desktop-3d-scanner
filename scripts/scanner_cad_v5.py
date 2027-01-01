#!/usr/bin/env python3
"""Desktop photogrammetry scanner, V5: dual-608ZZ axially retained center spindle + fit calibration coupon.
Imports unchanged Rev 3/V4 geometry from scanner_cad.py so earlier revisions remain untouched."""
import math
import sys
from pathlib import Path
import cadquery as cq

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scanner_cad as sc
from params import *  # noqa

# Dual-608ZZ retained center spindle constants (mm)
LOWER_BRG_Z0, LOWER_BRG_Z1 = 36.0, 43.0
SPACER_H = 5.0                           # Z = 43.0 .. 48.0 between lower and upper 608ZZ
UPPER_BRG_Z0, UPPER_BRG_Z1 = 48.0, 55.0
CAP_Z0, CAP_Z1 = 55.0, 58.5              # bolted bearing retainer cap (clears platter hub Z=61.5 by 3.0 mm)
CAP_EAR_X = 16.0                         # 2x M3x8 screws into M3x6x4.2 inserts at (+-16, 0)
SPINDLE_BOSS_R = 15.5                    # 4.5 mm radial wall around 22.06 mm bearing bore


def split_base_v5():
    """Base_Front and Base_Rear with V5 dual-608ZZ zero-overhang center spindle housing."""
    b = sc.base_shell()
    # Center spindle boss: outer cylinder r=15.5 + two M3 insert ears at X=+-16, Y=0
    boss = (sc.cz(SPINDLE_BOSS_R, FLOOR - 1, UPPER_BRG_Z1)
            .union(cq.Workplane("XY").circle(22.0).workplane(offset=9.5).circle(SPINDLE_BOSS_R).loft().translate((0, 0, FLOOR - 0.5))))
    for s in (-1, 1):
        ear = sc.cz(5.8, FLOOR - 1, UPPER_BRG_Z1, s * CAP_EAR_X, 0.0)
        boss = boss.union(ear)
    add = boss
    for s in (-1, 1):
        p = sc.box(23.5, 31.5, MY - 20, MY + 20, FLOOR - 1, MOT_FACE).edges("|Z").fillet(3.0)
        add = add.union(p if s > 0 else p.mirror("YZ"))
    for a in ROLLERS_REAR + ROLLERS_FRONT:
        add = add.union(sc.fork(a))
    for s in (-1, 1):
        p = sc.box(98.0, 125.0, -62.0, -30.0, FLOOR - 1, 34.0).edges("|Z and <X").fillet(4.0).intersect(sc.cz(R_IN + 1.0, 0, 60))
        add = add.union(p if s > 0 else p.mirror("YZ"))
    # Electronics rests and trays
    for (xa, xb, y) in ((34.5, 61.5, 47.0), (34.5, 41.5, 93.0), (54.5, 61.5, 93.0)):
        add = add.union(sc.box(xa, xb, y - 2.5, y + 2.5, FLOOR - 1, 11.0))
    for (x0, x1, y0, y1) in ((-55.5, -33.5, 47.5, 91.5), (-56.5, -40.5, 17.5, 38.5)):
        add = add.union(sc.box(x0 - 2, x1 + 2, y0 - 2, y1 + 2, FLOOR - 1, 9.0).edges("|Z").fillet(1.8)
                        .cut(sc.box(x0, x1, y0, y1, 6.6, 20)).cut(sc.box(x0 + 5, x1 - 5, y0 - 3, y1 + 3, 6.6, 20)))
    # Battery bay rails
    hx0, hx1, hy0, hy1 = sc.HATCH
    for s in (-1, 1):
        add = add.union(sc.box(min(s * 39.2, s * 42.0), max(s * 39.2, s * 42.0), -92.0, -66.0, FLOOR - 1, 22.0))
    b = b.union(add.intersect(sc.cz(R_IN + 0.5, 0, 100)))
    b = b.cut(sc.box(hx0, hx1, hy0, hy1, -1, 12.9))
    for (x, y) in sc.hatch_screws():
        b = b.cut(sc.box(x - sc.HATCH_TAB[1], x + sc.HATCH_TAB[1], sc.HATCH_TAB[2], hy0 + 1, -1, FLOOR))
        b = b.cut(sc.cz(M3I / 2, FLOOR - 1, 13.0, x, y))
    # Motor pocket
    b = b.cut(sc.box(-22, 22, MY - 22, MY + 22, MOT_Z0, FLOOR + 1).edges("|Z").fillet(4))
    # V5 dual-608ZZ zero-overhang bore:
    #   Z = -1..36.0: Ø14.0 mm access bore for M4x40 bolt + M4 flat washer + 3 mm hex key
    #   Z = 36.0..56.0: Ø22.06 mm bearing bore for lower 608ZZ (36..43) + outer spacer (43..48) + upper 608ZZ (48..55)
    #   Zero downward overhang!
    b = b.cut(sc.cz(7.0, -1.0, LOWER_BRG_Z0 + 0.5))
    b = b.cut(sc.cz(11.03, LOWER_BRG_Z0, UPPER_BRG_Z1 + 5.0))
    # M3x6x4.2 heat-set insert holes for P_Bearing_Cap (blind depth 7.0 mm for 6.0 mm insert)
    for s in (-1, 1):
        b = b.cut(sc.cz(M3I / 2, UPPER_BRG_Z1 - 7.5, UPPER_BRG_Z1 + 1.0, s * CAP_EAR_X, 0.0))
    # Motor deck posts & base splice holes
    for s in (-1, 1):
        for y in sc.POST_Y:
            b = b.cut(sc.cz(M3I / 2, MOT_FACE - 8.0, MOT_FACE + 1, s * sc.POST_X, y))
        for x in sc.SPLICE_X:
            for y in sc.SPLICE_Y:
                b = b.cut(sc.cz(M3C / 2, -1, FLOOR + 1, s * x, y)).cut(sc.cz(3.2, -1, 3.2, s * x, y))
    for (x, z) in sc.DOWELS:
        b = b.cut(sc.cy(3.05, SPLIT_Y - 15.2, SPLIT_Y + 15.2, x, z))
    for (x, y) in FEET:
        b = b.cut(sc.cz(FOOT_R + 0.3, -1, 1.0, x, y))
    # Rear ports & vents
    b = b.cut(sc.box(sc.USB_X - 7.5, sc.USB_X + 7.5, 100, 135, 5.5, 15.0))
    b = b.cut(sc.tear_y(5.8, 100, 135, -sc.USB_X, 11.5))
    for k in range(-4, 5):
        v = cq.Workplane("XZ").moveTo(-1.4, 30).lineTo(1.4, 30).lineTo(1.4, 56).lineTo(0, 57.6).lineTo(-1.4, 56).close().extrude(-12).translate((0, 118, 0))
        b = b.cut(sc.rot_z(v, k * 3.2))
    # Yoke holes & angle marks
    b = b.cut(sc.tear_x(M4C / 2, -40, 40, PY, PZ))
    b = b.cut(sc.tear_x(3.8, EAR_HW - 4.2, 40, PY, PZ)).cut(sc.hexx(7.25, -40, -EAR_HW + 6.8, PY, PZ))
    for el in ELEVATIONS:
        y, z = sc.idx_yz(el)
        b = b.cut(sc.tear_x(M4C / 2, -40, 40, y, z)).cut(sc.hexx(7.25, -40, -EAR_HW + 7.0, y, z))
        a = math.radians(IDX_TH + el)
        t = (cq.Workplane("YZ", origin=(EAR_HW - 0.7, PY - 29.0 * math.cos(a), PZ + 29.0 * math.sin(a) - 0.3))
             .text(str(el), 5.6, 3.0, combine=False, font="DejaVu Sans", kind="bold"))
        b = b.cut(t)
    if sc.AS_PRINTED:
        for s in (-1, 1):
            for x in sc.SPLICE_X:
                for y in sc.SPLICE_Y:
                    b = b.union(sc.cz(3.4, 3.2, 3.4, s * x, y))
        for (x, y) in sc.hatch_screws():
            b = b.union(sc.cz(2.4, FLOOR, FLOOR + 0.2, x, y))
    front = b.intersect(sc.box(-200, 200, -400, SPLIT_Y - 0.05, -5, 200))
    rear = b.intersect(sc.box(-200, 200, SPLIT_Y + 0.05, 300, -5, 200))
    return sc.big(front), sc.big(rear)


def platter_v5():
    """240 mm platter with V5 widened Ø23 mm center hub, Ø8 mm pilot bore, and blind M4x8x6 brass insert pocket."""
    p = sc.cz(PLAT_R, PLAT_UNDER, PLAT_TOP)
    p = p.faces(">Z").edges().chamfer(2.4).faces("<Z").edges().fillet(2.0)
    ring = cq.Workplane("XY").circle(88.0).extrude(PLAT_UNDER - GEAR_Z0 + 0.5)
    ring = ring.cut(sc.poly_xy(sc.internal_ring_profile_points(M, Z_RING, backlash=0.0), -1, 20)).translate((0, 0, GEAR_Z0))
    p = p.union(ring)
    # Center hub boss (Ø23 mm, Z=61.5..69.0 mm -> 8.5 mm radial wall around M4x8x6 insert)
    p = p.union(sc.cz(11.5, 61.5, PLAT_UNDER + 0.5))
    # Concentric alignment pilot bore (Ø8.0 mm, Z=61.0..64.5)
    p = p.cut(sc.cz(4.0, 61.0, 64.5))
    # Blind M4x8x6 heat-set insert pocket (nominal Ø6.0 mm, Z=64.5..73.0)
    p = p.cut(sc.cz(M4I / 2, 64.5, 73.0))
    # Screw tip relief (Ø4.4 mm, Z=72.5..76.0 -> leaves 2.5 mm solid PLA roof under platter top Z=78.5)
    p = p.cut(sc.cz(M4C / 2, 72.5, 76.0))
    # Motor shaft relief groove
    p = p.cut(sc.cz(GROOVE[1], PLAT_UNDER - 1, GROOVE[2]).cut(sc.cz(GROOVE[0], 0, 99)))
    return p


def pilot_pin_v5():
    """Hollow steel-bolted center spindle sleeve: rides in both 608ZZ inner rings, clamps against upper ring & platter hub."""
    # Lower shaft through both 608ZZ bearings: Z=36.05..55.0, OD 7.94 mm
    p = sc.cz(3.97, LOWER_BRG_Z0 + 0.05, UPPER_BRG_Z1)
    # Collar bearing on upper 608ZZ inner ring (8..11.4 mm) and supporting platter hub at Z=61.5
    p = p.union(sc.cz(5.70, UPPER_BRG_Z1, 61.5))
    # Upper radial alignment spigot into platter hub Ø8.0 mm pilot bore
    p = p.union(sc.cz(3.97, 61.5, 64.2))
    # M4 clearance through-bore (Ø4.4 mm)
    p = p.cut(sc.cz(M4C / 2, LOWER_BRG_Z0 - 1.0, 65.5))
    p = sc.safe(p, "chamfer", "<Z or >Z", [0.4, 0.3])
    return p


def inner_spacer_v5():
    """5.00 mm tall spacer between lower & upper 608ZZ inner rings (OD 11.4 mm clears shields)."""
    return sc.cz(5.70, LOWER_BRG_Z1 + 0.02, UPPER_BRG_Z0 - 0.02).cut(sc.cz(4.10, LOWER_BRG_Z1 - 1, UPPER_BRG_Z0 + 1))


def outer_spacer_v5():
    """5.00 mm tall spacer between lower & upper 608ZZ outer rings (ID 18.4 mm clears shields)."""
    return sc.cz(10.90, LOWER_BRG_Z1 + 0.02, UPPER_BRG_Z0 - 0.02).cut(sc.cz(9.20, LOWER_BRG_Z1 - 1, UPPER_BRG_Z0 + 1))


def bearing_cap_v5():
    """Bolted retainer cap over upper 608ZZ outer ring (Z=55.0..58.5 mm, 2x M3x8 into brass inserts)."""
    ring = sc.cz(14.5, CAP_Z0, CAP_Z1)
    for s in (-1, 1):
        ear = sc.cz(5.5, CAP_Z0, CAP_Z1, s * CAP_EAR_X, 0.0)
        bridge = sc.box(min(0, s * CAP_EAR_X), max(0, s * CAP_EAR_X), -5.5, 5.5, CAP_Z0, CAP_Z1)
        ring = ring.union(ear).union(bridge)
    ring = ring.cut(sc.cz(7.5, CAP_Z0 - 1, CAP_Z1 + 1))      # ID 15.0 mm clears inner ring & collar Ø11.4 mm
    for s in (-1, 1):
        ring = ring.cut(sc.cz(M3C / 2, CAP_Z0 - 1, CAP_Z1 + 1, s * CAP_EAR_X, 0.0))
        ring = ring.cut(sc.cz(3.05, CAP_Z0 + 1.7, CAP_Z1 + 1, s * CAP_EAR_X, 0.0))  # 1.8 mm counterbore for M3 head
    ring = sc.safe(ring, "chamfer", "<Z", [0.4])
    ring = sc.safe(ring, "chamfer", ">Z", [0.5])
    return ring


def fit_coupon_v5():
    """20-minute print calibration coupon: 3x 608ZZ seats (22.0/22.1/22.2), 2x 8 mm pins (7.90/8.00), M2/M3/M4 insert holes."""
    p = sc.box(0, 88, 0, 32, 0, 8.5).edges("|Z").fillet(3.0)
    # 3 stepped 608ZZ bores (depth 7.0 mm)
    for i, d in enumerate((22.0, 22.1, 22.2)):
        p = p.cut(sc.cz(d / 2, 1.5, 10.0, 14.0 + i * 25.0, 16.0))
    # 3 heat-set insert test holes (M2=3.20, M3=4.20, M4=6.00 nominal OD)
    for y, d in ((7.0, 3.20), (16.0, 4.20), (25.0, 6.00)):
        p = p.cut(sc.cz(d / 2, 1.0, 10.0, 81.0, y))
    # 2 external 608ZZ inner-ring test pins on top of the coupon? Keep flat on bed for zero supports:
    # add two short 8 mm test bosses beside the bores on a small tab
    tab = sc.box(88, 114, 0, 32, 0, 4.0).edges("|Z").fillet(3.0)
    p = p.union(tab)
    p = p.union(sc.cz(7.90 / 2, 3.5, 11.5, 95.0, 16.0))
    p = p.union(sc.cz(8.00 / 2, 3.5, 11.5, 107.0, 16.0))
    p = sc.safe(p, "chamfer", "<Z", [0.4])
    return p


def washer_m4():
    """DIN 125 M4 flat washer: OD 9.0 mm, ID 4.3 mm, thickness 0.8 mm."""
    return sc.cz(4.5, 0.0, 0.8).cut(sc.cz(2.15, -0.5, 1.3))


def static_items_v5(front, rear):
    """Static items for V5: adds lower 608ZZ, outer spacer, bolted bearing cap, 2x M3x8 + 2x M3x6x4.2 inserts."""
    it = sc.static_items(front, rear)
    # Add V5 retained spindle static hardware
    it.append(("B_608ZZ_pilot_lower", sc.bearing().translate((0, 0, 39.5)), "Bearings"))
    it.append(("P_Outer_Spacer", outer_spacer_v5(), "Printed Parts"))
    it.append(("P_Bearing_Cap", bearing_cap_v5(), "Printed Parts"))
    for idx, s in enumerate((-1, 1), start=1):
        it.append((f"H_M3x8_cap_{idx}", sc.shcs(3, 8).translate((s * CAP_EAR_X, 0.0, CAP_Z0 + 1.7)), "Fasteners"))
        it.append((f"I_M3x6_cap_{idx}", sc.insert(3, 6).translate((s * CAP_EAR_X, 0.0, UPPER_BRG_Z1 - 6.0)), "Inserts"))
    return it


def platter_items_v5():
    """Rotating platter items for V5: platter, hollow pilot sleeve, inner spacer, M4x40 bolt, M4 washer, M4x8x6 insert."""
    return [
        ("P_Platter_240mm", platter_v5(), "Printed Parts"),
        ("P_Pilot_Pin", pilot_pin_v5(), "Printed Parts"),
        ("P_Inner_Spacer", inner_spacer_v5(), "Printed Parts"),
        ("I_M4x8_platter", sc.insert(4, 8).translate((0, 0, 64.5)), "Inserts"),
        ("H_M4_washer_spindle", washer_m4().translate((0, 0, LOWER_BRG_Z0 - 0.85)), "Fasteners"),
        ("H_M4x40_spindle", sc.along(sc.shcs(4, 40), "-z").translate((0, 0, LOWER_BRG_Z0 - 0.85)), "Fasteners"),
    ]
