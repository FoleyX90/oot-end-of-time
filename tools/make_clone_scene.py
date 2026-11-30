"""Clone an existing scene under a new name, as a Longshot RomFS mod.

  python tools/make_clone_scene.py [--whitebox] [--start] [--layout whitebox|gallery|village]

Follows the tested recipe from Kabosune/oot-remake-modding (custom-maps.md, build_tests.py new_scene):
 - copy every file named after the source scene, renamed
 - point the placement files' FilePath and GameBancParam Banc.Main at the new scene
 - add a GameBancInfo row and copy the source's entry in every BancBasedResource table (Banc/ and AoC1/Banc/)
 - give every new file a size-table entry at least as large as the original's
Options:
 --start     also make New Game start in the new scene (patches the title/opening sequence + opening event)
 --whitebox  strip the placement down to the entrance actors (see WHITEBOX_KEEP)
"""
import copy, os, sys, zlib
sys.path.insert(0, os.path.dirname(__file__))
import zstandard as zstd
import nxfmt, byml
from rstb import Rstb

GAME = r"C:\Users\justi\Games\Longshot\stable\v3.2.0"
ROMFS = os.path.join(GAME, "romfs")

SRC, SRC_DIR = "LostWood_Adult", "LostWood"
NEW = "ContractRuin_Adult"          # 18 chars: same length as KokiriForest_Child (the AINB start patch is a byte swap)
NEW_DIR = SRC_DIR                   # keep the source's folder for now (folder-name derivation not yet confirmed)
MOD = "20-contract-ruin"
START_MOD_FILES = [
    "Sequence/FormalSequence.root.ainb",
    "Sequence/Opening.module.ainb",
    "Sequence/Title.module.ainb",
    "Sequence/NormalTitle.module.ainb",
]
OPENING_EVENT = ("Event/EventSetting/EventSettingComponent/GameEventBaseSetting/"
                 "Opening_LoadingKokiriForest.game__event__GameEventBaseSetting.bgyml")
BANC_KEYED = [f"{pre}/BancBasedResource/{n}.byml.zs" for pre in ("Banc", "AoC1/Banc")
              for n in ("StartPos", "LocationArea", "MapParam", "NoEscapeRangeArea", "GmdReset",
                        "AlternativeAnchor", "StaticGameDataArea")]
GAMEBANCINFO = "RSDB/GameBancInfo.Product.111.rstbl.byml.zs"
RSTB_PATH = "System/Resource/ResourceSizeTable.Product.111.Nin_Ounce_NVN2.rsizetable.zs"
SKIP_PREFIX = ("Pack/Actor/", "Logic/")   # Logic prefabs are referenced by path from the placement; keep using the originals

# Actors kept in --whitebox mode: arrival needs the entrance actors (custom-maps.md, S22).
WHITEBOX_KEEP = ("DestinationAnchor", "MapIconEntranceAnchor", "FieldAndDungeonEntranceEventRequestActor",
                 "StartPos")
WHITEBOX_KEEP_PREFIX = ()
# Whitebox collision (recipe: custom-maps.md B35/B46/B58):
#  - the scene's baked collision -> one of the game's empty compounds
#  - the walkable-volume stats -> a tiny one (removes invisible walking limits)
#  - collision boxes live in the shape of a plain physics actor (Obj_Flag_A_01, Kinematic body);
#    shapes on static scenery never got collision in the community tests
EMPTY_COMPOUND = "Phive/StaticCompoundBody/DreamWorld/MorphaStage_X0_Z0.Nin_Ounce_NVN2.bphsc.zs"
TINY_VSTATS = "Phive/VolumeStats/DeathMountainTrail/DeathMountainTrail_Adult_X0_Z0.bpvsts.zs"
HOST = "Obj_Flag_A_01"
HOST_PACK = f"Pack/Actor/{HOST}.pack.zs"
HOST_SHAPE = f"Phive/ShapeParam/{HOST}__Physical.phive__ShapeParam.bgyml"
BLOCK = "Land_SacredForest_Prop_A_06"   # 1 m cube, origin at bottom centre
BOX_MATERIALS = ["Material_Stone", "Filter_CameraSight"]

