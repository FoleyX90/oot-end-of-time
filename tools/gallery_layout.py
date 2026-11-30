"""Gallery layout: every model in catalog/models.json on one big floor, in numbered rows.

Row 1 is nearest the spawn; rows run away from it (-Z). Inside a row, #1 is on the left (-X when facing -Z).
A short stone post stands in front of each model, and a tall post in front of every 5th one, for counting.
Legend: catalog/models.md.   Build: python tools/make_clone_scene.py --start --whitebox --gallery
"""
import json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FLOOR_Y = 100.0
DEFAULT = 8.0      # footprint for models without collision bounds
GAP_X, GAP_Z = 5.0, 12.0

rows = json.load(open(os.path.join(ROOT, "catalog", "models.json")))

def box(label, x0, y0, z0, x1, y1, z1):
    return (label, (min(x0, x1), min(y0, y1), min(z0, z1)), (max(x0, x1), max(y0, y1), max(z0, z1)))

BOXES, MODELS = [], []      # MODELS: (gyaml, (x, y, z)) placed with their origin on the floor
z_front = -8.0
min_x = max_x = 0.0
for r, row in enumerate(rows):
    items = row["items"]
    dims = []
    for it in items:
        if it["min"] is None:
            dims.append((DEFAULT, DEFAULT, 0.0, 0.0))
        else:
            w, d = it["max"][0] - it["min"][0], it["max"][2] - it["min"][2]
            cx, cz = (it["max"][0] + it["min"][0]) / 2, (it["max"][2] + it["min"][2]) / 2
            dims.append((max(w, 2.0), max(d, 2.0), cx, cz))
    row_w = sum(w for w, _, _, _ in dims) + GAP_X * (len(dims) - 1)
    depth = max(d for _, d, _, _ in dims)
    x = -row_w / 2                       # facing -Z, -X is on the left
    zc = z_front - depth / 2
    for i, ((w, d, cx, cz), it) in enumerate(zip(dims, items), 1):
        xc = x + w / 2
        MODELS.append((it["name"], (xc - cx, FLOOR_Y, zc - cz)))
        post_h = 1.5 if i % 5 == 0 else 0.4
        BOXES.append(box(f"post_r{r+1}_{i}", xc - 0.2, FLOOR_Y, z_front + 1.0, xc + 0.2, FLOOR_Y + post_h, z_front + 1.4))
        x += w + GAP_X
    min_x, max_x = min(min_x, -row_w / 2), max(max_x, row_w / 2)
    z_front -= depth + GAP_Z

BOXES.insert(0, box("floor", min_x - 10, FLOOR_Y - 1, z_front - 10, max_x + 10, FLOOR_Y, 15))
HOST_POS = (0.0, FLOOR_Y, 12.0)
