"""Involute gear geometry (module m, 20 deg pressure angle) as DIRECT 2D closed polygons.

Both the external 20T pinion and the 100T internal ring gear are built from analytical
involute flank points -> one closed polygon wire each -> ONE extrusion. No 3D boolean
loops are used to cut teeth (only the pinion's D-bore / hub use trivial primitives).

Conventions
-----------
* External pinion tooth #0 is centred on +X.
* Internal ring: a tooth SPACE is centred on +X (so the pinion at (+60, 0) meshes when
  its inward tooth points at the ring centre).
* Backlash: the pinion tooth thickness is reduced by BACKLASH (0.30 mm at the pitch circle,
  0.15 mm per flank); the ring keeps nominal tooth/space widths.
"""
import math
import numpy as np

ALPHA = math.radians(20.0)


def inv(a):
    return np.tan(a) - a


def external_gear_points(m, z, backlash=0.0, n_flank=14, clearance=0.25):
    """Closed outline of an external involute gear (CCW)."""
    rp = m * z / 2.0
    rb = rp * math.cos(ALPHA)
    ra = rp + m
    rf = rp - m * (1.0 + clearance)
    # half tooth angle at pitch circle, thinned by backlash/2 per flank
    psi_p = (math.pi * m / 4.0 - backlash / 2.0) / rp
    pitch = 2 * math.pi / z
    pts = []
    r_start = max(rb, rf)
    for k in range(z):
        c = k * pitch
        t_max = math.sqrt((ra / rb) ** 2 - 1)
        t_min = math.sqrt(max((r_start / rb) ** 2 - 1, 0))
        ts = np.linspace(t_min, t_max, n_flank)

        def flank(sign):
            out = []
            for t in ts:
                r = rb * math.sqrt(1 + t * t)
                a_r = math.acos(rb / r)
                off = psi_p + inv(ALPHA) - inv(a_r)
                ang = c + sign * off
                out.append((r * math.cos(ang), r * math.sin(ang)))
            return out

        lower = flank(-1)   # clockwise-side flank
        upper = flank(+1)
        # root arc -> radial line to base circle (if rf < rb)
        if rf < rb:
            a_rb = c - (psi_p + inv(ALPHA))
            pts.append((rf * math.cos(a_rb), rf * math.sin(a_rb)))
        pts.extend(lower)
        a_tip_lo = c - (psi_p + inv(ALPHA) - inv(math.acos(rb / ra)))
        a_tip_up = c + (psi_p + inv(ALPHA) - inv(math.acos(rb / ra)))
        for a in np.linspace(a_tip_lo, a_tip_up, 4)[1:-1]:
            pts.append((ra * math.cos(a), ra * math.sin(a)))
        pts.extend(reversed(upper))
        if rf < rb:
            a_rb = c + (psi_p + inv(ALPHA))
            pts.append((rf * math.cos(a_rb), rf * math.sin(a_rb)))
        # root arc to next tooth
        a_root_end = c + pitch - (psi_p + inv(ALPHA))
        a_root_beg = c + (psi_p + inv(ALPHA))
        for a in np.linspace(a_root_beg, a_root_end, 4)[1:-1]:
            pts.append((rf * math.cos(a), rf * math.sin(a)))
    return _dedupe(pts)


