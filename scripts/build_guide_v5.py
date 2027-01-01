#!/usr/bin/env python3
"""Generate IKEA-style Assembly Guide PDF V5 for Desktop 3D Scanner V5."""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
import matplotlib.image as mpimg
import matplotlib.patches as patches

ROOT = Path(__file__).resolve().parents[1]
OUT_PDF = ROOT / "docs" / "ASSEMBLY_GUIDE_V5.pdf"

def add_header(fig, step_num, title, subtitle):
    fig.patch.set_facecolor("#ffffff")
    ax_h = fig.add_axes([0.04, 0.90, 0.92, 0.08])
    ax_h.axis("off")
    if step_num:
        ax_h.add_patch(patches.FancyBboxPatch((0.0, 0.12), 0.09, 0.76, boxstyle="round,pad=0.02", fc="#0f172a", ec="none"))
        ax_h.text(0.045, 0.50, step_num, color="white", fontsize=16, fontweight="bold", ha="center", va="center")
        x0 = 0.115
    else:
        x0 = 0.0
    ax_h.text(x0, 0.65, title, color="#0f172a", fontsize=16, fontweight="bold", va="center")
    ax_h.text(x0, 0.22, subtitle, color="#475569", fontsize=10, va="center")
    ax_h.plot([0, 1], [0.02, 0.02], color="#cbd5e1", lw=1.2)

def add_img(fig, rect, path):
    ax = fig.add_axes(rect)
    ax.axis("off")
    img = mpimg.imread(str(path))
    ax.imshow(img)
    return ax

def add_box(fig, rect, title, bullets, bg="#f8fafc", ec="#cbd5e1"):
    ax = fig.add_axes(rect)
    ax.axis("off")
    ax.add_patch(patches.FancyBboxPatch((0, 0), 1, 1, boxstyle="round,pad=0.02", fc=bg, ec=ec, lw=1.0))
    ax.text(0.03, 0.90, title, fontsize=10.5, fontweight="bold", color="#0f172a", va="top")
    y = 0.76
    for b in bullets:
        ax.text(0.03, y, f"•  {b}", fontsize=8.8, color="#1e293b", va="top", wrap=True)
        y -= 0.135 if len(bullets) <= 6 else 0.115

