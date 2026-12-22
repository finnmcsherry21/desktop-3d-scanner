"""Shared metric (MMGS) parameters for the desktop photogrammetry scanner - Rev 2 (boxy, right-angle design)."""
M = 1.5
Z_PIN = 20
Z_RING = 100
BACKLASH = 0.30
CD = M * (Z_RING - Z_PIN) / 2.0          # 60.0
MOTOR_XY = (0.0, CD)                     # NEMA 17 on the +Y side (opposite the camera arm) = counterweight

# vertical stack (Z=0 = table)
BASE_T = 10.0                             # bottom plate (10 mm: takes M3x6 heat-set inserts from the top)
MOTOR_LEN = 48.0                          # longest common NEMA 17 body (covers 34-48 mm)
DECK_Z0 = 58.0                            # underside of motor bridge plate = NEMA 17 mounting face
DECK_T = 5.0
DECK_Z1 = DECK_Z0 + DECK_T                # 63.0
HUB_Z0 = 63.5
GEAR_Z0 = 66.5
GEAR_T = 7.0
GEAR_Z1 = GEAR_Z0 + GEAR_T                # 73.5
PLAT_UNDER = GEAR_Z1                      # 73.5 platter underside / roller track
PLAT_T = 10.0
PLAT_TOP = PLAT_UNDER + PLAT_T            # 83.5
PLAT_R = 120.0
ROLLER_R = 98.0
ROLLER_CZ = PLAT_UNDER - 11.0             # 62.5
OBJ_CZ = PLAT_TOP + 109.0                 # 192.5 bowling-ball centre height
PIVOT_Z = 124.0                           # arm pivot height (low clevis -> straight arm runs under the cradle)
WALL_T = 8.0
WALL_TOP = 70.0

# base footprint
BASE_HALF = 126.0                         # 252 x 252 bottom plate
STAB_HALF_X = 50.0
STAB_Y0, STAB_Y1 = -380.0, -126.0         # stabilizer rail (butts the bottom plate front edge)
STAB_T = 10.0

# camera tower / arm
TOWER_Y = -160.0                          # pivot axis (along X)
CHEEK_X = (13.0, 19.0)                    # tower cheek inner/outer |X| (6 mm thick)
CHEEK_T = 8.0
ARM_T = 24.0                              # arm bar width in X (gap to cheeks 1.0 each side)
IDX_R = 40.0
ELEVATIONS = [15.0, 35.0, 55.0, 75.0]
ARM_L = 240.0                             # pivot -> cradle backplate front face (screen side of phone)
