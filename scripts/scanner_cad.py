#!/usr/bin/env python3
"""Desktop photogrammetry scanner, Rev 3: parametric CAD (CadQuery). Geometry only; build.py checks and exports it."""
import math
from pathlib import Path
import sys
import cadquery as cq
import numpy as np
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon, box as sbox
from shapely.ops import unary_union

sys.path.insert(0, str(Path(__file__).resolve().parent))
from params import *  # noqa
from gears import external_gear_points, internal_ring_profile_points, dflat_hole_points

V3 = cq.Vector
AS_PRINTED = False                       # True adds 0.2 mm bridge membranes over stepped holes; push them out after printing


# ------------------------------------------------------------------ helpers
def box(x0, x1, y0, y1, z0, z1):
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def cz(r, z0, z1, x=0.0, y=0.0):
    return cq.Workplane("XY").circle(r).extrude(z1 - z0).translate((x, y, z0))


def cx(r, x0, x1, y=0.0, z=0.0):
    return cq.Workplane("YZ").center(y, z).circle(r).extrude(x1 - x0).translate((x0, 0, 0))


def cy(r, y0, y1, x=0.0, z=0.0):
    return cq.Workplane("XZ").center(x, z).circle(r).extrude(-(y1 - y0)).translate((0, y0, 0))


def tear_x(r, x0, x1, y, z):
    """Horizontal hole along X with a 45 deg roof (flat at 1.05 r)."""
    k = r / math.sqrt(2); t = r * 1.12; w = r * math.sqrt(2) - t
    roof = cq.Workplane("YZ").polyline([(y - k, z + k), (y + k, z + k), (y + w, z + t), (y - w, z + t)]).close().extrude(x1 - x0).translate((x0, 0, 0))
    return cx(r, x0, x1, y, z).union(roof)


def tear_y(r, y0, y1, x, z):
    k = r / math.sqrt(2); t = r * 1.12; w = r * math.sqrt(2) - t
    roof = cq.Workplane("XZ").polyline([(x - k, z + k), (x + k, z + k), (x + w, z + t), (x - w, z + t)]).close().extrude(-(y1 - y0)).translate((0, y0, 0))
    return cy(r, y0, y1, x, z).union(roof)


def rot_z(w, deg):
    return w.rotate((0, 0, 0), (0, 0, 1), deg)


def poly_xy(pts, z0, z1):
    return cq.Workplane("XY").polyline([(float(a), float(b)) for a, b in pts]).close().extrude(z1 - z0).translate((0, 0, z0))


def smooth(poly, r_in, r_out):
    """Round concave corners by r_in and convex corners by r_out."""
    p = poly.buffer(r_in, 64).buffer(-r_in - r_out, 64).buffer(r_out, 64)
    return max(p.geoms, key=lambda g: g.area) if p.geom_type == "MultiPolygon" else p


def spline_prism(poly, x0, x1, step=5.0):
    """Closed periodic spline through a smooth (y, z) outline, extruded along X. Gives one continuous side face."""
    ring = poly.exterior
    n = max(24, int(ring.length / step))
    pts = [ring.interpolate(i / n, normalized=True) for i in range(n)]
    return cq.Workplane("YZ").spline([(p.x, p.y) for p in pts], periodic=True).close().extrude(x1 - x0).translate((x0, 0, 0))


def arcs_prism_yz(poly, x0, x1):
    """Prism along X from a shapely outline with rounded corners: keeps lines as lines, rebuilds corner arcs."""
    return cq.Workplane("YZ").add(outline_wire(poly, "YZ")).toPending().extrude(x1 - x0).translate((x0, 0, 0))


