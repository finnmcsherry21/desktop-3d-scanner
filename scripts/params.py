"""Shared metric (MMGS) parameters for the desktop photogrammetry scanner."""
M = 1.5
Z_PIN = 20
Z_RING = 100
BACKLASH = 0.30
CD = M * (Z_RING - Z_PIN) / 2.0          # 60.0

# vertical stack (Z=0 at bottom of base)
FLOOR_T = 3.6
MOTOR_LEN = 48.0                          # longest common NEMA 17 body (covers 34-48 mm)
MOTOR_GAP = 0.5
DECK_Z0 = FLOOR_T + MOTOR_LEN + MOTOR_GAP  # 52.1 underside of motor deck = motor face
DECK_T = 4.0
DECK_Z1 = DECK_Z0 + DECK_T                 # 56.1
GEAR_Z0 = 62.0
GEAR_T = 7.0
GEAR_Z1 = GEAR_Z0 + GEAR_T                 # 69.0
HUB_Z0 = 57.0
PLAT_UNDER = GEAR_Z1                       # 69.0 platter underside / roller track
PLAT_T = 12.0
PLAT_TOP = PLAT_UNDER + PLAT_T             # 81.0
PLAT_R = 120.0
BASE_R = 122.0
WALL_T = 3.2
WALL_TOP = 66.5
ROLLER_R = 98.0
ROLLER_CZ = PLAT_UNDER - 11.0              # 58.0
OBJ_CZ = PLAT_TOP + 115.0                  # 196.0 object centre height
# arm
TOWER_Y = -150.0
PIVOT_X = 0.0
ARM_R = 215.0
ELEVATIONS = [10.0, 30.0, 55.0, 75.0]
