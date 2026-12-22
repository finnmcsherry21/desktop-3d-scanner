#!/usr/bin/env python3
"""Ø240 mm printable ArUco calibration mat for the turntable platter.

* 12 x DICT_4X4_50 markers (IDs 0..11), marker side 22.00 mm, centres on an exact R = 102.00 mm circle
* 100.00 mm verification ruler bar (10 mm ticks) across the lower part of the mat
* matte, non-repeating speckle field in the centre for photogrammetry feature matching
* outer ring outline Ø240.00 mm + centre crosshair
Outputs docs/calibration_mat_240mm.png (600 dpi) and docs/calibration_mat_240mm.pdf (exact metric page).
Print at 100% scale ("Actual size"), then verify the ruler bar measures 100.0 mm with calipers.
"""
import math
from pathlib import Path
import numpy as np
import cv2
from PIL import Image
from reportlab.pdfgen import canvas
from reportlab.lib.units import mm

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
DOCS.mkdir(exist_ok=True)

D = 240.0
R_MARK = 102.0
MARK = 22.0
N = 12
DPI = 600
PX_PER_MM = DPI / 25.4


def main():
    size_px = int(round(D * PX_PER_MM))
    img = np.full((size_px, size_px), 255, np.uint8)
    c = size_px / 2.0

    def P(x_mm, y_mm):
        return int(round(c + x_mm * PX_PER_MM)), int(round(c - y_mm * PX_PER_MM))

    # speckles in centre (r < 84 mm), deterministic
    rng = np.random.default_rng(2026)
    n_sp = 9000
    rr = 84.0 * np.sqrt(rng.random(n_sp))
    aa = rng.random(n_sp) * 2 * math.pi
    for r, a, s, g in zip(rr, aa, rng.uniform(0.35, 1.1, n_sp), rng.integers(0, 110, n_sp)):
        x, y = P(r * math.cos(a), r * math.sin(a))
        cv2.circle(img, (x, y), max(1, int(round(s * PX_PER_MM / 2))), int(g), -1, lineType=cv2.LINE_AA)

    # markers
    dic = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    m_px = int(round(MARK * PX_PER_MM))
    centres = []
    for i in range(N):
        ang = math.radians(90.0 - i * 360.0 / N)
        cx, cy = R_MARK * math.cos(ang), R_MARK * math.sin(ang)
        centres.append((i, cx, cy))
        mk = cv2.aruco.generateImageMarker(dic, i, m_px)
        # white quiet zone around marker
        q = int(round(2.0 * PX_PER_MM))
        px, py = P(cx, cy)
        x0, y0 = px - m_px // 2, py - m_px // 2
        cv2.rectangle(img, (x0 - q, y0 - q), (x0 + m_px + q, y0 + m_px + q), 255, -1)
        img[y0:y0 + m_px, x0:x0 + m_px] = mk
        # small ID label outside marker
        lx, ly = P((R_MARK + MARK / 2 + 4.5) * math.cos(ang), (R_MARK + MARK / 2 + 4.5) * math.sin(ang))
        cv2.putText(img, str(i), (lx - 8, ly + 8), cv2.FONT_HERSHEY_SIMPLEX, 0.9, 90, 2, cv2.LINE_AA)

    # centre crosshair
    for (x1, y1, x2, y2) in [(-8, 0, 8, 0), (0, -8, 0, 8)]:
        cv2.line(img, P(x1, y1), P(x2, y2), 0, 3, cv2.LINE_AA)
    cv2.circle(img, P(0, 0), int(round(3 * PX_PER_MM)), 255, -1)
    cv2.circle(img, P(0, 0), int(round(3 * PX_PER_MM)), 0, 2, cv2.LINE_AA)

    # 100 mm ruler bar at y = -70 mm (inside speckle area -> clear a white strip)
    ry = -66.0
    cv2.rectangle(img, P(-58, ry + 9), P(58, ry - 7), 255, -1)
    cv2.line(img, P(-50, ry), P(50, ry), 0, 3, cv2.LINE_AA)
    for k in range(11):
        x = -50 + 10 * k
        h = 5.0 if k % 5 == 0 else 3.0
        cv2.line(img, P(x, ry), P(x, ry + h), 0, 3, cv2.LINE_AA)
    tx, ty = P(-31, ry - 2.5)
    cv2.putText(img, "100 mm verification bar (10 mm ticks)", (tx, ty), cv2.FONT_HERSHEY_SIMPLEX, 0.8, 0, 2, cv2.LINE_AA)

    # outer outline Ø240 and inner ring guide
    cv2.circle(img, P(0, 0), int(round(D / 2 * PX_PER_MM)) - 2, 0, 3, cv2.LINE_AA)
    cv2.circle(img, P(0, 0), int(round(R_MARK * PX_PER_MM)), 170, 1, cv2.LINE_AA)

    out_png = DOCS / "calibration_mat_240mm.png"
    Image.fromarray(img).save(out_png, dpi=(DPI, DPI))

    # PDF: Letter page? Use A4 landscape is too small for 240? A4 is 210x297 -> 240 doesn't fit.
    # Use a custom 250 x 250 mm page so the mat prints 1:1 on wide-format, or tile on Letter.
    out_pdf = DOCS / "calibration_mat_240mm.pdf"
    page = 250.0
    cv = canvas.Canvas(str(out_pdf), pagesize=(page * mm, page * mm))
    cv.drawImage(str(out_png), 5 * mm, 5 * mm, D * mm, D * mm)
    cv.setFont("Helvetica", 6)
    cv.drawString(5 * mm, 2 * mm, "Desktop 3D scanner calibration mat - print at 100% (Actual size). Verify 100 mm bar.")
    cv.showPage()
    # tiled US Letter LANDSCAPE pages (2 rows x 1 col) with 12 mm overlap for home printers
    LW, LH = 279.4, 215.9
    margin = 8.0
    overlap = 12.0
    tile_w, tile_h = LW - 2 * margin, LH - 2 * margin - 6
    step_y = tile_h - overlap
    ny = math.ceil((D - overlap) / step_y)
    y_start = (D - (step_y * (ny - 1) + tile_h)) / 2.0   # mat coords of first tile top offset
    for iy in range(ny):
        cv.setPageSize((LW * mm, LH * mm))
        cv.saveState()
        pth = cv.beginPath()
        pth.rect(margin * mm, margin * mm, tile_w * mm, tile_h * mm)
        cv.clipPath(pth, stroke=0)
        ox = margin + (tile_w - D) / 2.0
        # top of tile iy in mat coordinates (from top): iy*step_y
        top_mat = iy * step_y
        oy = margin + tile_h - (D - top_mat)
        cv.drawImage(str(out_png), ox * mm, oy * mm, D * mm, D * mm)
        cv.restoreState()
        cv.setLineWidth(0.3)
        cv.rect(margin * mm, margin * mm, tile_w * mm, tile_h * mm)
        cv.setFont("Helvetica", 8)
        cv.drawString(margin * mm, (LH - margin + 1) * mm,
                      f"Letter landscape tile {iy+1}/{ny} - print at 100% (Actual size) - tiles overlap 12 mm; join, trim to the circle, verify the 100 mm bar")
        cv.showPage()
    cv.save()
    print("wrote", out_png, out_pdf, "letter tiles", ny)

    # detection self-test
    det = cv2.aruco.ArucoDetector(dic, cv2.aruco.DetectorParameters())
    corners, ids, _ = det.detectMarkers(img)
    ids = sorted(int(i) for i in ids.flatten()) if ids is not None else []
    print("detected ids", ids)
    # verify marker centre radius
    rs = []
    if corners is not None:
        for cc in corners:
            m = cc.reshape(4, 2).mean(axis=0)
            rs.append(math.hypot(m[0] - c, m[1] - c) / PX_PER_MM)
    print("marker centre radii mm: min %.3f max %.3f" % (min(rs), max(rs)))


if __name__ == "__main__":
    main()