def main():
    with PdfPages(OUT_PDF) as pdf:
        # Page 1: Cover
        fig = plt.figure(figsize=(11, 8.5))
        add_header(fig, "V5", "Desktop 3D Scanner — Assembly Guide", "Bambu P2S PLA (No Supports) | Dual-608ZZ Retained Platter | Sub-mm Calibrated Photogrammetry")
        add_img(fig, [0.04, 0.26, 0.62, 0.61], ROOT / "CAD" / "Assembly_V5.png")
        add_box(fig, [0.68, 0.48, 0.28, 0.39], "Tools Needed", [
            "Hex keys: 1.5, 2.5, 3.0 mm",
            "Soldering iron + M2/M3/M4 insert tips",
            "Digital calipers (for mat 100 mm bar)",
            "Multimeter (preset 5.00 V & 0.40 V)",
            "Wire stripper & glue stick",
        ])
        add_box(fig, [0.68, 0.26, 0.28, 0.19], "Step 0 — Print Fit Coupon First!", [
            "Print P_Fit_Coupon_V5 (~20 min)",
            "Test 608ZZ fit (22.0/22.1/22.2 mm)",
            "Tune XY Hole Comp in Bambu Studio",
        ], bg="#fff7ed", ec="#fb923c")
        add_box(fig, [0.04, 0.04, 0.92, 0.19], "V5 Highlights & Specifications", [
            "Dual-608ZZ axially retained center spindle: holds >5.0 kg anywhere on the 240 mm platter (0 lift, SF 32x @ 2 kg off-center)",
            "Sub-mm accuracy: 0.376 mm 95% bound (36 photos/pass) or 0.318 mm (60/pass) with caliper-verified --measured-ruler-mm",
            "Safety: 5 A inline blade fuse on 12 V battery + lead, 36.4 C max motor deck, Firmware V5.0 +5 deg backlash pre-wind & live ABORT",
        ], bg="#f0fdf4", ec="#86efac")
        pdf.savefig(fig); plt.close(fig)

        # Page 2: Exploded View & Hardware Check
        fig = plt.figure(figsize=(11, 8.5))
        add_header(fig, "0", "Exploded View & Hardware Checklist", "Verify all 28 printed parts (6 plates) and fasteners before assembly — Buy total: $35.96 (4 Buy / 32 Have)")
        add_img(fig, [0.04, 0.24, 0.92, 0.64], ROOT / "CAD" / "Assembly_Exploded_V5.png")
        add_box(fig, [0.04, 0.04, 0.45, 0.18], "Bearings, Inserts & Pins", [
            "8x 608ZZ bearings (6 rollers + 2 center spindle)",
            "14x M3x6x4.2, 3x M4x8x6, 1x M2x6x3.2 brass inserts",
            "2x 6x30 mm dowels (base), 2x 2x10 mm dowels (vise)",
        ])
        add_box(fig, [0.51, 0.04, 0.45, 0.18], "Bolts, Nuts, Washers & Electronics", [
            "M3: 10x M3x8, 12x M3x12, 4x M3x18, 1x grub, 8x nut",
            "M4: 2x M4x30, 1x M4x40+washer, 1x M4x45, 1x M4x50, 5x nut",
            "1/4-20x3/4 bolt+nut | ESP32, A4988, LM2596, 5A fuse, 1000 uF",
        ])
        pdf.savefig(fig); plt.close(fig)

        # Page 3: Step 1 & Step 2 — Base + V5 Dual-608ZZ Retained Center Spindle
        fig = plt.figure(figsize=(11, 8.5))
        add_header(fig, "1-2", "Base Halves, Inserts & V5 Dual-608ZZ Retained Spindle", "Zero-overhang center boss captures both 608ZZ outer rings; M4x40 steel bolt retains the platter")
        add_img(fig, [0.04, 0.22, 0.56, 0.65], ROOT / "docs" / "spindle_section_V5.png")
        add_box(fig, [0.62, 0.53, 0.34, 0.34], "Step 1 — Inserts & Base Splice", [
            "Melt 18 brass inserts flush (iron ~225 C)",
            "Don't miss 2x M3x6 on spindle ears & 1x M4x8 in platter hub!",
            "Join Base_Front + Base_Rear on 2x 6x30 dowels",
            "Bolt 2x P_Splice_Bar with 8x M3x12 + 8x M3 nuts",
            "Stick 6x 12x2 mm rubber feet into base pockets",
        ])
        add_box(fig, [0.62, 0.22, 0.34, 0.29], "Step 2 — Dual-608ZZ Spindle Stack", [
            "1. Drop lower 608ZZ onto Z=36 mm boss shelf",
            "2. Drop P_Outer_Spacer + P_Inner_Spacer (5 mm)",
            "3. Drop upper 608ZZ flush with Z=55 mm",
            "4. Bolt P_Bearing_Cap_V5 with 2x M3x8 screws",
            "5. Slide P_Pilot_Pin_V5 sleeve down into bearings",
        ], bg="#fff7ed", ec="#fb923c")
        add_box(fig, [0.04, 0.04, 0.92, 0.16], "Step 3 — Rollers, Motor Deck & Platter Retention", [
            "Press 6x 608ZZ rollers into base forks with 6x P_Axle_Pin_V5; bolt NEMA 17 + P_Pinion_20T (M3 grub on D-flat) to P_Motor_Deck (4x M3x8 + 4x M3x12)",
            "Seat P_Platter_240mm_V5 onto rollers & pilot spigot; thread M4x40 bolt + M4 flat washer (9 mm OD) UP through Ø14 mm bottom bore into platter M4x8x6 insert",
            "Tighten M4x40 finger-snug (~0.2 N*m) until zero axial lift and smooth spin — platter now holds >5 kg anywhere with zero tipping!",
        ], bg="#f0fdf4", ec="#86efac")
        pdf.savefig(fig); plt.close(fig)

        # Page 4: Step 4 — Electronics, 5 A Fuse & Wiring
        fig = plt.figure(figsize=(11, 8.5))
        add_header(fig, "4", "Electronics, 5 A Inline Fuse & Pad-to-Pad Wiring", "All electronics sit statically inside Base_Rear; preset LM2596 to 5.00 V BEFORE plugging in ESP32")
        add_img(fig, [0.04, 0.20, 0.92, 0.68], ROOT / "docs" / "wiring_to_mcu_V5.png")
        add_box(fig, [0.04, 0.03, 0.92, 0.15], "Critical First Power-On Sequence", [
            "Fit the owned 12 AWG inline blade fuse holder + 5 A ATO blade fuse in series on W1 (DC jack + lug -> +12 V WAGO port 1)",
            "Disconnect ESP32, power 12 V, adjust LM2596 trim pot to 5.00 V +- 0.05 V, and set A4988 Vref to 0.40 V (0.50 A coil limit -> PLA stays <= 36.4 C)",
            "Power off, connect ESP32 VIN/GND, power on, flash firmware/turntable_ble_shutter/turntable_ble_shutter.ino (V5.0), confirm READY & PING -> PONG",
        ], bg="#fef2f2", ec="#fca5a5")
        pdf.savefig(fig); plt.close(fig)

        # Page 5: Step 5 & Step 6 — Curved C-Arm, Vise/Camera Mount & Sub-mm Calibration
        fig = plt.figure(figsize=(11, 8.5))
        add_header(fig, "5-6", "Curved C-Arm, Phone Vise / Camera Mount & Sub-mm Calibration", "Locks at 15 / 35 / 55 / 75 deg; calibrate printed mat 100 mm bar with calipers for <0.38 mm accuracy")
        add_img(fig, [0.04, 0.46, 0.44, 0.41], ROOT / "docs" / "mount_modes_closeup.png")
        add_img(fig, [0.50, 0.46, 0.46, 0.41], ROOT / "analysis" / "plots" / "accuracy_budget_v5.png")
        add_box(fig, [0.04, 0.04, 0.44, 0.39], "Step 5 — Arm, Vise & Camera Mount", [
            "Press 1/4-20x3/4 hex bolt into P_Thumbwheel; capture inside P_Arm_L + P_Arm_R (4x M3x18 + 1x M2x20)",
            "Insert 5x M4 hex nuts in yoke; mount arm with M4x45 pivot bolt + M4x50 lock knob",
            "Assemble Phone Vise with 2x 2x10 mm dowels, 2x M4x30 into shoe (with 1/4-20 nut) & 2 mm EVA foam pads",
            "Keep 12 V battery inside hatch — it is part of the anti-tip base ballast",
        ])
        add_box(fig, [0.50, 0.04, 0.46, 0.39], "Step 6 — Sub-mm Calibration & First Scan", [
            "Print docs/calibration_mat_240mm.pdf at 100% scale on matte paper & glue flat to platter",
            "Measure the 100 mm bar 3x with digital calipers (e.g. 99.65 mm)",
            "Lock phone 1x lens AE/AF, pair BLE 'Scanner Turntable', use soft diffused light",
            "Run: python pipeline/scan_to_mesh.py --photos ./photos --out ./scan_out --port auto --measured-ruler-mm 99.65",
            "Verify scale RMS < 0.15 mm and < 0.50 mm error on a known calibration block",
        ], bg="#f0fdf4", ec="#86efac")
        pdf.savefig(fig); plt.close(fig)

    print("Wrote", OUT_PDF)

if __name__ == "__main__":
    main()