def vec(x, y, z):
    return {"X": float(x), "Y": float(y), "Z": float(z)}

def build_whitebox(rng, layout="whitebox"):
    """Return (host shape tree, placement actors) from tools/<layout>_layout.py.

    A layout module provides BOXES [(label, min, max)], HOST_POS, optionally MODELS [(gyaml, (x, y, z)[, yaw_deg])]
    and INVISIBLE (labels of collision-only boxes: no stone block drawn over them)."""
    import importlib
    L = importlib.import_module(f"{layout}_layout")
    invisible = getattr(L, "INVISIBLE", set())
    hx, hy, hz = L.HOST_POS
    boxes, actors, vol = [], [], 0.0
    lo = [1e9] * 3; hi = [-1e9] * 3
    for label, mn, mx in L.BOXES:
        size = [mx[i] - mn[i] for i in range(3)]
        c = [(mn[i] + mx[i]) / 2 for i in range(3)]
        local_c = (c[0] - hx, c[1] - hy, c[2] - hz)
        for i, o in enumerate((hx, hy, hz)):
            lo[i] = min(lo[i], mn[i] - o); hi[i] = max(hi[i], mx[i] - o)
        boxes.append({"Center": vec(0, 0, 0), "HalfExtents": vec(*(s / 2 for s in size)),
                      "MassDistributionFactor": 1.0, "MaterialPresets": list(BOX_MATERIALS), "NameHash": byml.U32(0),
                      "OffsetRotation": vec(0, 0, 0), "OffsetTranslation": vec(*local_c)})
        vol += size[0] * size[1] * size[2]
        if label in invisible:
            continue
        h = byml.U64(rng.getrandbits(64) | 1 << 62)
        actors.append({"Bakeable": True, "Gyaml": BLOCK, "Hash": h, "Phive": {"Placement": {"ID": h}},
                       "SRTHash": byml.U32(rng.getrandbits(32)), "Scale": [float(s) for s in size],
                       "Translate": [float(c[0]), float(mn[1]), float(c[2])]})
    ext = [hi[i] - lo[i] for i in range(3)]
    shape = {"AutoCalc": {"Axis": vec(0, 0, 0), "Center": vec(*((lo[i] + hi[i]) / 2 for i in range(3))),
                          "Max": vec(*hi), "Min": vec(*lo),
                          "Tensor": vec((ext[1]**2 + ext[2]**2) / 12, (ext[0]**2 + ext[2]**2) / 12, (ext[0]**2 + ext[1]**2) / 12),
                          "Volume": vol},
             "Box": boxes}
    import math
    for m in getattr(L, "MODELS", []):   # scenery models (their collision, if any, is in BOXES)
        gyaml, (x, y, z) = m[0], m[1]
        yaw = m[2] if len(m) > 2 else 0.0
        h = byml.U64(rng.getrandbits(64) | 1 << 62)
        a = {"Bakeable": True, "Gyaml": gyaml, "Hash": h, "Phive": {"Placement": {"ID": h}},
             "SRTHash": byml.U32(rng.getrandbits(32)), "Translate": [float(x), float(y), float(z)]}
        if yaw:
            a["Rotate"] = [0.0, float(yaw * math.pi / 180), 0.0]
        actors.append(a)
    h = byml.U64(rng.getrandbits(64) | 1 << 62)
    actors.append({"Gyaml": HOST, "Hash": h, "Phive": {"Placement": {"ID": h}},
                   "SRTHash": byml.U32(rng.getrandbits(32)), "Translate": [float(hx), float(hy), float(hz)]})
    return shape, actors

def new_path(rel):
    return rel.replace(f"{SRC_DIR}/{SRC}", f"{NEW_DIR}/{NEW}").replace(SRC, NEW)

def zs_compress(data, like_compressed):
    p = zstd.get_frame_parameters(like_compressed)
    d = nxfmt._load_dicts().get(p.dict_id) if p.dict_id else None
    return zstd.ZstdCompressor(level=16, dict_data=d, write_content_size=True).compress(data)