def internal_ring_profile_points(m, z, backlash=0.0, n_flank=14, clearance=0.25):
    """Closed toothed INNER boundary of an internal ring gear (CCW).

    Internal gear: tip (addendum) circle is INSIDE the pitch circle (ra = rp - m),
    root circle is OUTSIDE (rf = rp + 1.25 m). A tooth SPACE is centred on angle 0.
    Half-space angle at pitch circle = pi/(2z) (+ backlash share).
    """
    rp = m * z / 2.0
    rb = rp * math.cos(ALPHA)
    ra = rp - m                      # internal tip radius (innermost)
    rf = rp + m * (1.0 + clearance)  # internal root radius (outermost)
    # half tooth-space angle at pitch circle
    eta_p = (math.pi * m / 4.0 + backlash / 2.0) / rp
    pitch = 2 * math.pi / z
    r_inv_start = max(rb, ra)
    pts = []
    for k in range(z):
        c = k * pitch  # centre of space k
        # space boundary: going CCW, the flank on the - side of the space goes from root to tip
        t_max = math.sqrt((rf / rb) ** 2 - 1)
        t_min = math.sqrt(max((r_inv_start / rb) ** 2 - 1, 0))
        ts = np.linspace(t_min, t_max, n_flank)

        def flank_angle_mag(r):
            a_r = math.acos(min(1.0, rb / r))
            # involute: space half angle grows with radius for internal gear
            return eta_p - inv(ALPHA) + inv(a_r)

        # CCW traversal: start at root on the negative side of space k, go inward to tip,
        # across the tip arc of the TOOTH? Order along boundary:
        # root arc (bottom of space) -> flank down to tip -> tip arc (tooth top) -> flank up to root
        # We'll traverse: along space root from its - edge to + edge? Choose direction CCW.
        # CCW means angle increasing.
        # Sequence per pitch, starting at space k negative root edge:
        #  1. flank from root (rf) down to tip (ra) on negative side of space k   (radius decreasing)
        #  2. tip arc across tooth? No: negative side of space k is the positive side of tooth k-? 
        # Let's define: space k spans [-eta, +eta] around c. Tooth between space k and k+1.
        # CCW: root(-edge of space k) -> inward along flank -> tip -> tip arc across space k -> tip -> outward flank -> root(+edge) -> root arc across tooth -> next.
        neg_root = [(rf * math.cos(c - flank_angle_mag(rf)), rf * math.sin(c - flank_angle_mag(rf)))]
        inward = []
        for t in ts[::-1]:
            r = rb * math.sqrt(1 + t * t)
            a = c - flank_angle_mag(r)
            inward.append((r * math.cos(a), r * math.sin(a)))
        if ra < rb:  # radial extension from base circle to tip circle
            a_rb = c - flank_angle_mag(rb)
            inward.append((ra * math.cos(a_rb), ra * math.sin(a_rb)))
        # tip arc across the SPACE from negative to positive side
        a_tip_neg = c - (flank_angle_mag(r_inv_start) if ra >= rb else flank_angle_mag(rb))
        a_tip_pos = c + (flank_angle_mag(r_inv_start) if ra >= rb else flank_angle_mag(rb))
        tip_arc = [(ra * math.cos(a), ra * math.sin(a)) for a in np.linspace(a_tip_neg, a_tip_pos, 5)[1:-1]]
        outward = []
        for t in ts:
            r = rb * math.sqrt(1 + t * t)
            a = c + flank_angle_mag(r)
            outward.append((r * math.cos(a), r * math.sin(a)))
        if ra < rb:
            a_rb = c + flank_angle_mag(rb)
            outward.insert(0, (ra * math.cos(a_rb), ra * math.sin(a_rb)))
        # root arc across the TOOTH to the negative edge of space k+1
        a_root_pos = c + flank_angle_mag(rf)
        a_root_next_neg = c + pitch - flank_angle_mag(rf)
        root_arc = [(rf * math.cos(a), rf * math.sin(a)) for a in np.linspace(a_root_pos, a_root_next_neg, 5)[1:-1]]
        pts.extend(neg_root)
        pts.extend(inward)
        pts.extend(tip_arc)
        pts.extend(outward)
        pts.extend(root_arc)
    return _dedupe(pts)


def _dedupe(pts, tol=1e-7):
    out = []
    for p in pts:
        if not out or (abs(p[0] - out[-1][0]) > tol or abs(p[1] - out[-1][1]) > tol):
            out.append((float(p[0]), float(p[1])))
    if len(out) > 1 and abs(out[0][0] - out[-1][0]) < tol and abs(out[0][1] - out[-1][1]) < tol:
        out.pop()
    return out


def dflat_hole_points(bore_d=5.0, flat_from_center=2.0, n=48):
    """NEMA 17 shaft bore: 5.0 mm dia with flat, flat at 2.0 mm from centre (4.5 mm across)."""
    # circumscribed polygon so the polygonal bore fully contains the nominal Ø5.00 shaft
    r = (bore_d / 2.0) / math.cos(math.pi / n)
    a0 = math.acos(flat_from_center / (bore_d / 2.0))
    pts = []
    for a in np.linspace(a0, 2 * math.pi - a0, n):
        pts.append((r * math.cos(a), r * math.sin(a)))
    return pts


