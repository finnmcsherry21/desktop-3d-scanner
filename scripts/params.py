"""Rev 3 parameters, mm. World axes: X right, Y rear, Z up, platter axis at the origin, Z=0 on the desk.
Arm frame: origin at the elevation pivot, U toward the user, V up at 0 deg. World = pivot + R(elevation) * (x, -U, V)."""
# gears (unchanged from Rev 1/2)
M, Z_PIN, Z_RING, BACKLASH = 1.5, 20, 100, 0.30
CD = M * (Z_RING - Z_PIN) / 2            # 60.0
MX, MY = 0.0, CD
PIN_PHASE = 99.0                         # a pinion space faces the ring tooth on +Y

# vertical stack
FLOOR = 5.0
MOT_Z0, MOT_FACE = 2.0, 50.0             # 48 mm body (longest common NEMA 17) in a floor pocket
DECK_T = 5.0
HUB_Z0 = 52.8
GEAR_Z0, GEAR_T = 61.0, 7.0
PLAT_UNDER, PLAT_TOP = 68.5, 78.5
BEZEL_TOP = 78.0
PLAT_R = 120.0
GROOVE = (55.5, 64.5, 74.7)              # annular relief that lets the motor shaft tip pass at every angle
ROLLER_R, ROLLER_CZ = 98.0, PLAT_UNDER - 11.0
ROLLERS_REAR, ROLLERS_FRONT = [35, 145, 185, 355], [235, 305]

# base plan
R_IN, R_OUT, R_PLINTH = 122.0, 127.0, 130.0
PLINTH_H = 18.0
NOSE_Y, NOSE_R, WAIST_R = -246.0, 46.0, 260.0
SPLIT_Y = -46.0
FEET = [(-26, -258), (26, -258), (-104, -12), (104, -12), (-70, 84), (70, 84)]   # 12 mm adhesive pads
FOOT_R = 6.0

# yoke
PY, PZ = -180.0, 62.0
EAR_R, EAR_HW, SLOT_HW = 52.0, 25.4, 14.4
IDX_R, IDX_TH = 40.0, 45.0
ELEVATIONS = [15, 35, 55, 75]
SLOT_Z, SLOT_YR = 30.0, -139.0

# arm + camera deck (arm frame)
ARM_HW = 14.0
VD = 118.0                               # deck top
DECK_U = (190.0, 243.0)
DECK_HW = 28.0
DECK_V0 = 108.5
SCREW_U = 224.0                          # 1/4-20 axis
BOLT_SEAT = 5.25                         # bolt head seat in the wheel: 4.4 mm proud of the deck, 4.9 mm tight (camera limit 5.5)

# phone vise (arm frame)
XF = -39.0                               # fixed jaw face
W_MIN, W_MAX = 58.0, 95.0
U_BODY = 243.4                           # body front face hooks over the deck rear edge
U_PHONE = 268.0
U_LIP = 287.1
JAW_V = (71.0, 132.0)
LEDGE_V = 61.0
SCR_U, SCR_V = 255.7, 97.3               # clamp screw axis
TONGUE = (18.0, 26.0, 60.0)
PITCH = 4.0

M3C, M4C, M3I, M4I = 3.4, 4.4, 4.2, 6.0  # clearance / heat-set insert holes
