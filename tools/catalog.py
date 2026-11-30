"""Model catalogue: candidate scenery actors grouped into gallery rows, with their collision bounds.

  python tools/catalog.py        # writes catalog/models.json and catalog/models.md

Bounds come from each actor's Physical ShapeParam AutoCalc (Min/Max, metres, model-local). Those are
the same numbers we need to give a placed model an invisible collision box later.
"""
import fnmatch, json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
import nxfmt, byml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACKS = os.path.join(nxfmt.ROMFS, "Pack", "Actor")

# (row title, glob patterns). Order inside a row = order of the patterns, then name.
ROWS = [
    ("Forest trees", ["Land_Kokiri_Tree_A_*", "Land_Kokiri_OuterTree_*", "Land_SacredForest_Tree_*",
                      "Land_SacredForest_OuterTree_*", "Land_ForestTemple_EntranceTree_*"]),
    ("Broadleaf & field trees", ["Land_Tree_GenericBroadleaf_[ABC]_*", "Land_LakeHrl_Tree_*", "Land_HrlField_Tree_A_01",
                                 "Land_Kakariko_Tree_GenericBroadleaf_A_01", "Land_HrlField_KaeporaTree_*"]),
    ("Dead & spooky trees", ["Land_LostWood_DeadTree_*", "Land_GanonCastle_DeadTree_*", "Land_GerudoValley_SpookyTree_*",
                             "Land_GerudoValley_DryTree_*", "Land_GerudoValley_deadTree_*", "Land_ZoraFountain_deadTree_*",
                             "Land_Graveyard_Tree_*"]),
    ("Stumps & fallen trees", ["Land_Kokiri_TreeStump_*", "Land_LostWood_TreeStump_*", "Land_SacredForest_TreeStump_*",
                               "Land_LakeHrl_FallenTree_*", "Land_HrlField_FallenTree_A_01", "Land_ZoraRiver_FallenTree_*"]),
    ("Rocks", ["Land_Kokiri_Rock_*", "Land_Kokiri_RockMossy_*"]),
    ("Houses", ["Land_Kakariko_HouseOutside_*", "Land_Kokiri_House_Outside_?_00", "Land_LakeHrl_HouseOutside_*",
                "Land_Graveyard_House_*", "Land_LonLon_House_A_*"]),
    ("Burned & ruined buildings", ["Land_Kakariko_BurnedParts_*", "Land_LonLon_Ruins_*"]),
    ("Ruin stonework", ["Land_HrlField_RuinGate_*", "Land_GerudoValley_RuinArch_*", "Land_GerudoValley_RuinWall_*",
                        "Land_Gerudo_FortressRuinWall_*", "Land_Desert_Ruin_A_01", "Land_ZoraRiver_Ruin_*",
                        "Land_Zora_RuinsSet_A_*", "Land_SacredForest_Rubble_*", "Land_HrlField_RubbleDebris_*"]),
]
MAX_PER_ROW = 24

def bounds(pack_path):
    """(min, max) from the actor's ShapeParam AutoCalc, or None."""
    try:
        files = nxfmt.sarc_files(nxfmt.read(pack_path))
    except Exception:
        return None, False
    has_model = any("ModelInfo" in n for n in files)
    best = None
    for n, b in files.items():
        if "ShapeParam" in n and b[:2] == b"YB":
            t, _ = byml.loads(b)
            ac = t.get("AutoCalc") or {}
            if "Min" in ac and "Max" in ac:
                mn = [ac["Min"][k] for k in "XYZ"]; mx = [ac["Max"][k] for k in "XYZ"]
                if best is None:
                    best = (mn, mx)
                else:
                    best = ([min(a, b) for a, b in zip(best[0], mn)], [max(a, b) for a, b in zip(best[1], mx)])
    return best, has_model

def main():
    names = sorted(f[:-len(".pack.zs")] for f in os.listdir(PACKS) if f.endswith(".pack.zs"))
    rows, used = [], set()
    for title, pats in ROWS:
        items = []
        for pat in pats:
            for n in names:
                if n in used or not fnmatch.fnmatchcase(n, pat) or "Airwall" in n:
                    continue
                b, has_model = bounds(os.path.join(PACKS, n + ".pack.zs"))
                if not has_model:
                    continue
                used.add(n)
                items.append({"name": n, "min": b[0] if b else None, "max": b[1] if b else None})
        rows.append({"title": title, "items": items[:MAX_PER_ROW]})
        print(f"{title}: {len(items)} found, {len(rows[-1]['items'])} kept")
    os.makedirs(os.path.join(ROOT, "catalog"), exist_ok=True)
    json.dump(rows, open(os.path.join(ROOT, "catalog", "models.json"), "w"), indent=1)
    md = ["# Model catalogue (gallery legend)", "",
          "Rows go away from the spawn (row 1 is nearest), with a wider gap between rows. Inside a row, #1 is on the **left** "
          "and numbers increase to the right; a long row wraps onto a second line just behind it, where numbering continues "
          "from the left. Short posts stand in front of every model and a **tall post in front of every 5th** (#5, #10, ...).",
          "Size = collision bounds W x H x D in metres (`-` = no collision shape, so the size is unknown).", ""]
    # distances come from the gallery layout (which reads the JSON just written)
    import importlib, gallery_layout
    importlib.reload(gallery_layout)
    ahead = {n: d for n, _, d in gallery_layout.ROW_INFO}
    md += ["**Finding a row:** walk straight ahead from the spawn. Each row starts with a cluster of **tall (4 m) posts "
           "at its left end; the number of posts is the row number.**", "",
           "| Row | What | Starts about |", "| --- | --- | --- |"]
    md += [f"| {r} | {row['title']} | {ahead.get(r, 0):.0f} m ahead |" for r, row in enumerate(rows, 1)]
    md += ["", "Most trees here are **trunk + branches only**: in this engine, many canopies come from the foliage "
           "system or from separate leaf models, which the gallery doesn't place. Judge trunks and shapes; leaves are a "
           "separate choice.", ""]
    for r, row in enumerate(rows, 1):
        md += [f"## Row {r}: {row['title']} (starts ~{ahead.get(r, 0):.0f} m ahead)", "",
               "| # | Model | Size (m) |", "| --- | --- | --- |"]
        for i, it in enumerate(row["items"], 1):
            size = "-" if it["min"] is None else " x ".join(f"{it['max'][k] - it['min'][k]:.1f}" for k in range(3))
            md.append(f"| {i} | `{it['name']}` | {size} |")
        md.append("")
    open(os.path.join(ROOT, "catalog", "models.md"), "w", encoding="utf-8").write("\n".join(md))

if __name__ == "__main__":
    main()
