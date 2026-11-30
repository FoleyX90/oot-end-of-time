# Zelda Total Conversion: Working Notes

A running log of what is **confirmed** (tested on this machine) versus what is a **lead** (read in docs, not tested yet).
Story and design notes live in the handoff doc (`Downloads\zelda_total_conversion_handoff.md`). This file is mostly technical.

## Current goal: proof of concept

A small custom forest zone (trees on both sides, one building). New Game should start there as adult Link.

| Step | Status |
| --- | --- |
| Baseline Longshot build runs | Confirmed 2026-11-29 |
| RomFS file mods load | Confirmed 2026-11-29 |
| New Game start scene changeable by data | Confirmed 2026-11-29 (5 files, see Tests) |
| Adult Link at start | Confirmed 2026-11-29 (comes from the scene's `_Adult` params) |
| Skip the intro video | Confirmed 2026-11-29 |
| Skip the in-engine intro cutscene | Not started (needs an AINB or BFEVFL edit) |
| Custom/cloned scene loads | Confirmed 2026-11-29 (`ContractRuin_Adult`) |
| New Game starts in the custom scene | Confirmed 2026-11-29 |
| Skip the in-engine intro cutscene | Confirmed 2026-11-30 |
| Own collision (box whitebox) | Confirmed 2026-11-30 |

## Environment (this PC)

- Longshot **v3.2.0** (stable), source `1f0bf123`, built by `%LOCALAPPDATA%\Programs\LongshotLauncher\LongshotLauncher.exe`
- Game folder: `C:\Users\justi\Games\Longshot\stable\v3.2.0\`
  - `bin\longshot.exe`: the running game
  - `romfs\`: **already unpacked game resources.** Read from here and never edit it. Changes go in mods.
  - `texts\`: Longshot's PC rewording of the text archives. It is loaded over `Mals/`, but a mod's own copy wins.
  - `logs\longshot_log.txt`: check here first. Search for `mods:`.
  - `language.txt`: `en-US`, so the active text archive is `Mals/USen.Product.110.sarc.zs`
  - `modcache\rsizetable.zs`: the merged resource size table, written each launch
- Mod on/off state and order are stored in `%APPDATA%\Longshot\mods.json`
- Game build ID: `E0F3CCFAF50065AE4EA01EB5AEB13B1A45DA3348` (program `0400486024DEC000`, update v131072)
- Python 3.11.9 is installed

## How mods work (confirmed)

- Layout: `<game folder>\mods\<NN-name>\romfs\<same path as in romfs>`
- Mods are scanned **only at launch**. Restart after any change.
- To disable a mod, rename its folder with a leading `_` (e.g. `_00-loader-test`), or use the F1 menu → Mods tab.
- When two mods have the same file, the later one in the list wins. The default order is alphabetical by folder name.
- Files bigger than the original are fine. Longshot raises the size-table entry automatically (log: `1 entries raised for mod files`).
- **New** files (not replacing anything) are supported. The log counts them as `added`.
- ExeFS code patches (`.ips` / `.pchtxt`) go in `mods\<name>\exefs\` and need `Longshot.exe mod import <mod folder>`, then a launch, so they get compiled in. Not tested yet.
- Cheats (Atmosphere format) go in `mods\<name>\cheats\E0F3CCFAF50065AE.txt`. Not tested yet.

Example log lines from a working mod:
```
mods: 00-loader-test: 1 RomFS files (1 replace the game's, 0 added)
mods: resource size table: ... 1 entries raised for mod files ...
mods: Mals/USen.Product.110.sarc.zs <- ...\mods\00-loader-test\romfs\Mals\USen.Product.110.sarc.zs
```

### Test mods on disk
- `mods\_00-loader-test`: swaps the English text archive for the Japanese one. It worked (the title menu turned Japanese). Currently disabled.

## Findings from reading romfs (confirmed by reading files, not yet by playing)

Tools: `tools/nxfmt.py` (`dump`, `ls`, `cat`, `grep`) reads `.zs` (zstd with the game's dictionaries from `Pack/ZsDic.pack.zs`), SARC, and BYML v7 → JSON. It needs `pip install zstandard`.

- **Scene list:** `RSDB/GameBancInfo.Product.111.rstbl.byml.zs` has 80 rows (`__RowId`, `BancMain`, `SoundSceneryName`). Forest candidates to clone: `LostWood_Adult`, `KokiriForest_Adult`, `SacredForestMeadow_Adult`.
- **Per-scene params:** `Banc/GameBancParam/<Scene>.game__banc__GameBancParam.bgyml`. `_Adult` scenes inherit from `_Child` through `$parent` and override only some fields.
  - **Age is a per-scene setting.** `_Adult` scenes have `IsChildWhenInitializingScene: false` and `IsChildWhenChangeBanc: false`. `KokiriForest_Child` has `IsForceSwitchChildOrAdult: true`.
  - Other useful fields: `FoliageScene`, `WorldMgrName` (lighting/world), `HeightMapParam`, `TerrainSceneName`, `OptimizeChangeBancUnits` (neighbouring scenes to preload near the exits), `EnvSetName`, `DungeonParam`.
- **New Game start scene is DATA, not code.** It's a `FirstBancParam` string pointing at `Work/Banc/GameBancParam/KokiriForest_Child.game__banc__GameBancParam.gyml` in:
  - `Sequence/Opening.module.ainb`. This file also has `OverrideTraverseStartPosName` = `Opening_LoadingKokiriForest`, which is probably the spawn point.
  - `Sequence/Title.module.ainb`
  - `Sequence/NormalTitle.module.ainb`
  - The `.ainb` files are AI-node-graph files with the magic `AIB `, version 0x408. Other sequence modules worth reading later: `SetPouchAndStatusForGameStart` (starting inventory and hearts), `BeforeInitializeGameStart`, `ConfirmationNewGame`.
- `tools/make_start_scene_mod.py <old> <new> <mod>` byte-patches that path. Only same-length names work until there's a real AINB writer.

- **The scene New Game actually loads comes from the opening event, not just the sequence files.**
  - Patching only Opening/Title/NormalTitle did nothing: the log still showed `map: KokiriForest_Child (child)`.
  - `FormalSequence.root.ainb` has a 4th `FirstBancParam`.
  - The opening requests two events from `Event/EventFlow/OpeningEvent.bfevfl.zs`:
    - `Opening_LoadingKokiriForest`: component list `ChangeBancInEvent`. Its base setting `Event/EventSetting/EventSettingComponent/GameEventBaseSetting/Opening_LoadingKokiriForest...bgyml` has `MayaLocationParam.BancParamName` = the scene to load and `EventBaseWorldPos` = (-46.09, 118.44, 15.39), inside Link's house.
    - `Opening_Introduction`: plays `Dm_Kokiri_0000`, then `Dm_Kokiri_0030` (Navi waking Link), and the `Meet_DekuTree` challenge step.
  - Event rows (which flowchart, which settings) are in `RSDB/EventSetting.Product.111.rstbl.byml.zs`.
- **The log shows which scene loaded and at what age:** search for `map: <Scene> (child|adult)`.
- **The intro is a pre-rendered video:** `Event/Movie/Dm_Kokiri_0000.webm` (AV1, 1920x1080, 60 fps, no audio track, 154 s). `Dm_Title_*.webm` are the title/attract videos.
- ffmpeg is at `C:\ffmpeg\bin` and includes the `libsvtav1` encoder.

### Tests
- `mods\10-start-adult-test`
  - v1 (3 sequence files): **failed**. The game still went to the child forest.
  - v2 (+FormalSequence, +opening event base setting): **WORKS (2026-11-29).** New Game → adult Link in Link's house, `KokiriForest_Adult`. The log shows `map: KokiriForest_Adult (adult)`. The forest has adult-era monsters, as expected for that scene. **The start scene AND the age are both set by data.**
- `mods\05-skip-intro-movie`: replaces `Dm_Kokiri_0000.webm` with a 1 s black clip (`build/blank_1s_1080p60.webm`). **WORKS.** The log shows a 60-picture movie with no errors.
  - An in-engine Deku Tree cutscene ("I don't have long left") still plays afterwards. This is most likely the rest of the `Opening_Introduction` event (`Dm_Kokiri_0030` etc. in `OpeningEvent.bfevfl`), not something the adult scene caused. To remove it, either drop the `Opening_Introduction` request from `Opening.module.ainb` or cut that entry point in the `.bfevfl`. Both need a real AINB/BFEVFL editor.
- Note: a 428-picture movie plays before New Game. That's a title video (`Dm_Title_*`), not part of the intro.
- Saves backed up to `save-backups\2026-11-29\` before testing New Game.

## Scene cloning (2026-11-29)

New tools:
- `tools/byml.py`: typed BYML reader **and writer** (wrapper types U32/I64/U64/F64/Bin/HashMap keep the exact node types). The output is byte-identical for small files. Big files come out larger because the game stores repeated sections once and our writer writes each copy, but the data is the same.
- `tools/rstb.py`: resource size table reader/writer (round-trips byte-identical). Format: `RESTBL`, v1, 160-byte name slots, crc32(path without `.zs`) → size. Sizes are memory to reserve and are much larger than the file (a 2 KB GameBancParam needs 9.6 KB), so new files copy the original's entry.
- `tools/make_clone_scene.py [--start] [--whitebox]`: builds `mods\20-contract-ruin`, which clones `LostWood_Adult` → `ContractRuin_Adult`.

What a scene consists of (LostWood_Adult, 136 files): `Banc/<Dir>/<S>_{Static,Dynamic}.bcett.byml.zs` (placement; Static has 472 actors, AiGroups, Rails; Dynamic has 2,309 actors), `Banc/GameBancParam/<S>...bgyml`, `Bake/Light|Scene|Probe/...`, `Tex/<S>.bntx` + `Tex/RBake_Scene_<S>_*` (baked lighting), `Foliage/Placement/Scene/<Dir>/<S>.<FoliageScene>.<Kind>.flnt.zs`, `Phive/StaticCompoundBody/<Dir>/<S>_X0_Z0...bphsc.zs` (collision), `Phive/VolumeStats/...`, `Phive/NavMesh/<S>...bphnm.zs`, `PreComputedCulling/<S>/Boxes.bbox.zs`, `Game/VolumeStatsAABB`, `Game/BakeSceneLayerConfig`, `WorldMgr/WorldParam`, `UI/CustomTex/Map/Field/<S>_00` (minimap), `Logic/<S>_Prefab_*.ainb` (left as the originals and referenced by path).
- Shared tables that need an entry: `RSDB/GameBancInfo` (row), and `StartPos`, `MapParam`, `LocationArea`, `GmdReset`, `NoEscapeRangeArea` in both `Banc/BancBasedResource/` and `AoC1/Banc/BancBasedResource/` (copy of the source's entry).
- **Spawn:** `StartPos[<scene>][""]` is the default spawn. Kokiri's `""` equals the opening event's `EventBaseWorldPos`, so the clone uses LostWood_Adult's `""`, (0, 100.04, 4.97), the Lost Woods entrance.
- Open question: is the folder (`Banc/LostWood/`, `Phive/.../LostWood/`) derived from `Banc.Main`'s folder or from the scene name? For now the clone keeps the source's folder (`LostWood`) to avoid the question.
- The new name must be 18 characters long while the New Game patch is a byte swap in AINB (same length as `KokiriForest_Child`).
- `OptimizeChangeBancUnits` (neighbour preloading) is removed from the clone's GameBancParam.

### Tests
- `20-contract-ruin` v1 (plain clone + New Game start): **WORKS (2026-11-29). First custom scene.** The log shows `20-contract-ruin: 150 RomFS files (14 replace the game's, 136 added)`, `resource size table: 1 tables of mods merged (145 entries)`, `map: ContractRuin_Adult (adult)`. It looks like the Lost Woods, but the black fade at the tunnel exits is gone, probably because `OptimizeChangeBancUnits` (neighbour preloading) was removed. The Deku Tree intro cutscene still plays.
- `20-contract-ruin` v2 (`--whitebox`): keeps only `StartPos`, the entrance actors and `Land_Kokiri_Ground_*` (Static 472 → 104, Dynamic 2,309 → 90) and drops foliage. Expect invisible walls, because the collision is baked into `Phive/StaticCompoundBody` and is not part of the actors. Not played yet.
  - **Played: works.** All placed actors are gone. Invisible collision remains (the baked compound), and Link floats slightly because the collision surface is above the visible ground. A cliff in the background stays (probably terrain or a far view).
- `05-skip-intro` (replaces `05-skip-intro-movie`, built by `tools/make_skip_intro_mod.py`): blank intro video **plus** a 2-byte BFEVFL patch that skips the in-engine Deku Tree scene. **WORKS (2026-11-30):** New Game → straight into the scene with no cutscene.
  - **Camera fix (2026-11-30):** after the skip, the camera started far away until Link moved. Cause: `EventMoveToTargetPosCamera` steps with **absolute Kokiri coordinates**. ev28 looks at the Deku Tree (Pos 68.1, 112.6, -11.8). ev16 is beside Link's bed (Pos -47.6, 120.0, 15.9 → At -46.2, 119.5, 15.4). Then ev3 (`EventTriggerSendKeepStateMessageToPlayerCamera`) makes the player camera keep that pose. Bypassed with next-pointer patches: ev27 28→23, ev10 26→21 (skips the fork with ev16 and the DoF subflow), ev2 3→4. **WORKS (2026-11-30):** the camera starts behind Link.
  - Params container format: u8 type (1 = dict), u16 count, u64 DIC ptr, then count × u64 item ptrs. DIC: `DIC ` + count + a 16-byte root entry, entries of 16 bytes with the name ptr at +8 (name i at dic + 0x20 + 16i). Item: u8 type (9 = float array, 2 = float?, 3 = bool/int, 5 = string), u16 count, value at +0x10.
- **BFEVFL v4 layout (OpeningEvent):** EVFL block at 0x90 (+0x10: counts actors/actions/queries/events/entry points; +0x20 name ptr, +0x28 actors, +0x30 events, +0x38 entry dict, +0x40 entry points). Actors are 56 bytes (+0x18 actions ptr → array of string ptrs, +0x20 queries ptr, +0x30 num actions, num queries). Events are 48 bytes (+8 type; action: +10 next, +12 actor, +14 action; switch: +10 n cases, +12 actor, +14 query, +0x18 cases ptr → (u32 value, u16 event)). Entry points are 32 bytes (+0x1c main event). Strings are u16 length + bytes.
  - `Opening_Introduction` chain: 5 Participate → 1 SetTime → 6 StopBgm → 22 FadeOut → 11 ChallengeStep → 27 TerrainPin → 28 Camera → 23 Wait → **0 EventTransition (cutscene)** → 17 IsEventSkipped? → 19 FadeOut → 10 NaviWarp → 26 fork → 21 → 20 FadeIn → 9 BGM → 8/2 → 3 → 4 AutoSave → end.
  - `Opening_LoadingKokiriForest` chain: 7 EventTransition → 14 BancChangeIsLoaded? → 12 LoadingFadeOut → 13 FadeIn → 15 Wait.
- `20-contract-ruin` v3 (`--whitebox` with our own collision, 2026-11-30): **WORKS.** Link stands on and climbs the box steps; the stone blocks render over the collision boxes. **The proof of concept is complete.** It's quite dark, because the scene still uses the Lost Woods baked lighting and environment (`WorldMgrName`, Bake files).
  - Layout: `tools/whitebox_layout.py` is a list of world-space boxes (min/max). It currently has: a 24x56 m floor (top at y = 100), boundary walls, 2 rows of 1.2x8 m "tree" pillars, an 8x8 m hut with a 2x3 m doorway and a roof, and 3 steps (0.5, 1, 2 m). Edit it, then run `python tools/make_clone_scene.py --start --whitebox`.
  - **Collision recipe** (from Kabosune custom-maps.md B35/B46/B58):
    - Scene collision → the game's empty compound `Phive/StaticCompoundBody/DreamWorld/MorphaStage_X0_Z0...bphsc.zs`. 16 of the game's compounds are byte-identical when empty, 53,264 bytes unpacked.
    - Walk limit → the tiny `Phive/VolumeStats/DeathMountainTrail/DeathMountainTrail_Adult_X0_Z0.bpvsts.zs` (342 bytes).
    - Boxes go in the ShapeParam of **`Obj_Flag_A_01`**. It's a plain actor with a Kinematic body ("Physical"), and its controller adds it to the world. **Shapes on static scenery (Land_*) never got collision in the community tests.** The flag pack is edited in place, which means every flag in the game gets this shape. Fine for now; later we can make a renamed copy (`ActorInfo` + `GameActorInfo` rows).
    - Box entry: `Center` = 0, `HalfExtents` = size/2, `OffsetTranslation` = box centre relative to the host, `MaterialPresets` = [`Material_Stone`, `Filter_CameraSight`], plus `MassDistributionFactor` 1, `NameHash` 0, `OffsetRotation` 0. The top-level `AutoCalc` holds Axis/Center/Min/Max/Tensor/Volume.
    - Limit: about 1,000 boxes per shape (1,022 work, 1,031 don't spawn).
    - Size entry: `5862 + file + 176/Box + 336/Polytope + 8/material name (+4096)`.
  - Visuals: `Land_SacredForest_Prop_A_06` is a 1 m stone cube with its origin at the bottom centre. `Scale` = box size and `Translate` = (cx, min y, cz). It goes in the Dynamic file with `Bakeable: true`.
  - Placement entry: `Gyaml`, `Hash` (U64, random, with bit 62 set), `Phive.Placement.ID` = Hash, `SRTHash` (U32 random), `Translate`, optional `Rotate` (radians) and `Scale`.
  - New tool support: `nxfmt.sarc_write()` (pack writer; round-trips actor packs byte-identical).
- **Gallery v1 failed (2026-11-30):** Link fell through, and only the flag rendered. Cause: **`WorldAabbMin/Max` in GameBancParam bounds the scene's actor and physics world.** LostWood's is ±125 m, and the gallery floor (500 x 330 m, centre at z -150) and most models were outside it, so they were dropped silently with no log line. Fix: the clone sets `WorldAabb` ±500 (as Kokiri does) and widens `HeightMapParam` bounds (±480; the abyss/void floor sits about 12 m below) and `VolumeStatsAABB` (±480). Gallery v2 wraps rows at 260 m: floor x ±140, z -409..15. **Played:** collision OK and row 1 renders, but the leftover Lost Woods **terrain** (`TerrainSceneName: LostWood_01`, inherited via `$parent`; not part of the placement) walls off the spawn basin, and the fog and darkness hide the rest.
- Gallery v3: whitebox mode now **flattens the GameBancParam `$parent` chain** so inherited fields can be removed. It drops `TerrainSceneName`, `TerrainSceneCategoryForBake`, `BakeUSD` and `FoliageScene`, turns baked light and AO off, and uses Hyrule Field's daytime environment (`WorldMgrName` HyruleField_Child WorldParam, `EnvSetName` HyruleField_Child, `CloudEnvType`/`EnvEffectType` 410781262). Size entries for cloned BYMLs that grew are scaled up. **WORKS (2026-11-30):** bright daytime sky, no terrain, all gallery rows visible, and the stone floor shows as a flat green ground. **A scene without terrain loads fine**, so new areas start from a clean canvas.
- **Tree canopies come from the foliage system**, not the tree models. Kokiri/Lost Woods/Sacred Forest tree actors are trunk + branches. Leaves come from `Foliage.FoliageLeaf` / `FoliageLowTree` models placed by the scene's `Foliage/Placement/Scene/<Dir>/<S>.<FoliageScene>.<Kind>.flnt.zs` (LowTree, Ornament, Moss, Turf, ...), which is the `FoliageScene` param. Leafy standalone models: row 2 (broadleaf, Lake Hylia), `Land_Gerudo_Tree_Leaves_*`. Real forest canopies need the `.flnt` format (not parsed yet).
- Web check (2026-11-30): no visual model catalogue exists for the remake. The closest are a modified TKVSC (TotK VS Code extension) on GameBanana, a file browser/editor, and Kabosune's format docs.
- Gallery v4 **played:** Link fell through the floor partway to the far rows. The single floor box (280 x 424 m) on one host near the spawn probably stops working past a physics cell (`TeraRigidBodyUnitSize` / `StaticCompoundUnitSize` = 250). v5 splits the floor into 40 m tiles (268 boxes, still one host). **Played: still fell, between the row-3 and row-5 markers (~90-120 m out).** That matches the edge of LostWood's single 250 m physics cell (`StaticCompoundUnitSize`/`TeraRigidBodyUnitSize` 250, one tile `X0_Z0` = ±125 m): **physics only exists inside the scene's compound cells.** v6 sets both unit sizes to 1000 (one cell = ±500 m). **Played: still fell in the same spot, so that wasn't it** (the change is kept; it's harmless).
- **Real cause: actor ranges in `RSDB/ActorInfo`.** `Obj_Flag_A_01` has `CalcRadius` 100, `DisplayRadius` 100, `LoadRadius` 200: past ~100 m from the player the host stops updating, physics included, so every collision box on it disappears. Far scenery (e.g. `Land_Kokiri_OuterTree_A_09`) uses `IsFarActor` true, `DisplayRadius` 950, `LoadRadius` 1050. v7 sets the host and the stone block to Calc/Display 1000, Load 1100, `IsFarActor` true. **WORKS (2026-11-30):** the floor holds all the way out to the houses (row 6, ~140 m+). **Rule: collision hosts must be within their CalcRadius of the player, or have far-actor ranges.** If it still fails far from the host, the next step is several hosts spread out, which needs renamed copies of the host actor (`ActorInfo` + `GameActorInfo` rows; community `KaeGae_MapHost_00..13`), because the shape belongs to the actor type, not to each placement.
- Gallery v4: row labels (N tall 4 m posts at the left end = row N); the legend lists each row's distance from the spawn.
- **Abandoned village v1 (2026-11-30)**, `tools/village_layout.py`, build with `--layout village`. 71 models: 4 burned Kakariko houses (`BurnedParts_A_01..04` are burned copies of `House_A_03/02/05/08`) around a clearing, debris (`A_08`, `A_18`), fences (`A_14`, `A_15`), scorch patches (`A_19`, `A_20`, 0.3 m flat), an intact `House_A_04` at the far end, dead trees (`LostWood_DeadTree_A_02`, `GanonCastle_DeadTree_A_01`, `Graveyard_Tree_A_02`, big `Kokiri_OuterTree_A_01/A_09` trunks) along the path and in a ring, plus stumps, a fallen log and rocks. Collision: invisible boxes (house = rotated AABB of the shape bounds; tree = trunk box; flat clutter = none) plus invisible boundary walls. Only the floor tiles are drawn. **Unverified: the yaw sign convention** for the collision footprint (`x' = x cos + z sin`, `z' = -x sin + z cos`). If house collision is mirrored, flip it.
  - Visual bounds for sizing come from `RSDB/ActorInfo` `ModelAabbMin/Max`; collision bounds come from the ShapeParam `AutoCalc`. `BurnedParts_A_06/09/11` are sprawling rubble fields (28-63 m), and `A_16/17` reach 17 m below their origin (built for slopes).
- Lost Woods actor makeup: Dynamic is mostly visuals (`Land_Kokiri_*` rocks, cliffs, trees, mushrooms, ground; `Land_LostWood_WoodTunnel_*`). Static is mostly logic (`Area` x145, `DestinationAnchor` x84, `VolumeFogArea`, `AirWall*`, `FieldAndDungeonEntranceEventRequestActor` x14 = the exits, enemies, NPCs).
- `_10-start-adult-test` was disabled because it would conflict with 20's sequence files.

## Leads (from community docs, not tested here)

- **Kabosune/oot-remake-modding** (github): Python tools (`byml.py`, `zstool.py`, `bntx.py`, ...) and docs. Its `docs/custom-maps.md` has a tested "clone a scene" recipe:
  1. Copy every file named after the source scene to the new name. Each new file needs a size-table entry at least as large as the original's.
  2. Point both placement files' `FilePath` at the new `Banc.Main` (`Work/Banc/Scene/X/X.bcett.json`).
  3. Add a row to RSDB `GameBancInfo`, and an entry in every `BancBasedResource` file in both `Banc/` and `AoC1/Banc/`.
  4. Keep the source scene's entrance actors (`DestinationAnchor`, `MapIconEntranceAnchor`, `FieldAndDungeonEntranceEventRequestActor`), or arrival never finishes.
  5. Point a door's `NextBancParamNameChild` / `NextBancParamNameAdult` at the new scene.
  - Collision comes from `Phive/StaticCompoundBody/<scene>/...bphsc.zs`, **not** from placed actors. Primitive boxes in a ShapeParam do work.
  - `Phive/VolumeStats/<scene>/...bpvsts.zs` limits where Link can walk.
  - These docs were tested on Switch 2 emulators, not Longshot. The game build is the same, so they should carry over.
- **HookshotMods**: "OoT Remake Map Tools" Blender add-on v0.17.2 (Blender 4.2+). It can create new maps with collision, set Link's age, and export to `mods/075-MapEdits`. It has no doors/loading zones, no navmesh and no void-outs yet. Windows support is less tested.
- **Age leads:** `GameBancParam` fields `IsChildWhenInitializingScene`, `IsChildWhenChangeBanc`, `IsForceSwitchChildOrAdult`.
- **Spawn points:** a `StartPos` table (scene → `Trans`/`Rot`).

## Log
- 2026-11-29: Baseline confirmed. File-mod loading confirmed with a text-archive swap. Project folder created.
- 2026-11-29: New Game → adult Link in KokiriForest_Adult works through data patches alone. Intro video skipped. Next: clone a forest scene under a new name, then point New Game at it.
