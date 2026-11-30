"""Gallery layout: every model in catalog/models.json on one big floor, in numbered rows.

Row 1 is nearest the spawn; rows run away from it (-Z). Inside a row, #1 is on the left (-X when facing -Z).
A short stone post stands in front of each model, and a tall post in front of every 5th one, for counting.
Legend: catalog/models.md.   Build: python tools/make_clone_scene.py --start --whitebox --gallery
"""
import json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FLOOR_Y = 100.0
DEFAULT = 8.0      # footprint for models without collision bounds
GAP_X, GAP_Z = 3.0, 8.0

rows = json.load(open(os.path.join(ROOT, "catalog", "models.json")))

def box(label, x0, y0, z0, x1, y1, z1):
    return (label, (min(x0, x1), min(y0, y1), min(z0, z1)), (max(x0, x1), max(y0, y1), max(z0, z1)))

MAX_LINE_W = 260.0  # long rows wrap onto several lines; keeps the gallery inside the +-500 m world box

BOXES, MODELS = [], []      # MODELS: (gyaml, (x, y, z)) placed with their origin on the floor
ROW_INFO = []               # (row number, title, metres ahead of the spawn)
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
    # split into lines no wider than MAX_LINE_W; numbering continues across lines (left to right, near line first)
    lines, cur, cur_w = [], [], 0.0
    for i, (dm, it) in enumerate(zip(dims, items), 1):
        if cur and cur_w + GAP_X + dm[0] > MAX_LINE_W:
            lines.append(cur); cur, cur_w = [], 0.0
        cur_w += (GAP_X if cur else 0.0) + dm[0]
        cur.append((i, dm, it))
    if cur: lines.append(cur)
    ROW_INFO.append((r + 1, row["title"], -z_front))
    for li, line in enumerate(lines):
        line_w = sum(dm[0] for _, dm, _ in line) + GAP_X * (len(line) - 1)
        depth = max(dm[1] for _, dm, _ in line)
        x = -line_w / 2                      # facing -Z, -X is on the left
        zc = z_front - depth / 2
        if li == 0:   # row label: N tall (4 m) posts in a cluster just left of the row's first model
            for k in range(r + 1):
                px = x - 3.0 - 1.2 * k
                BOXES.append(box(f"label_r{r+1}_{k}", px - 0.3, FLOOR_Y, z_front + 0.7, px + 0.3, FLOOR_Y + 4.0, z_front + 1.3))
            min_x = min(min_x, x - 3.0 - 1.2 * r - 1)
        for i, (w, d, cx, cz), it in line:
            xc = x + w / 2
            MODELS.append((it["name"], (xc - cx, FLOOR_Y, zc - cz)))
            post_h = 1.5 if i % 5 == 0 else 0.4
            BOXES.append(box(f"post_r{r+1}_{i}", xc - 0.2, FLOOR_Y, z_front + 1.0, xc + 0.2, FLOOR_Y + post_h, z_front + 1.4))
            x += w + GAP_X
        min_x, max_x = min(min_x, -line_w / 2), max(max_x, line_w / 2)
        z_front -= depth + GAP_Z / 2
    z_front -= GAP_Z                          # extra gap between rows (categories)

# Floor as 40 m tiles: one 280 x 424 m box let Link fall through far from the host (2026-11-30),
# probably because the physics world is split into 250 m cells (TeraRigidBodyUnitSize).
TILE = 40.0
fx0, fx1, fz0, fz1 = min_x - 10, max_x + 10, z_front - 10, 15.0
tiles = []
zt = fz1
while zt > fz0:
    xt = fx0
    while xt < fx1:
        tiles.append(box(f"floor_{len(tiles)}", xt, FLOOR_Y - 1, max(zt - TILE, fz0), min(xt + TILE, fx1), FLOOR_Y, zt))
        xt += TILE
    zt -= TILE
BOXES[:0] = tiles
HOST_POS = (0.0, FLOOR_Y, 12.0)
