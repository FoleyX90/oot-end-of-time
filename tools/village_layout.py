"""Abandoned village (proof of concept for the ruin's outskirts): burned Kakariko houses in a clearing,
reached by a path through a dead forest edge.

Spawn is about (0, 100.04, 4.97), facing -Z. Floor top is y = 100.
  0..-40 m    approach path, dead trees both sides, fallen log, stumps, rocks
  -40..-110   village clearing: 4 burned houses around it, debris, scorch patches, broken fence
  -120        one intact, abandoned house at the far end (landmark; future ruin entrance?)
  ring        dead trees around everything, invisible walls behind them

Build: python tools/make_clone_scene.py --start --whitebox --layout village
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(__file__))
import catalog

FLOOR_Y = 100.0
DEG = math.pi / 180

# Collision kinds: "full" = box of the model's collision bounds, "trunk" = small box around the origin,
# None = no collision (flat or low clutter you can walk over / through).
TRUNK = {"Land_LostWood_DeadTree_A_02": 2.2, "Land_GanonCastle_DeadTree_A_01": 1.6,
         "Land_Graveyard_Tree_A_02": 1.4, "Land_Kokiri_OuterTree_A_09": 5.0, "Land_Kokiri_OuterTree_A_01": 3.0}

P = []   # (gyaml, x, z, yaw_degrees, collision kind)

def put(name, x, z, yaw=0.0, col="full"):
    P.append((name, x, z, yaw, col))

# --- approach: dead forest edge along the path -----------------------------------------------------------
trees = ["Land_LostWood_DeadTree_A_02", "Land_GanonCastle_DeadTree_A_01", "Land_Graveyard_Tree_A_02"]
for i, z in enumerate(range(0, -44, -7)):
    put(trees[i % 3], -9.0 - (i % 2) * 4.0, z, yaw=i * 47, col="trunk")
    put(trees[(i + 1) % 3], 9.5 + ((i + 1) % 2) * 4.0, z - 3.0, yaw=i * 71 + 20, col="trunk")
put("Land_LakeHrl_FallenTree_A_01", -15.0, -18.0, yaw=70)
put("Land_Kokiri_TreeStump_A_01", 6.0, -10.0, yaw=30)
put("Land_LostWood_TreeStump_A_02", -5.5, -27.0, yaw=200)
put("Land_LostWood_TreeStump_A_05", 15.0, -34.0, yaw=110)
put("Land_Kokiri_Rock_A_07", -6.0, -4.0, yaw=15)
put("Land_Kokiri_Rock_B_02", 7.0, -24.0, yaw=80)
put("Land_Kokiri_RockMossy_A_01", -20.0, -36.0, yaw=0)

# --- village: four burned houses around a clearing (centre about z = -75) --------------------------------
put("Land_Kakariko_BurnedParts_A_01", -30.0, -62.0, yaw=90)     # big burned house, west, facing the square
put("Land_Kakariko_BurnedParts_A_02", 28.0, -58.0, yaw=-90)     # east
put("Land_Kakariko_BurnedParts_A_03", -26.0, -95.0, yaw=60)     # south-west
put("Land_Kakariko_BurnedParts_A_04", 27.0, -96.0, yaw=-60)     # south-east
# debris, fences and scorch marks (no collision on flat/low clutter)
put("Land_Kakariko_BurnedParts_A_08", -10.0, -70.0, yaw=25)
put("Land_Kakariko_BurnedParts_A_18", 12.0, -82.0, yaw=140)
put("Land_Kakariko_BurnedParts_A_15", -6.0, -46.0, yaw=0, col=None)
put("Land_Kakariko_BurnedParts_A_14", 9.0, -47.0, yaw=8, col=None)
for x, z, yaw in [(-4, -64, 0), (6, -76, 50), (-14, -88, 120), (16, -68, 200), (2, -100, 300)]:
    put("Land_Kakariko_BurnedParts_A_19" if x < 0 else "Land_Kakariko_BurnedParts_A_20", x, z, yaw=yaw, col=None)
put("Land_GanonCastle_DeadTree_A_01", 2.0, -78.0, yaw=10, col="trunk")       # lone dead tree in the square
put("Land_LostWood_TreeStump_A_01", -16.0, -76.0, yaw=60)

# --- far end: one intact, abandoned house -----------------------------------------------------------------
put("Land_Kakariko_House_A_04", 0.0, -122.0, yaw=0)
put("Land_Kokiri_OuterTree_A_09", -26.0, -128.0, yaw=30, col="trunk")        # giant dead trunk as a landmark

# --- ring of dead trees around the whole area -------------------------------------------------------------
ring = []
for i in range(36):
    a = i / 36 * 2 * math.pi
    rx, rz = 52.0, 78.0                       # ellipse around the village centre (0, -62)
    x, z = rx * math.sin(a), -62.0 + rz * math.cos(a)
    if z > 2.0 and abs(x) < 14.0:            # leave the spawn side open behind the player a bit
        continue
    put(trees[i % 3] if i % 7 else "Land_Kokiri_OuterTree_A_01", x, z, yaw=i * 37, col="trunk")

# ---------------------------------------------------------------------------------------------------------
def box(label, x0, y0, z0, x1, y1, z1):
    return (label, (min(x0, x1), min(y0, y1), min(z0, z1)), (max(x0, x1), max(y0, y1), max(z0, z1)))

def rotated_aabb(mn, mx, yaw_deg):
    """World-space XZ AABB of a model-local bounds box after a yaw rotation (about +Y)."""
    t = yaw_deg * DEG; c, s = math.cos(t), math.sin(t)
    xs, zs = [], []
    for lx in (mn[0], mx[0]):
        for lz in (mn[2], mx[2]):
            xs.append(lx * c + lz * s); zs.append(-lx * s + lz * c)
    return min(xs), min(zs), max(xs), max(zs)

BOXES, MODELS = [], []
_bounds_cache = {}
def bounds(name):
    if name not in _bounds_cache:
        b, _ = catalog.bounds(os.path.join(catalog.PACKS, name + ".pack.zs"))
        _bounds_cache[name] = b
    return _bounds_cache[name]

for name, x, z, yaw, col in P:
    MODELS.append((name, (x, FLOOR_Y, z), yaw))
    if col == "trunk":
        r = TRUNK.get(name, 1.5) / 2
        BOXES.append(box(f"trunk_{name}", x - r, FLOOR_Y, z - r, x + r, FLOOR_Y + 6.0, z + r))
    elif col == "full":
        b = bounds(name)
        if b is None:
            continue
        x0, z0, x1, z1 = rotated_aabb(b[0], b[1], yaw)
        top = FLOOR_Y + max(b[1][1], 1.0)
        BOXES.append(box(f"col_{name}", x + x0, FLOOR_Y, z + z0, x + x1, top, z + z1))

# floor: 40 m tiles over the play area, plus invisible boundary walls just outside the tree ring
X0, X1, Z0, Z1 = -64.0, 64.0, -150.0, 24.0
TILE = 40.0
z = Z1
while z > Z0:
    x = X0
    while x < X1:
        BOXES.insert(0, box(f"floor_{x}_{z}", x, FLOOR_Y - 1, max(z - TILE, Z0), min(x + TILE, X1), FLOOR_Y, z))
        x += TILE
    z -= TILE
WALLS = [box("wall_w", X0 - 1, FLOOR_Y - 1, Z0, X0, FLOOR_Y + 8, Z1),
         box("wall_e", X1, FLOOR_Y - 1, Z0, X1 + 1, FLOOR_Y + 8, Z1),
         box("wall_n", X0, FLOOR_Y - 1, Z0 - 1, X1, FLOOR_Y + 8, Z0),
         box("wall_s", X0, FLOOR_Y - 1, Z1, X1, FLOOR_Y + 8, Z1 + 1)]
BOXES += WALLS
INVISIBLE = {b[0] for b in BOXES if not b[0].startswith("floor")}   # only the floor is drawn as stone
HOST_POS = (0.0, FLOOR_Y, 20.0)