def rename_strings(v):
    """Replace the source scene name inside every string of a BYML tree."""
    if isinstance(v, str):
        return v.replace(f"{SRC_DIR}/{SRC}", f"{NEW_DIR}/{NEW}").replace(SRC, NEW)
    if isinstance(v, (byml.HashMap32, byml.HashMap64)):
        return type(v)({k: rename_strings(x) for k, x in v.items()})
    if isinstance(v, dict):
        return {k: rename_strings(x) for k, x in v.items()}
    if isinstance(v, list):
        return [rename_strings(x) for x in v]
    return v

def main(args):
    whitebox, start = "--whitebox" in args, "--start" in args
    out_root = os.path.join(GAME, "mods", MOD, "romfs")
    if os.path.exists(os.path.join(GAME, "mods", MOD)):
        import shutil; shutil.rmtree(os.path.join(GAME, "mods", MOD))
    files = {}          # rel -> bytes (final, compressed if .zs)
    like = {}           # new rel -> original rel (size-table sizing)
    like_growth = {}    # new rel -> (original raw size, new raw size) when a cloned BYML grew
    grown = {}          # existing rel -> (old raw size, new raw size)

    banc_main = f"Work/Banc/Scene/{NEW_DIR}/{NEW}.bcett.json"
    wb_shape, wb_actors = (None, [])
    if whitebox:
        import random
        wb_shape, wb_actors = build_whitebox(random.Random(0x434F4E54),
                                             layout=("gallery" if "--gallery" in args else
                                                     args[args.index("--layout") + 1] if "--layout" in args else "whitebox"))
        # host pack with the whitebox shape replacing the flagpole's
        raw = open(os.path.join(ROMFS, HOST_PACK), "rb").read(); plain = nxfmt.unzs(raw)
        members = nxfmt.sarc_files(plain)
        shape_bytes = byml.dumps(wb_shape, byml.loads(members[HOST_SHAPE])[1])
        members[HOST_SHAPE] = shape_bytes
        p2 = nxfmt.sarc_write(members)
        files[HOST_PACK] = zs_compress(p2, raw); grown[HOST_PACK] = (len(plain), len(p2))
        n_box = len(wb_shape["Box"])
        # size formula from custom-maps.md (shape_entry): 5862 + file + 176/Box + 8/material name, +4096 headroom
        shape_entry = 5862 + len(shape_bytes) + 176 * n_box + 8 * n_box * len(BOX_MATERIALS) + 4096
        print(f"  whitebox host {HOST}: {n_box} boxes, shape {len(shape_bytes)} B, size entry {shape_entry}")
        # Actor ranges (RSDB ActorInfo): the flag stops updating, physics included, past CalcRadius 100 m, so all
        # collision vanished ~100-125 m from it (gallery v5/v6). Give the host and the block far-actor ranges.
        rel = "RSDB/ActorInfo.Product.111.rstbl.byml.zs"
        raw = open(os.path.join(ROMFS, rel), "rb").read(); plain = nxfmt.unzs(raw)
        rows, ver = byml.loads(plain)
        for r in rows:
            if r.get("__RowId") in (HOST, BLOCK):
                r["CalcRadius"] = 1000.0; r["DisplayRadius"] = 1000.0; r["LoadRadius"] = 1100.0
                r["IsFarActor"] = True
        p2 = byml.dumps(rows, ver)
        files[rel] = zs_compress(p2, raw); grown[rel] = (len(plain), len(p2))

    # 1. every file named after the source scene
    for root, _, names in os.walk(ROMFS):
        for n in names:
            rel = os.path.relpath(os.path.join(root, n), ROMFS).replace("\\", "/")
            if SRC not in rel or rel.startswith(SKIP_PREFIX):
                continue
            raw_file = open(os.path.join(ROMFS, rel), "rb").read()
            dst = new_path(rel)
            data = raw_file
            plain = nxfmt.unzs(raw_file) if rel.endswith(".zs") else raw_file
            if plain[:2] == b"YB":
                tree, ver = byml.loads(plain)
                tree = rename_strings(tree)
                if rel.endswith(".bcett.byml.zs"):
                    tree["FilePath"] = banc_main
                    if whitebox:
                        before = len(tree.get("Actors", []))
                        tree["Actors"] = [a for a in tree.get("Actors", [])
                                          if a.get("Gyaml") in WHITEBOX_KEEP
                                          or a.get("Gyaml", "").startswith(WHITEBOX_KEEP_PREFIX)]
                        for k in ("AiGroups", "Rails", "FarDeleteGroups", "SimultaneousGroups"):
                            if k in tree: tree[k] = []
                        if "PhiveHeader" in tree: tree["PhiveHeader"]["PlacementGroups"] = []
                        if rel.endswith("_Dynamic.bcett.byml.zs"):
                            tree["Actors"] += wb_actors
                        print(f"  whitebox {dst}: {before} -> {len(tree['Actors'])} actors")
                if rel.endswith("GameBancParam.bgyml"):
                    tree["Banc"]["Main"] = banc_main
                    tree.pop("OptimizeChangeBancUnits", None)   # no neighbour preloading from the test scene
                    if whitebox:
                        # Flatten the $parent chain so inherited fields (terrain!) can be removed, not just overridden.
                        parent_path = tree.pop("$parent", None)
                        while parent_path:
                            prel = parent_path.replace("Work/", "", 1).replace(".gyml", ".bgyml")
                            ptree, _ = byml.loads(nxfmt.read(os.path.join(ROMFS, prel)))
                            parent_path = ptree.pop("$parent", None)
                            ptree.update(tree); tree = ptree
                        tree["Banc"] = {"Main": banc_main}
                        tree.pop("OptimizeChangeBancUnits", None)
                        # no leftover Lost Woods terrain (cliffs/ground mesh), foliage or baked lighting
                        for k in ("FoliageScene", "TerrainSceneName", "TerrainSceneCategoryForBake", "BakeUSD"):
                            tree.pop(k, None)
                        tree["IsEnableBakeLight"] = False
                        tree["IsEnableBakeAO"] = False
                        tree["IsEnableBakeLightResource"] = False
                        # bright daytime environment and sky (as in the community's tests)
                        tree["WorldMgrName"] = "Work/WorldMgr/WorldParam/HyruleField_Child.game__wm__WorldParam.gyml"
                        tree["EnvSetName"] = "HyruleField_Child"
                        tree["CloudEnvType"] = byml.U32(410781262) if isinstance(tree.get("CloudEnvType"), byml.U32) else 410781262
                        tree["EnvEffectType"] = byml.U32(410781262) if isinstance(tree.get("EnvEffectType"), byml.U32) else 410781262
                        # LostWood's world box is only +-125 m; actors and physics bodies outside it are dropped
                        # silently (gallery test, 2026-11-30). Kokiri uses +-500.
                        # Physics exists only inside the scene's compound cells; LostWood has one 250 m cell (X0_Z0,
                        # +-125 m), and Link fell through ~120 m from the spawn (gallery v5). One 1000 m cell = +-500.
                        tree["StaticCompoundUnitSize"] = {"X": 1000, "Y": 1000}
                        tree["TeraRigidBodyUnitSize"] = {"X": 1000, "Y": 1000}
                        tree["WorldAabbMin"] = {"X": -500, "Y": -500, "Z": -500}
                        tree["WorldAabbMax"] = {"X": 500, "Y": 500, "Z": 500}
                        hm = copy.deepcopy(tree.get("HeightMapParam") or {})
                        hm["BoundingBoxMin"] = {"X": -480.0, "Y": 80.0, "Z": -480.0}
                        hm["BoundingBoxMax"] = {"X": 480.0, "Y": 140.0, "Z": 480.0}
                        hm.setdefault("FtxbName", "LostWood_Child"); hm.setdefault("SizePerTexel", 0.25)
                        tree["HeightMapParam"] = hm
                if whitebox and "VolumeStatsAABB" in rel:
                    tree["Min"] = {"X": -480.0, "Y": 60.0, "Z": -480.0}
                    tree["Max"] = {"X": 480.0, "Y": 200.0, "Z": 480.0}
                plain2 = byml.dumps(tree, ver)
                if len(plain2) > len(plain): like_growth[dst] = (len(plain), len(plain2))
                data = zs_compress(plain2, raw_file) if rel.endswith(".zs") else plain2
            if whitebox and rel.startswith("Foliage/"):
                continue
            if whitebox and rel.startswith("Phive/StaticCompoundBody/"):
                data = open(os.path.join(ROMFS, EMPTY_COMPOUND), "rb").read()
            if whitebox and rel.startswith("Phive/VolumeStats/") and rel.endswith(".bpvsts.zs"):
                data = open(os.path.join(ROMFS, TINY_VSTATS), "rb").read()
            files[dst] = data
            like[dst] = rel

    # 2. GameBancInfo row
    raw = open(os.path.join(ROMFS, GAMEBANCINFO), "rb").read(); plain = nxfmt.unzs(raw)
    rows, ver = byml.loads(plain)
    row = copy.deepcopy(next(r for r in rows if r["__RowId"] == SRC))
    row["__RowId"] = NEW; row["BancMain"] = banc_main
    rows = sorted([r for r in rows if r["__RowId"] != NEW] + [row], key=lambda r: r["__RowId"].encode())
    p2 = byml.dumps(rows, ver); files[GAMEBANCINFO] = zs_compress(p2, raw); grown[GAMEBANCINFO] = (len(plain), len(p2))

    # 3. BancBasedResource tables
    for rel in BANC_KEYED:
        path = os.path.join(ROMFS, rel)
        if not os.path.exists(path): continue
        raw = open(path, "rb").read(); plain = nxfmt.unzs(raw)
        t, ver = byml.loads(plain)
        if SRC not in t: continue
        t[NEW] = copy.deepcopy(t[SRC])
        p2 = byml.dumps(t, ver); files[rel] = zs_compress(p2, raw); grown[rel] = (len(plain), len(p2))

    # 4. New Game -> new scene
    if start:
        old = b"Work/Banc/GameBancParam/KokiriForest_Child.game__banc__GameBancParam.gyml"
        new = f"Work/Banc/GameBancParam/{NEW}.game__banc__GameBancParam.gyml".encode()
        assert len(old) == len(new)
        for rel in START_MOD_FILES:
            d = open(os.path.join(ROMFS, rel), "rb").read()
            assert d.count(old) == 1, rel
            files[rel] = d.replace(old, new)
        d = open(os.path.join(ROMFS, OPENING_EVENT), "rb").read()
        t, ver = byml.loads(d)
        t["MayaLocationParam"]["BancParamName"] = new.decode()
        sp, _ = byml.loads(nxfmt.unzs(open(os.path.join(ROMFS, BANC_KEYED[0]), "rb").read()))
        x, y, z = sp[SRC][""]["Trans"]
        t["EventBaseWorldPos"] = {"X": x, "Y": y, "Z": z}
        files[OPENING_EVENT] = byml.dumps(t, ver)

    # 5. size table: new files sized like their originals; grown files scaled up with headroom
    raw = open(os.path.join(ROMFS, RSTB_PATH), "rb").read()
    tbl = Rstb(nxfmt.unzs(raw))
    missing = 0
    for dst, src in like.items():
        s = tbl.get(src)
        if s is None: missing += 1; continue
        if dst in like_growth:
            a, b = like_growth[dst]; s = int(s * b / a) + 4096
        tbl.set(dst, s)
    for rel, (a, b) in grown.items():
        s = tbl.get(rel)
        if s is not None and b > a:
            tbl.set(rel, int(s * b / a) + 4096)
    if whitebox:
        tbl.set(HOST_SHAPE, max(tbl.get(HOST_SHAPE) or 0, shape_entry))
    files[RSTB_PATH] = zs_compress(tbl.dumps(), raw)

    for rel, data in files.items():
        p = os.path.join(out_root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "wb").write(data)
    total = sum(len(d) for d in files.values())
    print(f"{MOD}: {len(files)} files, {total/1e6:.1f} MB ({len(like)} cloned, {missing} without a size entry)"
          f"{' [whitebox]' if whitebox else ''}{' [New Game starts here]' if start else ''}")

if __name__ == "__main__":
    main(sys.argv[1:])
