"""Whitebox layout for ContractRuin_Adult: world-space axis-aligned boxes (min, max) in metres.

Spawn (from LostWood_Adult's default StartPos) is about (0, 100.04, 4.97), facing -Z.
The floor's top is at y = 100. Each box gets both collision (a box in the host's shape) and a visible
scaled stone block (Land_SacredForest_Prop_A_06: a 1 m cube, origin at its bottom centre).

Edit this list and rebuild with:  python tools/make_clone_scene.py --start --whitebox
"""
FLOOR_Y = 100.0

def box(label, x0, y0, z0, x1, y1, z1):
    return (label, (min(x0, x1), min(y0, y1), min(z0, z1)), (max(x0, x1), max(y0, y1), max(z0, z1)))

BOXES = [
    # ground slab and boundary walls (24 x 56 m play area)
    box("floor", -12, FLOOR_Y - 1, -44, 12, FLOOR_Y, 12),
    box("wall_west", -13, FLOOR_Y - 1, -45, -12, FLOOR_Y + 5, 13),
    box("wall_east", 12, FLOOR_Y - 1, -45, 13, FLOOR_Y + 5, 13),
    box("wall_north", -12, FLOOR_Y - 1, -45, 12, FLOOR_Y + 5, -44),
    box("wall_south", -12, FLOOR_Y - 1, 12, 12, FLOOR_Y + 5, 13),
]

# "trees": two rows of pillars lining the path toward the building
for i, z in enumerate(range(2, -33, -5)):
    BOXES.append(box(f"tree_L{i}", -7.6, FLOOR_Y, z - 0.6, -6.4, FLOOR_Y + 8, z + 0.6))
    BOXES.append(box(f"tree_R{i}", 6.4, FLOOR_Y, z - 0.6, 7.6, FLOOR_Y + 8, z + 0.6))

# the "building": 8 x 8 m hut at the far end, doorway (2 m wide, 3 m tall) facing the path
BX0, BX1, BZ0, BZ1, H, T = -4.0, 4.0, -42.0, -34.0, 4.0, 0.5
BOXES += [
    box("hut_back", BX0, FLOOR_Y, BZ0, BX1, FLOOR_Y + H, BZ0 + T),
    box("hut_left", BX0, FLOOR_Y, BZ0, BX0 + T, FLOOR_Y + H, BZ1),
    box("hut_right", BX1 - T, FLOOR_Y, BZ0, BX1, FLOOR_Y + H, BZ1),
    box("hut_front_L", BX0, FLOOR_Y, BZ1 - T, -1.0, FLOOR_Y + H, BZ1),
    box("hut_front_R", 1.0, FLOOR_Y, BZ1 - T, BX1, FLOOR_Y + H, BZ1),
    box("hut_lintel", -1.0, FLOOR_Y + 3.0, BZ1 - T, 1.0, FLOOR_Y + H, BZ1),
    box("hut_roof", BX0 - 0.5, FLOOR_Y + H, BZ0 - 0.5, BX1 + 0.5, FLOOR_Y + H + 0.5, BZ1 + 0.5),
]

# a few steps beside the spawn to test climbing / ledge grabs
BOXES += [
    box("step_1", 2.5, FLOOR_Y, -4, 4.5, FLOOR_Y + 0.5, -2),
    box("step_2", 2.5, FLOOR_Y, -6, 4.5, FLOOR_Y + 1.0, -4),
    box("step_3", 2.5, FLOOR_Y, -8, 4.5, FLOOR_Y + 2.0, -6),
]

# collision host (Obj_Flag_A_01; its flagpole model is visible here). Box positions are relative to it.
HOST_POS = (10.0, FLOOR_Y, 10.0)