def outline_wire(poly, plane):
    """Merge densely sampled arcs back into three-point arcs."""
    c = np.array(poly.simplify(1e-4).exterior.coords)[:-1]
    n = len(c)
    seg = np.roll(c, -1, 0) - c
    L = np.hypot(*seg.T); a = np.arctan2(seg[:, 1], seg[:, 0])
    turn = (np.roll(a, -1) - a + np.pi) % (2 * np.pi) - np.pi
    long_ = L > 1.6
    start = next((i for i in range(n) if long_[i]), None)
    wp = cq.Workplane(plane)
    P = lambda i: tuple(float(v) for v in c[i % n])
    wp = wp.moveTo(*P(start)).lineTo(*P(start + 1))
    i = start + 1
    end = start + n
    while i < end:
        if long_[i % n]:
            wp = wp.lineTo(*P(i + 1)) if i + 1 < end else wp
            i += 1
            continue
        j = i
        s0 = np.sign(turn[(i) % n])
        while j < end and not long_[j % n] and (np.sign(turn[j % n]) == s0 or abs(turn[j % n]) < 1e-3) and abs(turn[j % n] - turn[i % n]) < 0.02 + 0.6 * abs(turn[i % n]):
            j += 1
        j = min(max(j, i + 1), end)
        if j - i >= 2:
            wp = wp.threePointArc(P((i + j) // 2), P(j))
        else:
            wp = wp.lineTo(*P(j))
        i = j
    return wp.close().wire().val() if i == end and end != start + n else wp.close().val()


def safe(w, op, sel, sizes):
    """Fillet/chamfer with the largest size OCC accepts; reports instead of hiding a failure."""
    for s in sizes:
        try:
            q = w.edges(sel) if isinstance(sel, str) else sel(w)
            r = getattr(q, op)(s)
            if r.val().isValid() and r.val().Volume() > 0:
                return r
        except Exception:
            pass
    print("WARN no", op, sel)
    return w


def hexz(af, z0, z1, x, y, rot=0.0):
    r = af / 2 / math.cos(math.pi / 6)
    return cq.Workplane("XY").polyline([(x + r * math.cos(math.radians(rot + 60 * i)), y + r * math.sin(math.radians(rot + 60 * i))) for i in range(6)]).close().extrude(z1 - z0).translate((0, 0, z0))


def hexx(af, x0, x1, y, z):
    r = af / 2 / math.cos(math.pi / 6)
    pts = [(y + r * math.cos(math.radians(60 * i)), z + r * math.sin(math.radians(60 * i))) for i in range(6)]
    return cq.Workplane("YZ").polyline(pts).close().extrude(x1 - x0).translate((x0, 0, 0))


# ------------------------------------------------------------------ base
def keyhole(inset=0.0):
    """Plan outline: drum circle, concave waist arcs, nose circle. All tangent."""
    R, r, W = R_PLINTH - inset, NOSE_R - inset, WAIST_R + inset
    d1, d2, h = R + W, r + W, -NOSE_Y
    cyy = -(d1 * d1 - d2 * d2 + h * h) / (2 * h)
    cxx = math.sqrt(d1 * d1 - cyy * cyy)
    t1 = (cxx * R / d1, cyy * R / d1)
    t2 = (cxx * r / d2, NOSE_Y + (cyy - NOSE_Y) * r / d2)
    mx, my = (t1[0] + t2[0]) / 2 - cxx, (t1[1] + t2[1]) / 2 - cyy
    k = W / math.hypot(mx, my)
    m = (cxx + mx * k, cyy + my * k)
    return (cq.Workplane("XY").moveTo(*t1).threePointArc(m, t2).threePointArc((0, NOSE_Y - r), (-t2[0], t2[1]))
            .threePointArc((-m[0], m[1]), (-t1[0], t1[1])).threePointArc((0, R), t1).close())


def pedestal():
    """Yoke: lofted stadium column that flares into the foot, topped by the ear disc."""
    zs = [15.0, 17.0, 20.0, 25.0, 32.0, 41.0, 52.0, 60.0]
    wires = []
    for z in zs:
        s = max(0.0, min(1.0, (54.0 - z) / 39.0))
        f = 1 - math.sqrt(max(0.0, 1 - s * s))
        w = EAR_HW + 13.5 * f
        yf = PY - EAR_R + 0.6 - 28.0 * f
        wires.append(cq.Workplane("XY", origin=(0, 0, z)).moveTo(-w, -100).lineTo(-w, yf + w).threePointArc((0, yf), (w, yf + w)).lineTo(w, -100).close().val())
    low = cq.Workplane(obj=cq.Solid.makeLoft(wires, False))
    w, yf = EAR_HW, PY - EAR_R + 0.6
    col = cq.Workplane("XY", origin=(0, 0, 58)).moveTo(-w, -100).lineTo(-w, yf + w).threePointArc((0, yf), (w, yf + w)).lineTo(w, -100).close().extrude(70)
    disc = Point(PY, PZ).buffer(EAR_R, 128)
    side = unary_union([disc, sbox(-126.5, 40, -60, 76.5), sbox(PY - EAR_R, 20, -60, PZ)])
    side = side.buffer(16, 64).buffer(-16, 64).intersection(sbox(-400, 40, -100, 200))
    top = Polygon([(p[0], p[1]) for p in side.exterior.coords])
    pts = [p for p in top.exterior.coords if p[1] > PZ + 0.01 and p[0] < -101]
    pts.sort(key=lambda p: -p[0])
    ring = [(-100.0, 58.0), (-100.0, pts[0][1])]
    # one spline over the ear top, front to back
    s = LineString([(PY - EAR_R, PZ)] + sorted_by_path(top))
    n = 34
    q = [s.interpolate(i / n, normalized=True) for i in range(n + 1)]
    prof = (cq.Workplane("YZ").moveTo(q[0].x - 0.0, 58.0).lineTo(q[0].x, q[0].y).spline([(p.x, p.y) for p in q[1:]], includeCurrent=True)
            .lineTo(-100.0, q[-1].y).lineTo(-100.0, 58.0).close().extrude(80).translate((-40, 0, 0)))
    upper = col.intersect(prof)
    upper = safe(upper, "fillet", lambda w_: w_.faces("not(|X or |Y or |Z)").edges("not(|X)").edges(cq.selectors.BoxSelector((-30, -300, 63), (30, -118, 130))), [4.5, 3.5, 2.5, 1.5])
    return low.union(upper)


def sorted_by_path(top):
    """Points of the ear outline from the front equator over the top to the drum."""
    c = list(top.exterior.coords)[:-1]
    i0 = min(range(len(c)), key=lambda i: abs(c[i][0] - (PY - EAR_R)) + abs(c[i][1] - PZ))
    for step in (1, -1):
        out = []
        for k in range(1, len(c)):
            p = c[(i0 + step * k) % len(c)]
            if p[1] < PZ - 0.5:
                break
            if p[0] > -112:
                break
            out.append(p)
        if len(out) > 20:
            return [p for p in out if p[1] >= PZ]
    raise RuntimeError("ear path")


def idx_yz(el):
    a = math.radians(IDX_TH + el)
    return PY - IDX_R * math.cos(a), PZ + IDX_R * math.sin(a)


def fork(deg):
    b = box(89.0, 107.5, -13, 13, FLOOR - 1, 62.5).edges("|Z").fillet(2.0)
    b = b.cut(box(93.9, 102.1, -14, 14, 45.0, 70))
    slot = box(90.0, 106.5, -4.15, 4.15, ROLLER_CZ, 70).union(cx(4.15, 90.0, 106.5, 0, ROLLER_CZ))
    return rot_z(b.cut(slot), deg)


HATCH = (-39.0, 39.0, -115.4, -53.0)
HATCH_TAB = (22.0, 8.0, -132.0, -125.0)    # |x|, half width, front end, screw y
SPLICE_X, SPLICE_Y = (50.0, 84.0), (-55.0, -37.0)
POST_X, POST_Y = 27.5, (MY - 14.0, MY + 14.0)
USB_X = 48.0
DOWELS = [(-106.0, 22.0), (106.0, 22.0)]


def hatch_screws():
    return [(s * HATCH_TAB[0], HATCH_TAB[3]) for s in (-1, 1)]


def base_shell():
    pl = keyhole().extrude(PLINTH_H)
    pl = safe(pl, "fillet", ">Z", [7.0, 6.0, 5.0])
    pl = safe(pl, "chamfer", "<Z", [2.5, 2.0])
    drum = cz(R_OUT, 1.0, BEZEL_TOP).faces(">Z").edges().fillet(3.6)
    for z in (60.0,):
        v = cq.Workplane("XZ").moveTo(R_OUT + 1, z - 2.3).lineTo(R_OUT - 1.3, z).lineTo(R_OUT + 1, z + 2.3).close().revolve(360, (0, 0, 0), (0, 1, 0))
        drum = drum.cut(v)
    b = pl.union(drum).union(pedestal())
    b = b.cut(cz(R_IN, FLOOR, 200))
    b = safe(b, "chamfer", lambda w: w.edges(cq.selectors.RadiusNthSelector(0)) if False else w.faces(cq.selectors.BoxSelector((-200, -200, BEZEL_TOP - .01), (200, 200, BEZEL_TOP + .01))).edges("%CIRCLE").edges(cq.selectors.BoxSelector((-124, -124, 77), (124, 124, 79))), [0.6]) if False else b
    # yoke slot with a rounded back corner
    sl = sbox(-420, SLOT_Z, SLOT_YR, 220)
    sl = sl.buffer(-12, 32).buffer(12, 32)
    b = b.cut(arcs_prism_yz(sl, -SLOT_HW, SLOT_HW))
    return b


def split_base():
    b = base_shell()
    # drive + electronics structure, rear half
    add = cz(15.0, FLOOR - 1, 55.0).union(cq.Workplane("XY").circle(22).workplane(offset=9).circle(15).loft().translate((0, 0, FLOOR - 0.5)))
    for s in (-1, 1):
        p = box(23.5, 31.5, MY - 20, MY + 20, FLOOR - 1, MOT_FACE).edges("|Z").fillet(3.0)
        add = add.union(p if s > 0 else p.mirror("YZ"))
    for a in ROLLERS_REAR + ROLLERS_FRONT:
        add = add.union(fork(a))
    for s in (-1, 1):                                                       # seam pilasters
        p = box(98.0, 125.0, -62.0, -30.0, FLOOR - 1, 34.0).edges("|Z and <X").fillet(4.0).intersect(cz(R_IN + 1.0, 0, 60))
        add = add.union(p if s > 0 else p.mirror("YZ"))
    # ESP32 on two end rests (pins up, USB toward the rear wall), LM2596 and A4988 trays, capacitor cradle
    for (xa, xb, y) in ((34.5, 61.5, 47.0), (34.5, 41.5, 93.0), (54.5, 61.5, 93.0)):
        add = add.union(box(xa, xb, y - 2.5, y + 2.5, FLOOR - 1, 11.0))
    for (x0, x1, y0, y1) in ((-55.5, -33.5, 47.5, 91.5), (-56.5, -40.5, 17.5, 38.5)):
        add = add.union(box(x0 - 2, x1 + 2, y0 - 2, y1 + 2, FLOOR - 1, 9.0).edges("|Z").fillet(1.8).cut(box(x0, x1, y0, y1, 6.6, 20)).cut(box(x0 + 5, x1 - 5, y0 - 3, y1 + 3, 6.6, 20)))
    # battery bay rails and hatch corner gussets, front half
    hx0, hx1, hy0, hy1 = HATCH
    for s in (-1, 1):
        add = add.union(box(min(s * 39.2, s * 42.0), max(s * 39.2, s * 42.0), -92.0, -66.0, FLOOR - 1, 22.0))
    b = b.union(add.intersect(cz(R_IN + 0.5, 0, 100)))
    b = b.cut(box(hx0, hx1, hy0, hy1, -1, 12.9))
    for (x, y) in hatch_screws():                                            # two front tabs screw into the solid foot
        b = b.cut(box(x - HATCH_TAB[1], x + HATCH_TAB[1], HATCH_TAB[2], hy0 + 1, -1, FLOOR))
        b = b.cut(cz(M3I / 2, FLOOR - 1, 13.0, x, y))
    # motor pocket, pilot bearing seat
    b = b.cut(box(-22, 22, MY - 22, MY + 22, MOT_Z0, FLOOR + 1).edges("|Z").fillet(4))
    b = b.cut(cz(11.03, 48.0, 60.0)).cut(cz(6.0, 28.0, 49.0))
    b = b.cut(cz(11.6, 54.4, 60.0))
    for s in (-1, 1):
        for y in POST_Y:
            b = b.cut(cz(M3I / 2, MOT_FACE - 8.0, MOT_FACE + 1, s * POST_X, y))
        for x in SPLICE_X:
            for y in SPLICE_Y:
                b = b.cut(cz(M3C / 2, -1, FLOOR + 1, s * x, y)).cut(cz(3.2, -1, 3.2, s * x, y))
    for (x, z) in DOWELS:
        b = b.cut(cy(3.05, SPLIT_Y - 15.2, SPLIT_Y + 15.2, x, z))
    for (x, y) in FEET:
        b = b.cut(cz(FOOT_R + 0.3, -1, 1.0, x, y))
    # rear ports (USB-C overmold, DC jack) with bevelled outer rims
    def rim(w, h, x, z, y_out):
        return (cq.Workplane("XZ", origin=(0, y_out + 6, 0)).center(x, z).rect(w + 15, h + 15).workplane(offset=9.0).rect(w, h).loft())
    yo = math.sqrt(R_PLINTH ** 2 - USB_X ** 2)
    b = b.cut(box(USB_X - 7.5, USB_X + 7.5, 100, 135, 5.5, 15.0))
    b = b.cut(tear_y(5.8, 100, 135, -USB_X, 11.5))
    # rear vents, 45 deg roofs
    for k in range(-4, 5):
        v = cq.Workplane("XZ").moveTo(-1.4, 30).lineTo(1.4, 30).lineTo(1.4, 56).lineTo(0, 57.6).lineTo(-1.4, 56).close().extrude(-12).translate((0, 118, 0))
        b = b.cut(rot_z(v, k * 3.2))
    # yoke: pivot bolt, four index stations, captive nuts on the -X ear, angle marks on the +X ear
    b = b.cut(tear_x(M4C / 2, -40, 40, PY, PZ))
    b = b.cut(tear_x(3.8, EAR_HW - 4.2, 40, PY, PZ)).cut(hexx(7.25, -40, -EAR_HW + 6.8, PY, PZ))
    for el in ELEVATIONS:
        y, z = idx_yz(el)
        b = b.cut(tear_x(M4C / 2, -40, 40, y, z)).cut(hexx(7.25, -40, -EAR_HW + 7.0, y, z))
        a = math.radians(IDX_TH + el)
        t = (cq.Workplane("YZ", origin=(EAR_HW - 0.7, PY - 29.0 * math.cos(a), PZ + 29.0 * math.sin(a) - 0.3))
             .text(str(el), 5.6, 3.0, combine=False, font="DejaVu Sans", kind="bold"))
        b = b.cut(t)
    if AS_PRINTED:
        for s in (-1, 1):
            for x in SPLICE_X:
                for y in SPLICE_Y:
                    b = b.union(cz(3.4, 3.2, 3.4, s * x, y))
        for (x, y) in hatch_screws():
            b = b.union(cz(2.4, FLOOR, FLOOR + 0.2, x, y))
    front = b.intersect(box(-200, 200, -400, SPLIT_Y - 0.05, -5, 200))
    rear = b.intersect(box(-200, 200, SPLIT_Y + 0.05, 300, -5, 200))
    return big(front), big(rear)


def big(w):
    s = sorted(w.solids().vals(), key=lambda s: -s.Volume())
    if len(s) > 1:
        print("  dropped slivers:", [round(q.Volume(), 2) for q in s[1:]])
    return cq.Workplane(obj=s[0])


def splice_bar():
    x0, x1 = 43.0, 91.0
    p = box(x0, x1, -62.0, -30.0, FLOOR, 13.5).edges("|Z").fillet(6).faces(">Z").edges().fillet(1.5)
    for x in SPLICE_X:
        for y in SPLICE_Y:
            p = p.cut(cz(M3C / 2, 0, 20, x, y)).cut(hexz(5.7, 11.0, 20, x, y))
    return p


def hatch():
    """Battery door: two tongues hook over the floor at the back, two M3x8 at the front."""
    x0, x1, y0, y1 = HATCH
    c = 0.35
    p = box(x0 + c, x1 - c, y0 + c, y1 - c, 0.0, 4.8)
    for s in (-1, 1):
        x = s * HATCH_TAB[0]
        p = p.union(box(x - HATCH_TAB[1] + c, x + HATCH_TAB[1] - c, HATCH_TAB[2] + c, y0 + 3, 0.0, 4.8))
    p = safe(p, "chamfer", "<Z", [0.5, 0.3])
    for s in (-1, 1):                                                        # 45 deg tongues, printable without support
        t = (cq.Workplane("YZ").polyline([(y1 - 4.6, 4.0), (y1 - c, 4.0), (y1 - c, 4.95), (y1 + 3.0, 8.3), (y1 + 3.0, 10.0), (y1 - 4.6, 10.0)]).close()
             .extrude(14.0).translate((s * 24.0 - 7.0, 0, 0)))
        p = p.union(t)
    for (x, y) in hatch_screws():
        p = p.cut(cz(M3C / 2, -1, 9, x, y)).cut(cz(3.2, -1, 3.2, x, y))
        if AS_PRINTED:
            p = p.union(cz(3.4, 3.2, 3.4, x, y))
    for s in (-1, 0, 1):                                                     # finger grooves on the outside
        p = p.cut(cq.Workplane("XY").slot2D(30, 5, 0).extrude(1.2).translate((0, -84.0 + s * 9, 0)))
    return p


def motor_deck():
    p = box(-34, 34, MY - 25, MY + 25, MOT_FACE, MOT_FACE + DECK_T).edges("|Z").fillet(8).faces(">Z").edges().fillet(1.2)
    p = p.cut(cz(11.4, 0, 99, MX, MY))
    for sx in (-1, 1):
        for sy in (-1, 1):
            p = p.cut(cz(M3C / 2, 0, 99, MX + 15.5 * sx, MY + 15.5 * sy)).cut(cz(3.1, MOT_FACE + 3.5, 99, MX + 15.5 * sx, MY + 15.5 * sy))
        for y in POST_Y:
            p = p.cut(cz(M3C / 2, 0, 99, sx * POST_X, y))
    return p


# ------------------------------------------------------------------ platter + drive
def platter():
    p = cz(PLAT_R, PLAT_UNDER, PLAT_TOP)
    p = p.faces(">Z").edges().chamfer(2.4).faces("<Z").edges().fillet(2.0)
    ring = cq.Workplane("XY").circle(88.0).extrude(PLAT_UNDER - GEAR_Z0 + 0.5)
    ring = ring.cut(poly_xy(internal_ring_profile_points(M, Z_RING, backlash=0.0), -1, 20)).translate((0, 0, GEAR_Z0))
    p = p.union(ring)
    p = p.union(cz(9.0, 61.5, PLAT_UNDER + 0.5)).cut(cz(4.0, 60, 75.5))
    p = p.cut(cz(GROOVE[1], PLAT_UNDER - 1, GROOVE[2]).cut(cz(GROOVE[0], 0, 99)))
    return p


def pinion():
    p = rot_z(poly_xy(external_gear_points(M, Z_PIN, backlash=BACKLASH), GEAR_Z0, GEAR_Z0 + GEAR_T), PIN_PHASE - 90.0)
    p = p.union(cz(8.0, HUB_Z0, GEAR_Z0 + 1))
    p = p.cut(poly_xy(dflat_hole_points(5.05, 2.05), 0, 99)).cut(cz(2.55, 0, 55.0))
    p = p.cut(cx(1.5, 0, 12, 0, 57.0))
    return rot_z(p, 90).translate((MX, MY, 0))


def pilot_pin():
    return cz(3.97, 48.5, 75.0).faces("<Z or >Z").chamfer(0.5)


def axle_pin(deg):
    return rot_z(cx(3.97, 90.25, 106.25, 0, ROLLER_CZ).faces("<X or >X").chamfer(0.4), deg)


# ------------------------------------------------------------------ arm (arm frame, y=-U, z=V)
def bez(t, P=((0, 0), (105, -46), (250, -14), (197, 112))):
    t = np.asarray(t, float)[..., None]
    P = [np.array(p, float) for p in P]
    return (1 - t) ** 3 * P[0] + 3 * (1 - t) ** 2 * t * P[1] + 3 * (1 - t) * t ** 2 * P[2] + t ** 3 * P[3]


def ribbon(t0, t1, width):
    t = np.linspace(t0, t1, 160)
    return unary_union([Point(*bez(u)).buffer(float(width(u)) / 2, 48) for u in t])


def arm_w(t):
    return 17.0 + 24.0 * (1 - t) ** 1.25


def arm_outline():
    a = np.radians(np.linspace(-4, 62, 40))
    lobe = Polygon([(0, 0)] + [(50.0 * math.cos(q), 50.0 * math.sin(q)) for q in a])
    p = unary_union([ribbon(0, 0.997, arm_w), Point(0, 0).buffer(24, 64), lobe])
    p = smooth(p, 14, 8)
    return affinity.scale(p, -1, 1, origin=(0, 0))                           # y = -U


ARM_SCREWS_T = [0.27, 0.50, 0.73]
ARM_SCREWS = [tuple(bez(t)) for t in ARM_SCREWS_T] + [(197.0, 100.5)]
DECK_M2 = (238.2, 112.6)


def arm_half(side):
    s = 1 if side == "R" else -1
    p = spline_prism(arm_outline(), 0, ARM_HW, 7.0)
    p = p.cut(box(-1, 40, -400, 100, 114.0, 200))
    p = safe(p, "fillet", ">X", [5.0, 4.0, 3.0])
    # recessed side pocket that follows the sweep
    pk = affinity.scale(smooth(ribbon(0.24, 0.80, lambda t: arm_w(t) - 15.0), 3, 3), -1, 1, origin=(0, 0))
    p = p.cut(spline_prism(pk, ARM_HW - 2.5, ARM_HW + 5, 6.0))
    # camera deck
    d = box(0, DECK_HW, -DECK_U[1], -DECK_U[0], DECK_V0, VD).edges("|Z and >X").fillet(9.0)
    d = safe(d, "fillet", lambda w: w.faces(">Z").edges("not(<X)"), [1.6, 1.2])
    d = safe(d, "chamfer", lambda w: w.faces("<Z").edges("not(<X)"), [1.6, 1.2])
    p = p.union(d)
    # wheel pocket, neck and captive flange groove
    p = p.cut(cz(18.2, 90, DECK_V0 + 0.0, 0, -SCREW_U))
    p = p.cut(cz(8.0, 100, 112, 0, -SCREW_U)).cut(cq.Workplane(obj=cq.Solid.makeCone(8.0, 10.2, 2.2, V3(0, -SCREW_U, 110.0))))
    p = p.cut(cz(10.2, 112.2, 114.0, 0, -SCREW_U)).cut(cz(3.45, 110, 130, 0, -SCREW_U))
    p = p.cut(box(-1, DECK_HW - 4, -DECK_U[1] + 4, -DECK_U[0] - 4, VD - 1.5, 130).edges("|Z and >X").fillet(5.5))
    # hub: pivot + index bolt
    iy, iz = -IDX_R * math.cos(math.radians(IDX_TH)), IDX_R * math.sin(math.radians(IDX_TH))
    p = p.cut(cx(M4C / 2, -1, 40, 0, 0)).cut(cx(M4C / 2, -1, 40, iy, iz))
    for (u, v) in ARM_SCREWS:
        if side == "R":
            p = p.cut(cx(M3C / 2, -1, 40, -u, v)).cut(cx(3.1, 8.3, 40, -u, v))
        else:
            p = p.cut(cx(M3I / 2, -1, 7.0, -u, v)).cut(cx(1.65, 6, 10.6, -u, v))
    u, v = DECK_M2
    if side == "R":
        p = p.cut(cx(1.2, -1, 40, -u, v)).cut(cx(2.1, 8.0, 40, -u, v))
    else:
        p = p.cut(cx(1.6, -1, 7.0, -u, v)).cut(cx(1.15, 6, 13.0, -u, v))
    # inserts for the optional camera stop (deck underside)
    p = p.cut(cz(M3I / 2, DECK_V0 - 1, DECK_V0 + 6.0, 23.0, -214.0))
    p = big(p)
    return p if s > 0 else p.mirror("YZ")


def to_world(w, el):
    return w.rotate((0, 0, 0), (1, 0, 0), -el).translate((0, PY, PZ))


# ------------------------------------------------------------------ knobs
def lobed(r, z0, z1, n=12, depth=1.5, cr=3.2):
    k = cz(r, z0, z1)
    for i in range(n):
        a = 2 * math.pi * i / n
        d = r - depth + cr
        k = k.cut(cz(cr, z0 - 1, z1 + 1, d * math.cos(a), d * math.sin(a)))
    k = safe(k, "chamfer", "<Z", [1.0, 0.7])
    return safe(k, "fillet", ">Z", [1.2, 0.8, 0.5]) if False else safe(k, "chamfer", ">Z", [1.4, 1.0, 0.6])


def lock_knob():
    """z=0 face seats on the ear; M4x50 head pressed in from the outside."""
    k = lobed(15.0, 0, 13.0)
    return k.cut(cz(2.1, -1, 20)).cut(cz(3.5, 3.0, 20)).cut(cz(5.0, 10.0, 20))


def thumbwheel():
    """1/4-20 x 3/4 hex bolt pressed in from below. z=0 is the wheel underside (V=98)."""
    w = lobed(17.0, 0, 10.2, n=16, depth=1.2, cr=2.6)
    w = w.union(cz(7.6, 9, 12.4)).union(cq.Workplane(obj=cq.Solid.makeCone(7.6, 9.6, 2.0, V3(0, 0, 12.3)))).union(cz(9.6, 14.3, 15.4))
    w = w.cut(cz(3.25, -1, 30)).cut(hexz(11.3, -1, BOLT_SEAT, 0, 0))
    return w.union(cz(3.5, BOLT_SEAT, BOLT_SEAT + 0.2)) if AS_PRINTED else w


WHEEL_V0 = 98.1


# ------------------------------------------------------------------ phone vise (arm frame)
def uv(pts):
    return Polygon([(-u, v) for u, v in pts])


def uvbox(u0, u1, v0, v1):
    return sbox(-u1, v0, -u0, v1)


def vise_profile():
    p = unary_union([uvbox(U_BODY, U_PHONE, 80.7, 132.0), uvbox(261, U_PHONE, 55, 90), uvbox(261, U_LIP + 5, 55, LEDGE_V), uvbox(U_LIP, U_LIP + 5, 55, 65.5)])
    p = p.buffer(5, 32).buffer(-5, 32).buffer(-2.0, 32).buffer(2.0, 32)
    return p.difference(uvbox(U_PHONE, U_LIP, LEDGE_V, 200))


def jaw_profile():
    p = uvbox(U_BODY, U_LIP + 5, *JAW_V)
    p = p.buffer(-11, 48).buffer(11, 48)
    return p.difference(uvbox(280, 310, 95.5, 107.5).buffer(6, 48)).buffer(-2.4, 32).buffer(2.4, 32)


def lip(x0, sgn):
    """Retaining lip on the screen side: 3.5 mm overhang with a 45 deg back face."""
    a, b_ = U_LIP - 3.5, U_LIP + 5.0
    pts = [(x0, a), (x0 + sgn * 3.5, U_LIP), (x0 + sgn * 3.5, b_ - 2.2), (x0 + sgn * 1.3, b_), (x0 - sgn * 4, b_), (x0 - sgn * 4, a)]
    l = cq.Workplane("XY").polyline([(x, -u) for x, u in pts]).close().extrude(JAW_V[1] - JAW_V[0] - 20).translate((0, 0, JAW_V[0] + 10))
    l = l.edges("|Y").edges(">Z or <Z").fillet(2.5) if False else l
    return l.cut(cq.Workplane("XY").box(30, 40, 28, centered=True).translate((x0, -U_LIP, 101.5)))


def vise_body():
    x0, x1 = XF - 12.0, XF + 56.0
    p = arcs_prism_yz(vise_profile(), x0, x1)
    p = safe(p, "fillet", ">X", [2.0, 1.5])
    # cable slot in the ledge: 45 deg sides so it prints with X vertical
    p = p.cut(cq.Workplane("XY").polyline([(-13, -268.3), (-6, -295), (6, -295), (20, -268.3)]).close().extrude(30).translate((0, 0, 45)) if False else
              cq.Workplane("XY").polyline([(-9, -271), (-9, -297), (35, -297), (9, -271)]).close().extrude(16).translate((0, 0, 50)))
    slab = safe(arcs_prism_yz(jaw_profile(), x0, XF), "chamfer", "<X", [3.0, 2.4, 1.6])
    p = p.union(slab).union(lip(XF, 1))
    # telescoping rail bore and clamp-screw bearing
    tu, tv, _ = TONGUE
    cav = box(x0 + 7.0, x1 + 5, -SCR_U - tu / 2 - 0.3, -SCR_U + tu / 2 + 0.3, SCR_V - tv / 2 - 0.3, SCR_V + tv / 2 + 0.3).edges("|X").fillet(4.0)
    p = p.cut(cav).cut(cx(6.3, x0 - 1, x0 + 8, -SCR_U, SCR_V))
    for s in (-1, 1):                                                        # 2x10 retaining pins, tangent to the screw neck
        p = p.cut(cy(1.03, -260.7, -U_BODY + 1, x0 + 3.6, SCR_V + s * 5.75))
    # shoe screws: M4x30 from the phone side
    for x in (-12.0, 12.0):
        p = p.cut(cy(M4C / 2, -270, -240, x, VD + 6.0)).cut(cy(3.9, -270, -262.5, x, VD + 6.0))
    # pad recesses
    p = p.cut(box(-36, 13.5, -269, -U_PHONE + 1.5, 86.0, 129.5).edges("|Y").fillet(2.5))
    p = p.cut(box(XF - 1.5, XF + 1, -280.0, -269.5, 75.0, 90.0)).cut(box(XF - 1.5, XF + 1, -280.0, -269.5, 114.0, 128.0))
    return big(p)


def vise_jaw(width):
    xj = XF + width
    p = arcs_prism_yz(jaw_profile(), xj, xj + 12.0)
    p = safe(p, "chamfer", ">X", [3.0, 2.4, 1.6])
    p = p.union(lip(xj, -1))
    tu, tv, tl = TONGUE
    t = box(xj - tl, xj + 1, -SCR_U - tu / 2, -SCR_U + tu / 2, SCR_V - tv / 2, SCR_V + tv / 2).edges("|X").fillet(3.7)
    p = p.union(t)
    p = p.cut(cx(6.45, xj - tl + 14, xj + 2, -SCR_U, SCR_V))
    p = p.cut(cx(4.75, xj - tl - 1, xj - tl + 15, -SCR_U, SCR_V))
    th = thread(6.3, 4.6, 24.0, 0.32).rotate((0, 0, 0), (0, 1, 0), 90).translate((xj - tl - 4, -SCR_U, SCR_V))
    p = p.cut(th.intersect(cx(8, xj - tl - 0.5, xj - tl + 14.5, -SCR_U, SCR_V)))
    p = p.cut(cq.Workplane("YZ", origin=(xj - tl - 0.01, 0, 0)).center(-SCR_U, SCR_V).circle(6.4).workplane(offset=1.7).circle(4.7).loft())
    p = p.cut(box(xj - 1, xj + 1.5, -280.0, -269.5, 75.0, 90.0)).cut(box(xj - 1, xj + 1.5, -280.0, -269.5, 114.0, 128.0))
    return big(p)


def thread(r_out, r_in, length, extra=0.0):
    """45 deg-flank thread ridge along +Z. 'extra' widens it for the internal cut."""
    h = r_out - r_in
    crest = 0.7 + extra
    root = crest + 2 * h * 0.62
    path = cq.Wire.makeHelix(PITCH, length, r_in)
    prof = cq.Workplane("XZ", origin=(0, 0, 0)).polyline([(r_in - 0.25, -root / 2), (r_out, -crest / 2), (r_out, crest / 2), (r_in - 0.25, root / 2)]).close()
    return prof.sweep(cq.Workplane(obj=path), isFrenet=True)


def clamp_screw():
    """Printed 12 x 4 screw with integral knob, knob on the bed. z=0 is the shoulder that seats on the vise wall."""
    k = lobed(14.0, -11.0, -0.0)
    core = cz(5.95, -1, 1.9).union(cz(4.6, 0, 64.0))
    core = core.union(cz(5.95, 5.6, 7.0)).union(cq.Workplane(obj=cq.Solid.makeCone(4.6, 5.95, 1.0, V3(0, 0, 4.7))))
    th = thread(5.95, 4.6, 52.0).translate((0, 0, 9.0))
    core = core.union(th.intersect(cz(8, 7.5, 63.0)))
    return k.union(core.faces(">Z").edges().chamfer(0.8))


def shoe():
    """Arca-profile (38 mm) quick-release shoe with a captive 1/4-20 nut."""
    pts = [(-19, 0), (19, 0), (19, 1.6), (15.9, 4.7), (15.9, 5.6), (19, 8.7), (19, 12), (-19, 12), (-19, 8.7), (-15.9, 5.6), (-15.9, 4.7), (-19, 1.6)]
    p = cq.Workplane("XZ").polyline(pts).close().extrude(36.0).translate((0, -207.2, VD + 0.0))
    p = p.faces("<Z").edges("|Y").chamfer(0.5).faces(">Z").edges().chamfer(1.0)
    p = p.cut(cz(3.4, 100, 140, 0, -SCREW_U)).cut(hexz(11.35, VD + 1.3, 140, 0, -SCREW_U))
    for x in (-12.0, 12.0):
        p = p.cut(cy(M4I / 2, -U_BODY - 1, -U_BODY + 12.0, x, VD + 6.0))
    return p


def camera_stop():
    """Optional: slides under the deck and rises behind it as a 4 mm anti-twist lip for box-shaped cameras."""
    v0, v1 = DECK_V0 - 4.2, DECK_V0 - 0.2
    p = box(-28, 28, -253.5, -244.0, v0, v1)
    for s in (-1, 1):
        p = p.union(box(18.6 if s > 0 else -27.4, 27.4 if s > 0 else -18.6, -250, -206, v0, v1))
    p = p.union(box(-28, 28, -253.5, -248.5, v0, VD + 4.0))
    p = safe(p, "fillet", lambda w: w.edges("|Z").edges("<Y or >Y"), [2.0, 1.4])
    for s in (-1, 1):
        p = p.cut(cq.Workplane("XY").slot2D(15.4, 3.4, 90).extrude(20).translate((s * 23.0, -216.0, v0 - 5)))
    return p


# ------------------------------------------------------------------ hardware + reference bodies
def bearing(r_axis="z"):
    o = cz(11, -3.5, 3.5).cut(cz(9.4, -4, 4)).edges().chamfer(0.3)
    i = cz(6.0, -3.5, 3.5).cut(cz(4.0, -4, 4)).edges().chamfer(0.3)
    sh = cz(9.4, -3.1, 3.1).cut(cz(6.0, -4, 4))
    return o.union(i).union(sh)


def shcs(d, L):
    """Socket head cap screw along -Z, seat at z=0, head above."""
    hd = {2: 3.8, 3: 5.5, 4: 7.0}[d]
    s = cz(d / 2, -L, 0).union(cz(hd / 2, 0, d).faces(">Z").edges().chamfer(0.3))
    k = {2: 1.5, 3: 2.5, 4: 3.0}[d]
    return s.cut(hexz(k, d * 0.45, d + 1, 0, 0))


def nut(d):
    af, t = {3: (5.5, 2.4), 4: (7.0, 3.2)}[d]
    return hexz(af, 0, t, 0, 0).cut(cz(d / 2, -1, 9))


def insert(d, L):
    od = {2: 3.2, 3: 4.2, 4: 6.0}[d]
    return cz(od / 2, 0, L).cut(cz(d / 2, -1, 99))


def along(w, axis):
    """Turn +Z of a hardware body onto an axis."""
    return {"+z": w, "-z": w.rotate((0, 0, 0), (1, 0, 0), 180), "+x": w.rotate((0, 0, 0), (0, 1, 0), 90), "-x": w.rotate((0, 0, 0), (0, 1, 0), -90),
            "+y": w.rotate((0, 0, 0), (1, 0, 0), -90), "-y": w.rotate((0, 0, 0), (1, 0, 0), 90)}[axis]


def motor():
    b = box(MX - 21.15, MX + 21.15, MY - 21.15, MY + 21.15, MOT_Z0, MOT_FACE).edges("|Z").chamfer(3.5)
    b = b.union(cz(11, MOT_FACE, MOT_FACE + 2, MX, MY))
    sh = cz(2.5, MOT_FACE + 2, MOT_FACE + 24, MX, MY)
    sh = sh.cut(box(-5, 5, MY + 2.0, MY + 9, MOT_FACE + 4, 99))
    for sx in (-1, 1):
        for sy in (-1, 1):
            b = b.cut(cz(1.5, MOT_FACE - 4.5, MOT_FACE + 1, MX + 15.5 * sx, MY + 15.5 * sy))
    return b.union(sh)


def static_items(front, rear):
    """(name, workplane, group) for everything that does not move with the arm or the platter."""
    it = [("P_Base_Front", front, "Printed Parts"), ("P_Base_Rear", rear, "Printed Parts"),
          ("P_Splice_Bar_R", splice_bar(), "Printed Parts"), ("P_Splice_Bar_L", splice_bar().mirror("YZ"), "Printed Parts"),
          ("P_Battery_Hatch", hatch(), "Printed Parts"), ("P_Motor_Deck", motor_deck(), "Printed Parts"),
          ("E_NEMA17", motor(), "Electronics"),
          ("E_Battery_Pack", box(-35.0, 35.0, -114.2, -59.0, 5.0, 45.0).edges().fillet(3), "Electronics"),
          ("E_ESP32", box(34.5, 61.5, 45, 96.5, 11, 12.6).union(box(38, 58, 52, 72, 8, 11.0)).union(box(43.5, 52.5, 90.5, 98.0, 7.8, 11)).cut(box(30, 65, 44, 50, 0, 11)), "Electronics"),
          ("E_LM2596", box(-55, -34, 48, 91, 6.6, 8.2).union(box(-51, -39, 62, 76, 8.2, 16)), "Electronics"),
          ("E_A4988", box(-56, -41, 18, 38, 6.6, 8.2).union(box(-53, -44, 24, 33, 8.2, 14)), "Electronics"),
          ("E_Cap_1000uF", cz(5, 5, 25, -30, 24), "Electronics"),
          ("E_DC_Jack", cy(5.5, 95, 118, -USB_X, 11.5), "Electronics")]
    for a in ROLLERS_REAR + ROLLERS_FRONT:
        it.append((f"P_Axle_Pin_{a}", axle_pin(a), "Printed Parts"))
        it.append((f"B_608ZZ_{a}", rot_z(bearing().rotate((0, 0, 0), (0, 1, 0), 90).translate((ROLLER_R, 0, ROLLER_CZ)), a), "Bearings"))
    it.append(("B_608ZZ_pilot", bearing().translate((0, 0, 51.5)), "Bearings"))
    n = 0
    def add(w, nm, g):
        nonlocal n
        n += 1
        it.append((f"{nm}_{n:02d}", w, g))
    for s in (-1, 1):
        for y in POST_Y:
            add(shcs(3, 12).translate((s * POST_X, y, MOT_FACE + DECK_T)), "H_M3x12", "Fasteners")
            add(insert(3, 6).translate((s * POST_X, y, MOT_FACE - 6)), "I_M3x6", "Inserts")
        for sy in (-1, 1):
            add(shcs(3, 8).translate((s * 15.5, MY + sy * 15.5, MOT_FACE + 3.5)), "H_M3x8", "Fasteners")
        for x in SPLICE_X:
            for y in SPLICE_Y:
                add(along(shcs(3, 12), "-z").translate((s * x, y, 3.2)), "H_M3x12", "Fasteners")
                add(nut(3).translate((s * x, y, 11.0)), "H_M3_nut", "Fasteners")
    for (x, y) in hatch_screws():
        add(along(shcs(3, 8), "-z").translate((x, y, 3.2)), "H_M3x8", "Fasteners")
        add(insert(3, 6).translate((x, y, 5.1)), "I_M3x6", "Inserts")
    for (x, z) in DOWELS:
        add(cy(3.0, SPLIT_Y - 15, SPLIT_Y + 15, x, z), "H_Dowel_6x30", "Fasteners")
    for (x, y) in FEET:
        add(cz(FOOT_R, -0.6, 1.0, x, y), "F_Foot_Pad", "Pads")
    # pivot bolt M4x45, head in the +X ear
    add(along(shcs(4, 45), "+x").translate((EAR_HW - 4.2, PY, PZ)), "H_M4x45", "Fasteners")
    add(along(nut(4).rotate((0, 0, 0), (0, 0, 1), 30), "-x").translate((-EAR_HW + 6.8, PY, PZ)), "H_M4_nut", "Fasteners")
    for el in ELEVATIONS:
        y, z = idx_yz(el)
        add(along(nut(4).rotate((0, 0, 0), (0, 0, 1), 30), "-x").translate((-EAR_HW + 7.0, y, z)), "H_M4_nut", "Fasteners")
    return it


def platter_items():
    return [("P_Platter_240mm", platter(), "Printed Parts"), ("P_Pilot_Pin", pilot_pin(), "Printed Parts")]


def drive_items():
    return [("P_Pinion_20T", pinion(), "Printed Parts"),
            ("H_M3x6_grub", cy(1.5, 2.1, 8.1, 0, 57.0).translate((MX, MY, 0)), "Fasteners")]


def lock_items(el):
    y, z = idx_yz(el)
    return [("P_Lock_Knob", along(lock_knob(), "+x").translate((EAR_HW, y, z)), "Printed Parts"),
            ("H_M4x50_index", along(shcs(4, 50), "+x").translate((EAR_HW + 3.0, y, z)), "Fasteners")]


def arm_items():
    """Arm frame."""
    it = [("P_Arm_R", arm_half("R"), "Printed Parts"), ("P_Arm_L", arm_half("L"), "Printed Parts"),
          ("P_Thumbwheel", thumbwheel().translate((0, -SCREW_U, WHEEL_V0)), "Printed Parts"),
          ("H_UNC_1/4-20x3/4_hex_bolt".replace("/", "_"), hexz(11.1, -4.1, 0, 0, 0).union(cz(3.17, 0, 19.05)).translate((0, -SCREW_U, WHEEL_V0 + BOLT_SEAT)), "Fasteners"),
          ("F_Deck_Pad", box(-DECK_HW + 4.2, DECK_HW - 4.2, -DECK_U[1] + 4.2, -DECK_U[0] - 4.2, VD - 1.5, VD).edges("|Z").fillet(5.3).cut(cz(7, 100, 130, 0, -SCREW_U)), "Pads")]
    for i, (u, v) in enumerate(ARM_SCREWS):
        it.append((f"H_M3x18_arm_{i+1}", along(shcs(3, 18), "+x").translate((8.3, -u, v)), "Fasteners"))
        it.append((f"I_M3x6_arm_{i+1}", along(insert(3, 6), "-x").translate((-0.2, -u, v)), "Inserts"))
    u, v = DECK_M2
    it.append(("H_M2x20_deck", along(shcs(2, 20), "+x").translate((8.0, -u, v)), "Fasteners"))
    it.append(("I_M2x6_deck", along(insert(2, 6), "-x").translate((-0.2, -u, v)), "Inserts"))
    for s in (-1, 1):
        it.append((f"I_M3x6_stop_{s}", insert(3, 5.8).translate((s * 23.0, -214.0, DECK_V0)), "Inserts"))
    return it


def screw_phase(width):
    """Rotation that puts the screw ridge into the jaw thread at this opening."""
    x_screw = XF - 12.0 + 9.0
    x_jaw = XF + width - TONGUE[2] - 4.0
    return ((x_jaw - x_screw) / PITCH % 1.0) * 360.0


def vise_items(width=78.0):
    x0 = XF - 12.0
    xj = XF + width
    scr = clamp_screw().rotate((0, 0, 0), (0, 0, 1), -screw_phase(width))
    it = [("P_Vise_Body", vise_body(), "Printed Parts"), ("P_Vise_Jaw", vise_jaw(width), "Printed Parts"),
          ("P_Clamp_Screw", along(scr, "+x").translate((x0 - 0.15, -SCR_U, SCR_V)), "Printed Parts"),
          ("P_Vise_Shoe", shoe(), "Printed Parts"),
          ("H_UNC_1_4-20_nut", hexz(11.1, 0, 5.5, 0, 0).cut(cz(3.2, -1, 9)).translate((0, -SCREW_U, VD + 1.35)), "Fasteners"),
          ("F_Pad_Back", box(-35.8, 13.3, -U_PHONE - 0.4, -U_PHONE + 1.5, 86.2, 129.3).edges("|Y").fillet(2.3), "Pads")]
    for i, x in enumerate((-12.0, 12.0)):
        it.append((f"H_M4x30_shoe_{i+1}", along(shcs(4, 30), "-y").translate((x, -262.5, VD + 6.0)), "Fasteners"))
        it.append((f"I_M4x8_shoe_{i+1}", along(insert(4, 8), "+y").translate((x, -U_BODY + 0.4, VD + 6.0)), "Inserts"))
    for s in (-1, 1):
        it.append((f"H_Dowel_2x10_{s}", cy(1.0, -260.6, -250.6, x0 + 3.6, SCR_V + s * 5.75), "Fasteners"))
    for k, (v0, v1) in enumerate(((75.2, 89.8), (114.2, 127.8))):
        it.append((f"F_Pad_Fixed_{k+1}", box(XF - 1.5, XF + 0.4, -279.8, -269.7, v0, v1), "Pads"))
        it.append((f"F_Pad_Jaw_{k+1}", box(xj - 0.4, xj + 1.5, -279.8, -269.7, v0, v1), "Pads"))
    return it


def stop_items():
    it = [("P_Camera_Stop", camera_stop(), "Printed Parts")]
    for s in (-1, 1):
        it.append((f"H_M3x8_stop_{s}", along(shcs(3, 8), "-z").translate((s * 23.0, -214.0, DECK_V0 - 4.3)), "Fasteners"))
    return it


def phone(width=78.0, length=160.0, thick=11.0):
    """Dummy smartphone in a case, back against the pads, lens looking along -U (at the object)."""
    x0, x1 = XF + 0.45, XF + width - 0.45
    u0 = U_PHONE + 0.45
    b = box(x0, x1, -(u0 + thick), -u0, LEDGE_V + 0.05, LEDGE_V + length).edges("|Y").fillet(11).edges("|X or |Z").fillet(1.2) if False else \
        box(x0, x1, -(u0 + thick), -u0, LEDGE_V + 0.05, LEDGE_V + length).edges("|Y").fillet(11)
    b = safe(b, "fillet", "%LINE and (>Y or <Y)", [1.5]) if False else b.faces("<Y or >Y").edges().fillet(2.0)
    scr = box(x0 + 3.5, x1 - 3.5, -(u0 + thick + 0.05), -(u0 + thick - 0.25), LEDGE_V + 3.5, LEDGE_V + length - 3.5).edges("|Y").fillet(8)
    b = b.cut(scr)
    top = LEDGE_V + length
    bump = box(x0 + 5, x0 + 41, -u0 - 1, -u0 + 2.0, top - 42, top - 5).edges("|Y").fillet(9)
    lens = None
    for (dx, dz) in ((14.5, 14.5), (14.5, 32.0), (31.0, 23.5)):
        l = cy(7.0, -u0 + 1, -u0 + 3.6, x0 + dx, top - dz + 1)
        lens = l if lens is None else lens.union(l)
    return [("X_Phone", b, "Reference"), ("X_Phone_Screen", scr, "Reference"), ("X_Phone_Bump", bump.cut(b).cut(lens), "Reference"), ("X_Phone_Lens", lens.cut(b), "Reference")]


CAM_BODY = (122.0, 44.0, 78.0)


def camera():
    """Dummy mirrorless: 122 x 44 x 78 body, 62 mm lens, screw 22 mm in front of the back face."""
    w, d, h = CAM_BODY
    v = VD + 0.05
    u1 = SCREW_U + 21.5
    b = box(-w / 2, w / 2, -u1, -u1 + d, v, v + h * 0.80).edges("|Z").fillet(7)
    b = b.union(cq.Workplane("XY").rect(44, d - 6).workplane(offset=h * 0.24).rect(28, d - 16).loft().translate((0, -u1 + d / 2, v + h * 0.78)))
    b = b.union(box(-w / 2 - 1, -w / 2 + 24, -u1 + 2, -u1 + d + 9, v + 0.0, v + h * 0.80).edges("|Z").fillet(8))
    b = b.faces(">Z").edges().fillet(1.0)
    b = b.cut(cz(3.3, v - 1, v + 6.5, 0, -SCREW_U))
    vl = v + 36.0
    lens = cy(31, -u1 + d, -u1 + d + 14, 8, vl).union(cy(29, -u1 + d + 14, -u1 + d + 44, 8, vl)).union(cy(31, -u1 + d + 44, -u1 + d + 58, 8, vl))
    lens = lens.cut(cy(26, -u1 + d + 55, -u1 + d + 60, 8, vl))
    ring = cy(29.8, -u1 + d + 19, -u1 + d + 39, 8, vl).cut(cy(29, -u1 + d, -u1 + d + 60, 8, vl))
    glass = cy(26, -u1 + d + 53, -u1 + d + 55, 8, vl)
    dial = cz(8, v + h * 0.80, v + h * 0.80 + 6, 44, -u1 + d / 2).union(cz(5, v + h * 0.80, v + h * 0.80 + 5, -48, -u1 + d + 1))
    return [("X_Camera", b.cut(lens), "Reference"), ("X_Camera_Lens", lens.cut(glass), "Reference"), ("X_Camera_Ring", ring, "Reference"), ("X_Camera_Glass", glass, "Reference"), ("X_Camera_Dial", dial, "Reference")]


def frame_to_world(items, el):
    return [(n, to_world(w, el), g) for n, w, g in items]
